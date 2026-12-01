-- Contrôle bloquant (NOGO) en quittant l'étape "Préparation administrative":
-- les coordonnées de l'affaire doivent être contenues dans l'un de ses biens-fonds de base (WMS SITN).
-- Implémentation: ControleEtapeChecker._get_localisation_bf_base_controle (infolica/scripts/controle_etape.py)

BEGIN;

INSERT INTO infolica.controle_etape (nom, etape_id, force, detail)
VALUES (
    'LOCALISATION_BF_BASE',
    10,
    'NOGO',
    'Les coordonnées de l''affaire sont contenues dans l''un de ses biens-fonds de base'
);

-- Types d'affaire auxquels le contrôle s'applique
INSERT INTO infolica.controle_etape_type_affaire (affaire_type_id, controle_etape_nom)
SELECT at.id, 'LOCALISATION_BF_BASE'
FROM infolica.affaire_type at
WHERE at.id IN (3, 20);

COMMIT;
