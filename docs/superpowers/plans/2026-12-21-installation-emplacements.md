# Mon installation : AMS et emplacements configurables — Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** AMS (unités 4 places / 1 place), supports externes (0–2) et emplacements de stock configurables ; publication d'un add-on bêta séparé pour essai.

**Architecture:** Codes d'emplacement texte stables (`AMS<n>-<k>`, `EXT`, `EXT2`, `STOCK`, `STO-<id>`) ; configuration dans deux nouvelles tables + deux réglages (migration `user_version` 2 → 3) ; un module serveur `locations.py` est la seule source des codes valides, libellés et types ; l'interface lit `GET /api/locations` via un cache `static/js/locations.js`.

**Tech Stack:** inchangée.

**Spec:** `docs/superpowers/specs/2026-12-21-installation-emplacements-design.md`

## Global Constraints

- Français, sans emoji, URL relatives, pas d'`innerHTML` avec des données utilisateur.
- Valeurs par défaut = configuration actuelle : « AMS 1 », « AMS 2 » (4 places), `external_slots` = 1, `stock_name` = « Stock ».
- Aucune bobine modifiée par la migration ; ancienne sauvegarde (sans les nouvelles tables) restaurable.
- Refus de retrait : « Impossible : N bobine(s) dans <nom> (n° a, b, …) », au plus 10 numéros puis « … ».
- Lot > 1 : « Stock » ou `STO-*` seulement, sinon « Plusieurs bobines : choisissez Stock ou un emplacement de stock ».
- Erreurs de validation : 400 (convention de l'application).
- Tests : `.venv/bin/pytest -q`, `node --test tests/js/*.test.mjs`, `node tests/e2e/smoke.mjs`.

## Review Focus

1. Base v2 avec des bobines en AMS2-3 et EXT : après migration, rien ne bouge, AMS 2 et le support externe existent. → `test_migrates_v2_to_v3`.
2. Sauvegarde v2 importée dans v3 : config par défaut créée, bobines aux mêmes emplacements. → `test_import_v2_archive_defaults`.
3. Retirer l'AMS 2 / passer à 0 support externe / supprimer « Cave » avec une bobine dedans → 409 avec le message. → `test_remove_refused_when_used`.
4. Retirer l'AMS 2 vide puis en ajouter un : le numéro 2 est réutilisé, codes `AMS2-*` valides. → `test_unit_number_reused`.
5. Bobine à 0 g dans « Cave » reste à la cave ; à 0 g dans un AMS → Stock ; sortie → Stock. → `test_finished_in_storage_stays`.

---

### Task 1: Serveur — configuration, migration, `locations.py`

**Files:** Modify `schema.sql`, `db.py`, `routers/settings.py`, `main.py` ; Create `locations.py`, `routers/installation.py` ; Test `tests/test_installation.py`, `tests/test_db.py`

**Interfaces (Produces):**
- `locations.py` : `all_locations(conn) -> list[dict]` (ordre de la règle 7 de la spec ; `{code, label, kind, unit_name}` avec `kind` ∈ `ams|external|stock|storage`, label `"AMS 1 · 2"` pour une unité 4 places (nom de l'unité + « · » + place), nom seul pour une unité 1 place, `"Externe"` / `"Externe 2"`, `stock_name`, nom de l'emplacement) ; `location_kind(conn, code) -> str | None` (None = inconnu) ; `is_printer(kind)` ; `spools_in(conn, codes) -> list[int]` (numéros, toutes bobines).
- Endpoints : `GET /api/locations` (ajoute `occupied_by: spool_id | null` pour ams/external) ; `GET/POST /api/ams-units`, `PUT/DELETE /api/ams-units/{id}` (`{name, slots: 1|4}` ; `slots` non modifiable par PUT si une bobine est dans une place qui disparaîtrait → même refus) ; `GET/POST /api/storage-locations`, `PUT/DELETE /api/storage-locations/{id}` (`{name}`) ; `GET|PUT /api/settings` gagne `external_slots` (0–2) et `stock_name`.
- Nom unique sans casse entre `stock_name` et les emplacements de stock ; nom d'AMS unique sans casse entre unités.
- `number` d'une nouvelle unité = plus petit entier ≥ 1 libre.

- [ ] Step 1: tests — `test_migrates_v2_to_v3` (base v2 construite comme `test_migrates_v1_to_v2`, bobines en `AMS2-3` et `EXT` → v3, tables présentes, défauts, bobines inchangées) ; `test_default_locations` (`GET /api/locations` codes = AMS1-1…AMS2-4, EXT, STOCK) ; `test_storage_crud_and_rename` ; `test_remove_refused_when_used` (AMS 2, external_slots 0, « Cave ») ; `test_unit_number_reused` ; `test_ams_ht_single_slot` (unité 1 place → un seul code `AMS3-1`, label = nom) ; `test_names_unique_casefold`.
- [ ] Step 2: RED. Step 3: implémenter. Step 4: GREEN (suite complète). Step 5: commit « Mon installation : configuration et emplacements (serveur) ».

### Task 2: Serveur — règles de placement, filtres, tableau de bord, CSV, sauvegarde

**Files:** Modify `routers/spools.py`, `routers/stats.py`, `routers/backup.py` ; Test `tests/test_locations_rules.py`, `tests/test_backup.py`

**Interfaces:** Consumes `locations.py` (Task 1). `GET /api/dashboard` renvoie `groups: [{title, slots: [{location, label, spool}]}]` (une entrée par unité d'AMS, puis « Supports externes » si > 0) à la place de `slots`.

- [ ] Step 1: tests — `test_unknown_location_refused` (`AMS3-1` sans unité 3 → 400 « Emplacement inconnu ») ; `test_finished_in_storage_stays` (Review Focus 5) ; `test_storage_holds_many` (deux bobines dans `STO-1`) ; `test_batch_into_storage` (lot de 3 dans `STO-1` OK ; dans `AMS1-1` → 400 message) ; `test_list_filter_printer_and_stock` (`location=@printer`, `location=@stock`) ; `test_dashboard_groups` (2 unités + externe par défaut ; aucune unité et 0 externe → `groups == []`) ; `test_csv_location_name` (« Cave ») ; `test_import_v2_archive_defaults` ; `test_import_archive_unknown_location_refused`.
- [ ] Step 2: RED. Step 3: implémenter — validation d'emplacement dans les routes (plus dans les validateurs pydantic, qui n'ont pas la base) ; `_refuse_if_finished_elsewhere` et `_place` utilisent `location_kind` (places d'imprimante seulement) ; `_stock_if_empty` seulement si la bobine est sur une place d'imprimante ; sauvegarde : `_validate` tolère l'absence de `ams_units` / `storage_locations`, `_replace_data` y insère les défauts, puis vérifie que chaque `spools.location` est connu (sinon « Archive non reconnue »). Step 4: GREEN. Step 5: commit « Emplacements configurables : règles, filtres, tableau de bord, sauvegarde ».

### Task 3: Interface — « Mon installation » et emplacements partout

**Files:** Create `static/js/locations.js` ; Modify `static/js/format.js` (retirer `LOCATIONS`/`locationLabel`), `app.js`, `views/settings.js`, `views/dashboard.js`, `views/spool.js`, `views/spools.js`, `style.css` ; Test `tests/e2e/smoke.mjs`

**Interfaces:** `locations.js` : `loadLocations(force=false) -> Promise<list>` (cache module), `locationLabel(code) -> string` (cache ; repli = code), `locationOptions({printer=true, storage=true}) -> [[code,label]]`, `invalidateLocations()`. `app.js` appelle `loadLocations()` avant le premier rendu.

- [ ] Step 1: e2e — (n) Paramètres → Mon installation : ajouter l'emplacement « Cave », il apparaît dans le choix d'emplacement d'une bobine ; y placer une bobine ; la liste affiche le badge « Cave » ; filtre « Tout le stock » la montre. (o) Retirer l'AMS 2 vide → le tableau de bord n'a plus de section « AMS 2 » ; supports externes à 0 → plus de section « Supports externes ». (p) supprimer « Cave » avec une bobine → message « Impossible : 1 bobine(s) dans Cave ». (q) lot de 2 dans « Cave » depuis le formulaire.
- [ ] Step 2: RED. Step 3: implémenter. Step 4: trois suites GREEN ; captures 390×844 de « Mon installation » et du tableau de bord, relues. Step 5: commit « Mon installation (interface) ».

### Task 4: Add-on bêta

**Files:** Create `scripts/make-beta.sh` ; généré : `filament_manager_beta/` (sur `main` seulement)

L'add-on normal (`filament_manager/` sur `main`) reste en 0.3.1 pendant la bêta : le code de ce chantier vit sur la
branche `installation-emplacements` et n'est copié que dans `filament_manager_beta/`.

- [ ] Step 1: `scripts/make-beta.sh <ref>` extrait `filament_manager/` de la référence git `<ref>` (`git archive`) vers `filament_manager_beta/` et réécrit dans son `config.yaml` : `name: Gestion filaments (bêta)`, `slug: filament_manager_beta`, `version: "0.4.0-beta.1"` (argument facultatif), `panel_title: Filaments bêta` ; ajoute en tête de `DOCS.md` un avertissement (version d'essai, données séparées, importer une sauvegarde pour tester).
- [ ] Step 2: sur la branche, lancer le script vers un dossier temporaire et vérifier `diff -r` avec `filament_manager/` (seuls `config.yaml` et `DOCS.md` diffèrent) ; commit du script.
- [ ] Step 3 (après la relecture finale) : sur `main`, `scripts/make-beta.sh installation-emplacements`, commit « Add-on bêta 0.4.0-beta.1 », push.
