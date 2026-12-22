# Liste du rapport : plan de mise en œuvre (bêta 0.7.0)

**But :** faire dans la bêta tout ce que le rapport du 21 décembre proposait (en trop, manques, mots, entretien).

**Contraintes :** `filament_manager_beta/` seulement (plus tests et docs) ; aucun changement de schéma ; textes en français
avec leur version anglaise ; aucune ressource externe ; téléphone 390 px d'abord ; les nouveaux tests sont sautés sur le
module normal. Exécution directe, à la suite, puis une relecture indépendante de toute la branche.

| # | Tâche | Où | Preuve |
|---|---|---|---|
| 1 | Alléger : ligne de bobine « n° 12 · Entamée », réserve grise, « Mes bobines » sans zéros, Résumé sans sorties, Paramètres en 3 groupes, commandes en simple liste jusqu'à 10 par année | `views/*.js`, `orders-grouping.js` (`simpleUpTo`), `grouping.js` (`cumulRows`) | tests JS, parcours |
| 2 | Mots : Type de bobine, Poids de la bobine vide, Mes bobines, Gammes, Vendues/données/jetées | vues, `i18n-en.js`, CSV, DOCS | parcours |
| 3 | Restauration directe : `restore_archive(data_dir, path)` ; `POST backup/auto/{place}/{name}/restore`, `POST backup/safety-copies/{name}/restore` | `routers/backup.py` | pytest |
| 4 | Copie du module normal : `GET/POST backup/normal` ; module joint sur le réseau interne, sinon dernière `auto-*.zip` de `/share/filament_manager` ; visible seulement dans la bêta | `services/normal_module.py` | pytest avec un vrai serveur HTTP |
| 5 | Notification : réglage `notify_target` (off, persistent, service ou entité notify), vérification toutes les 5 min, une seule fois par déclenchement, bouton d'essai | `services/notify.py`, `routers/alerts.py`, `config.yaml` (`homeassistant_api`) | pytest avec un vrai serveur HTTP |
| 6 | Étiquettes : `GET spools/{id}/label.png`, `GET labels.pdf?ids=` ; code `filotheque:bobine:<n>` reconnu par Scanner | `services/labels.py`, `routers/labels.py`, `views/labels.js`, `barcode.js` | pytest, relecture du QR dans le parcours |
| 7 | Ventes par mois : `salesByMonth(exits)` | `accounting.js`, `views/stats.js` | tests JS, parcours |
| 8 | Entretien : `stats/spending` retiré, `python:3.12-slim-trixie`, `.github/workflows/tests.yml` | | CI |

**À surveiller :** restaurer la plus ancienne copie de sécurité alors que l'écriture de la nouvelle l'efface ; module normal
arrêté ; Home Assistant injoignable au moment d'une alerte (réessayer, ne pas la perdre) ; réglage de notification perdu
en copiant les données du module normal ; noms longs ou accentués sur une étiquette.
