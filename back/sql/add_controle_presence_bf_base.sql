-- Contrôle bloquant (NOGO) en quittant l'étape "Traitement" pour les affaires de PPE:
-- au moins un bien-fonds de base doit être lié à l'affaire (nécessaire pour la préparation administrative).
-- Implémentation: ControleEtapeChecker._get_presence_bf_base_controle (infolica/scripts/controle_etape.py)

BEGIN;

INSERT INTO infolica.controle_etape (nom, etape_id, force, detail)
VALUES (
    'PRESENCE_BF_BASE',
    5, -- étape "Traitement" (affaire_etape_traitement_id)
    'NOGO',
    'Un bien-fonds de base est lié à l''affaire'
);

-- Types d'affaire PPE
INSERT INTO infolica.controle_etape_type_affaire (affaire_type_id, controle_etape_nom)
VALUES
    (3, 'PRESENCE_BF_BASE'),
    (20, 'PRESENCE_BF_BASE');

COMMIT;
