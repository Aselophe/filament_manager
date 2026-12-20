# Couleurs, translucide, liste regroupée, cumul, duplication — Plan d'implémentation

**Goal:** Ajouter le drapeau translucide, un choix de couleur par pastilles (couleurs déjà utilisées + palette), la liste des bobines regroupée marque → matière → couleur avec cumul par référence, et la duplication d'une référence.

**Architecture:** Migration SQLite `user_version` 1 → 2 (colonne `filaments.translucent`) appliquée au démarrage ; deux endpoints de lecture (`GET /api/colors`, `GET /api/filaments/summary`) ; le reste est côté interface (vanilla JS existant).

**Tech Stack:** inchangée (FastAPI, SQLite, JS ES modules, pytest, node:test, Playwright Node).

## Global Constraints

- Interface en français, sans emoji ; aucune ressource externe ; toutes les URL du front relatives (`api/...`, `static/...`).
- Aucune donnée existante perdue : la migration n'ajoute qu'une colonne ; une base version 1 est migrée au démarrage ; une archive de sauvegarde sans la colonne `translucent` s'importe (valeur 0).
- PUT = remplacement complet : tout PUT de référence envoie aussi `translucent`.
- Jamais d'`innerHTML` avec des données utilisateur (`h()` de `ui.js`).
- Palette fixe, dans cet ordre : Blanc `#FFFFFF`, Noir `#000000`, Gris `#8A8D91`, Argent `#C0C0C0`, Rouge `#D32F2F`, Orange `#F57C00`, Jaune `#FBC02D`, Or `#C9A227`, Vert `#388E3C`, Bleu `#1976D2`, Violet `#7B1FA2`, Rose `#E91E63`, Marron `#6D4C41`, Beige `#D7C4A3`, Naturel `#EDE6D6`.
- Statuts du cumul : `neuve` → « pleines », `entamee` → « entamées », `terminee` → « vides », sorties `vendue` / `donnee` / `jetee` → « vendues » / « données » / « jetées ».
- Tests : `.venv/bin/pytest -q`, `node --test tests/js/*.test.mjs`, `node tests/e2e/smoke.mjs`.

## Review Focus

1. Base existante version 1 : au démarrage, la colonne est ajoutée, `user_version` passe à 2, aucune ligne n'est modifiée ni perdue.
2. Archive de sauvegarde créée avant la mise à jour (sans `translucent`) : l'import réussit, `translucent` = 0.
3. Même nom de couleur avec des casses/espaces différents : une seule entrée dans `GET /api/colors` et un seul groupe dans la liste.
4. Duplication puis enregistrement : la nouvelle référence n'emporte pas les codes-barres mais reçoit les réglages d'impression de chaque buse.
5. Bobine sans réglage ni couleur connue / référence sans bobine : la liste regroupée et le cumul s'affichent sans erreur (cumul à 0).

---

### Task 1: Backend — translucide, couleurs, cumul par référence

**Files:** schema.sql, db.py, costing.py, routers/catalog.py, routers/backup.py ; tests/test_db.py, test_catalog.py, test_costing.py, test_backup.py

**Interfaces:**
- `filaments.translucent INTEGER NOT NULL DEFAULT 0 CHECK (translucent IN (0,1))` ; `SCHEMA_VERSION = 2`.
- `db.connect` : `user_version == 1` → `ALTER TABLE filaments ADD COLUMN translucent ...` puis `user_version = 2`, en transaction.
- `group_key(filament_row, by_color)` : avec `by_color`, ajoute `bool(translucent)` après le nom de couleur.
- Filaments API : `translucent: bool` (défaut false) ; label + " translucide".
- `GET /api/colors` → `[{name, hex, translucent}]` distinctes par (`casefold().strip()`, translucent), name/hex de l'id le plus grand, tri par nom.
- `GET /api/filaments/summary` → `{filament_id, label, brand_id, brand, material_id, material, color_name, color_hex, translucent, model, counts:{neuve,entamee,terminee,vendue,donnee,jetee}, remaining_g}` ; toutes les références.

- [ ] Step 1: tests test_migrates_v1_to_v2, test_filament_translucent_roundtrip, test_colors_distinct_casefold, test_filament_summary_counts, test_group_key_translucent, test_import_archive_without_translucent
- [ ] Step 2: Run `.venv/bin/pytest -q` → FAIL
- [ ] Step 3: Implement
- [ ] Step 4: Run `.venv/bin/pytest -q` → PASS
- [ ] Step 5: Commit "Translucide, couleurs utilisées et cumul par référence (serveur)"

### Task 2: Interface — choix de couleur, translucide, duplication de référence

**Files:** views/filaments.js, ui.js (`swatch`), style.css, tests/e2e/smoke.mjs ; create static/js/palette.js

**Interfaces:**
- `palette.js` : `export const PALETTE = [{name, hex}, …]`.
- `swatch(hex, size, translucent=false)` : quadrillé + 50 %, `title`/`aria-label` « translucide ». Sortie bobine expose `translucent`.
- Formulaire référence : rangées « Déjà utilisées » et « Palette », cibles ≥ 44 px ; case « Translucide ».
- Fiche référence : « Dupliquer » → `#/reference/nouvelle?from=<id>` ; pré-remplit marque, modèle, matière, diamètre, poids nominal, note ; copie les réglages par buse après enregistrement.

- [ ] Step 1: e2e (a) pastille palette Rouge + translucide ; (b) « Déjà utilisées » contient Rouge ; (c) duplication
- [ ] Step 2: FAIL
- [ ] Step 3: Implement
- [ ] Step 4: three suites PASS ; captures 390×844
- [ ] Step 5: Commit "Choix de couleur par pastilles, translucide, duplication de référence"

### Task 3: Interface — liste des bobines regroupée et cumul

**Files:** views/spools.js, views/filaments.js, style.css, tests/e2e/smoke.mjs ; create static/js/grouping.js, tests/js/grouping.test.mjs

**Interfaces:**
- `groupSpools(spools, summaries)` → marques > matières > couleurs > références (counts/remaining_g depuis summaries), tri `localeCompare` fr, clé couleur casefold+trim+translucide.
- `spools.js` : `<details>` imbriqués, ligne référence avec cumul (zéros omis), bobines ; replié sauf recherche/filtre ; état conservé en mémoire du module.
- Fiche référence : bloc « Cumul ».

- [ ] Step 1: tests/js/grouping.test.mjs
- [ ] Step 2: FAIL
- [ ] Step 3: Implement
- [ ] Step 4: e2e groupes + Cumul ; three suites PASS
- [ ] Step 5: Commit "Liste des bobines regroupée et cumul par référence"
