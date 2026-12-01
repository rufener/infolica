# -*- coding: utf-8 -*--
from pyramid.view import view_config
import pyramid.httpexceptions as exc

from sqlalchemy import and_

from infolica.models.constant import Constant
from infolica.models.models import AffaireNumero, Numero, Affaire, Facture, NumeroRelation
from infolica.scripts.utils import Utils
from infolica.views.numero import affaire_numero_new_view

import json


@view_config(route_name='reference_numeros', request_method='POST', renderer='json')
@view_config(route_name='reference_numeros_s', request_method='POST', renderer='json')
def reference_numeros_new_view(request):
    """
    Add numéro muté in affaire
    """
    # Check authorization
    if not Utils.has_permission(request, request.registry.settings['affaire_numero_edition']):
        raise exc.HTTPForbidden()

    # Get affaire_id
    affaire_id = request.params['affaire_id'] if 'affaire_id' in request.params else None
    numeros_liste = json.loads(
        request.params['numeros_liste']) if 'numeros_liste' in request.params else None

    # Get affaire_type_id and config values
    affaire_type_id = request.dbsession.query(Affaire).filter(Affaire.id == affaire_id).first().type_id
    affaire_type_cadastration_id = int(request.registry.settings['affaire_type_cadastration_id'])
    facture_type_facture_id = int(request.registry.settings['facture_type_facture_id'])
    client_cadastration_id = int(request.registry.settings['client_cadastration_id'])

    for numero_i in numeros_liste:
        # enregistrer le lien affaire-numéro
        params = Utils._params(
            affaire_id=affaire_id, numero_id=numero_i['numero_id'], actif=True, type_id=1)
        affaire_numero_new_view(request, params)

        # Si l'affaire est une cadastration, générer une facture par numéro
        if affaire_type_id == affaire_type_cadastration_id:
            params = Utils._params(
              type_id=facture_type_facture_id,
              affaire_id=affaire_id,
              client_id=client_cadastration_id,
              montant_mat_diff=0,
              montant_mo=0,
              montant_rf=0,
              montant_total=0,
              montant_tva=0,
              numeros=[numero_i['numero_id']]
            )
            Utils.addNewRecord(request, Facture, params=params)

    return Utils.get_data_save_response(Constant.SUCCESS_SAVE.format(Numero.__tablename__))


@view_config(route_name='reference_numeros', request_method='DELETE', renderer='json')
@view_config(route_name='reference_numeros_s', request_method='DELETE', renderer='json')
def reference_numeros_delete_view(request):
    """
    Remove numéro muté in affaire
    """
    # Check authorization
    if not Utils.has_permission(request, request.registry.settings['affaire_numero_edition']):
        raise exc.HTTPForbidden()

    # Get affaire_id and numero_id
    affaire_id = request.params['affaire_id'] if 'affaire_id' in request.params else None
    numero_id = request.params['numero_id'] if 'numero_id' in request.params else None

    # supprimer le lien affaire-numéro
    affNum = request.dbsession.query(AffaireNumero).filter(and_(
        AffaireNumero.affaire_id == affaire_id,
        AffaireNumero.numero_id == numero_id
    )).first()

    request.dbsession.delete(affNum)

    return Utils.get_data_save_response(Constant.SUCCESS_SAVE.format(Numero.__tablename__))


@view_config(route_name='modification_reference_numeros', request_method='POST', renderer='json')
def modification_reference_numeros_view(request):
    """
    modification reference numero
    """
    settings = request.registry.settings

    # Get affaire_id
    affaire_id = request.params['affaire_id'] if 'affaire_id' in request.params else None

    # Check authorization: édition des numéros, ou édition PPE pour les affaires de PPE
    if not Utils.has_permission(request, settings['affaire_numero_edition']):
        affaire = request.dbsession.query(Affaire).filter(Affaire.id == affaire_id).first()
        affaire_types_ppe = [int(settings['affaire_type_ppe_id']), int(settings['affaire_type_modification_ppe_id'])]

        if affaire is None \
            or affaire.type_id not in affaire_types_ppe \
            or not Utils.has_permission(request, settings['affaire_ppe_edition']):
            raise exc.HTTPForbidden()

    # get old and new number
    numero_id_old = request.params['numero_id_old'] if 'numero_id_old' in request.params else None
    numero_id_new = request.params['numero_id_new'] if 'numero_id_new' in request.params else None

    # update affaire_numero
    affnum = request.dbsession.query(AffaireNumero).filter(
        AffaireNumero.affaire_id==affaire_id,
        AffaireNumero.numero_id==numero_id_old
    ).first()
    affnum.numero_id = numero_id_new

    # update numero_relation if already exists
    numrel = request.dbsession.query(NumeroRelation).filter(
        NumeroRelation.affaire_id==affaire_id,
        NumeroRelation.numero_id_base==numero_id_old
    ).all()

    for numrel_i in numrel:
        numrel_i.numero_id_base = numero_id_new
    
    return exc.HTTPOk(detail="Le numéro de base a été modifié correctement (num_id {}->{}) dans l'affaire {}".format(numero_id_old, numero_id_new, affaire_id))

