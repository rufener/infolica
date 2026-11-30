# -*- coding: utf-8 -*--
from pyramid.view import view_config
import pyramid.httpexceptions as exc

from infolica.exceptions.custom_error import CustomError
from infolica.models.models import Affaire, AffaireNumero, Cadastre, Numero
from infolica.scripts.authentication import check_connected

import requests
import xml.etree.ElementTree as ET

###########################################################
# CONTROLE LOCALISATION AFFAIRE
###########################################################


def _get_bf_sitn(request, e, n):
    """
    Interroge le WMS du SITN (GetFeatureInfo) au point (e, n) en MN95
    et retourne la liste des immeubles qui contiennent ce point.
    """
    settings = request.registry.settings
    url = settings.get('sitn_wms_url')
    layer = settings.get('sitn_wms_layer_immeubles')
    timeout = float(settings.get('sitn_wms_timeout', 10))

    # Emprise de 10 m autour du point (env. 10 cm/pixel), interrogée au pixel central.
    # Une emprise plus petite passe sous l'échelle minimale de la couche et ne retourne rien.
    half_size = 5
    size_px = 101
    params = {
        'SERVICE': 'WMS',
        'VERSION': '1.3.0',
        'REQUEST': 'GetFeatureInfo',
        'LAYERS': layer,
        'QUERY_LAYERS': layer,
        'CRS': 'EPSG:2056',
        'BBOX': ','.join(str(x) for x in [e - half_size, n - half_size, e + half_size, n + half_size]),
        'WIDTH': size_px,
        'HEIGHT': size_px,
        'I': size_px // 2,
        'J': size_px // 2,
        'INFO_FORMAT': 'application/vnd.ogc.gml',
        # La couche retourne aussi les unités de PPE et copropriétés superposées au bien-fonds
        # (souvent plusieurs dizaines): la limite doit être large pour ne pas tronquer le bien-fonds.
        'FEATURE_COUNT': 1000,
    }

    response = requests.get(url, params=params, timeout=timeout)
    response.raise_for_status()

    root = ET.fromstring(response.content)

    bf_sitn = []
    for feature in root.iter(layer + '_feature'):
        idemai = feature.findtext('idemai')  # format: <no cadastre>_<no immeuble>, ex. "1_1234" ou "1_DP166"
        nummai = feature.findtext('nummai')
        cadastre_id = None
        if idemai and '_' in idemai:
            try:
                cadastre_id = int(idemai.split('_', 1)[0])
            except ValueError:
                cadastre_id = None

        bf_sitn.append({
            'cadastre_id': cadastre_id,
            'cadastre': feature.findtext('cadastre'),
            'numero': nummai,
            'type': feature.findtext('typimm'),
            'egrid': feature.findtext('egrid'),
        })

    return bf_sitn


def _get_bf_base(request, affaire_id):
    """
    Retourne les biens-fonds de base de l'affaire stockés dans Infolica
    """
    affaire_numero_type_ancien_id = int(request.registry.settings['affaire_numero_type_ancien_id'])

    results = request.dbsession.query(
        Numero.id,
        Numero.numero,
        Numero.cadastre_id,
        Cadastre.nom.label('cadastre'),
    ).join(
        Cadastre, Cadastre.id == Numero.cadastre_id
    ).join(
        AffaireNumero, AffaireNumero.numero_id == Numero.id
    ).filter(
        AffaireNumero.affaire_id == affaire_id,
        AffaireNumero.type_id == affaire_numero_type_ancien_id,
        AffaireNumero.actif == True
    ).order_by(
        Cadastre.nom, Numero.numero
    ).all()

    return [{
        'numero_id': r.id,
        'cadastre_id': r.cadastre_id,
        'cadastre': r.cadastre,
        'numero': str(r.numero),
    } for r in results]


@view_config(route_name='affaire_controle_localisation_by_affaire_id', request_method='GET', renderer='json')
def affaire_controle_localisation_view(request):
    """
    Contrôle que les coordonnées de l'affaire se trouvent dans l'un de ses biens-fonds de base.

    Statuts retournés:
        - 'ok': le point est contenu dans l'un des biens-fonds de base
        - 'ko': le point est contenu dans un bien-fonds qui n'est pas un bien-fonds de base de l'affaire
        - 'dp': le point se trouve uniquement sur du domaine public (non comparable avec Infolica)
        - 'no_coordinates': l'affaire n'est pas localisée
        - 'no_bf_base': l'affaire n'a pas de bien-fonds de base
        - 'not_found': aucun immeuble trouvé par le SITN à cet endroit
        - 'service_error': le service du SITN n'a pas pu être interrogé
    """
    # Check connected
    if not check_connected(request):
        raise exc.HTTPForbidden()

    affaire_id = request.matchdict['id']

    affaire = request.dbsession.query(Affaire).filter(Affaire.id == affaire_id).first()
    if affaire is None:
        raise CustomError(CustomError.RECORD_WITH_ID_NOT_FOUND.format(Affaire.__tablename__, affaire_id))

    e = affaire.localisation_E
    n = affaire.localisation_N

    result = {
        'affaire_id': affaire.id,
        'coordonnees': {'e': e, 'n': n},
        'status': None,
        'contenu': None,
        'bf_sitn': [],
        'bf_base': [],
        'message': None,
    }

    if not e or not n:
        result['status'] = 'no_coordinates'
        result['message'] = "L'affaire n'est pas localisée"
        return result

    # Coordonnées MN03 -> MN95 si nécessaire
    if e < 2000000 and n < 1000000:
        e += 2000000
        n += 1000000

    result['bf_base'] = _get_bf_base(request, affaire.id)

    try:
        result['bf_sitn'] = _get_bf_sitn(request, e, n)
    except (requests.RequestException, ET.ParseError) as error:
        result['status'] = 'service_error'
        result['message'] = "Le service du SITN n'a pas pu être interrogé: " + str(error)
        return result

    if len(result['bf_base']) == 0:
        result['status'] = 'no_bf_base'
        result['message'] = "L'affaire n'a pas de bien-fonds de base"
        return result

    if len(result['bf_sitn']) == 0:
        result['status'] = 'not_found'
        result['message'] = "Aucun bien-fonds trouvé par le SITN aux coordonnées de l'affaire"
        return result

    bf_base_keys = {(bf['cadastre_id'], bf['numero']) for bf in result['bf_base']}
    bf_sitn_numeriques = [bf for bf in result['bf_sitn'] if bf['numero'] is not None and bf['numero'].isnumeric()]

    if any((bf['cadastre_id'], bf['numero']) in bf_base_keys for bf in bf_sitn_numeriques):
        result['status'] = 'ok'
        result['contenu'] = True
        result['message'] = "Les coordonnées de l'affaire sont contenues dans un bien-fonds de base"
    elif len(bf_sitn_numeriques) == 0:
        result['status'] = 'dp'
        result['message'] = "Les coordonnées de l'affaire se trouvent sur le domaine public"
    else:
        result['status'] = 'ko'
        result['contenu'] = False
        result['message'] = "Les coordonnées de l'affaire ne sont contenues dans aucun bien-fonds de base"

    return result
