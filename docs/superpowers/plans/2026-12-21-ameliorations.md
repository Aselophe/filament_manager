# Améliorations (revue complète) — plan

Spec : la revue du projet (conversation du 21.12.2026), lots 1 à 3 approuvés, plus « bobine terminée hors stock ».
Branche `ameliorations` (depuis `valeur-stock-detail`) ; publication en bêta 0.4.4-beta.6.

1. Bobine terminée : aucun emplacement affiché (fiche commande, fiche bobine) ; filtre Lieu = bobines présentes
   (ni terminées ni sorties). Test serveur list_spools + e2e.
2. Rapidité : migration 6 -> 7, index remaining_events(spool_id, at, id), photos(spool_id), spools(order_id) ;
   relevés chargés en une requête pour les listes (accueil, bobines, alertes, cumul). Tests : migration, mesures.
3. Erreurs SQLite : « base occupée » -> 409 « Réessayez dans un instant » ; contrainte -> 409. Test.
4. Interface : position de défilement rétablie au retour ; recherche Bobines après 250 ms ; photo réduite sur le
   téléphone (1600 px, JPEG) avant envoi. e2e.
5. Sauvegarde automatique : « Les 12 dernières » par défaut ; place totale affichée. Tests.
6. Exploitation : dépendances toutes figées (vérifiées sous Python 3.12 dans Docker), uvicorn --no-access-log,
   watchdog sur /api/health.
7. Tests : costing (allocate_fees, round_cents), sauvegarde/restauration avec photo.
8. Vocabulaire : « neuves / terminées » partout (plus « pleines / vides »).
9. Valeur du stock : total = neuves + entamées (arrondis cohérents). Test.
10. Supprimer une commande : la confirmation indique les frais qui seront retirés des bobines.
11. Ménage : restes du seuil bas (bar low, .bar.low, réglage renvoyé), libellés d'état en double côté client.
