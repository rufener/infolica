# -*- coding: utf-8 -*--
from pyramid.view import view_config
import pyramid.httpexceptions as exc

from infolica.exceptions.custom_error import CustomError
from infolica.models.models import Affaire
from infolica.scripts.authentication import check_connected
from infolica.scripts.localisation_affaire import check_localisation_affaire

###########################################################
# CONTROLE LOCALISATION AFFAIRE
###########################################################


@view_config(route_name='affaire_controle_localisation_by_affaire_id', request_method='GET', renderer='json')
def affaire_controle_localisation_view(request):
    """
    Contrôle que les coordonnées de l'affaire se trouvent dans l'un de ses biens-fonds de base.
    Voir infolica.scripts.localisation_affaire.check_localisation_affaire pour le détail des statuts.
    """
    # Check connected
    if not check_connected(request):
        raise exc.HTTPForbidden()

    affaire_id = request.matchdict['id']

    affaire = request.dbsession.query(Affaire).filter(Affaire.id == affaire_id).first()
    if affaire is None:
        raise CustomError(CustomError.RECORD_WITH_ID_NOT_FOUND.format(Affaire.__tablename__, affaire_id))

    return check_localisation_affaire(request, affaire)
