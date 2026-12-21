# Alertes de stock — Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Alertes « À racheter » par matière ou par référence, en grammes ou en bobines neuves, réglées dans Paramètres, affichées sur le tableau de bord.

**Architecture:** Table `stock_alerts` (migration `user_version` 3 → 4) ; module serveur `alerts.py` qui calcule la valeur actuelle de chaque alerte à partir de `spool_state` ; routeur CRUD `/api/stock-alerts` ; `GET /api/dashboard` ajoute `restock` (alertes déclenchées). Interface : module pur `static/js/alerts.js` (phrases, aperçu), fenêtre partagée `static/js/alert-dialog.js`, carte Paramètres, bouton sur la fiche référence, carte tableau de bord.

**Tech Stack:** inchangée (FastAPI + SQLite, JS modules sans framework).

**Spec:** `docs/superpowers/specs/2026-12-21-alertes-de-stock-design.md`

## Global Constraints

- Français, sans emoji, URL relatives, pas d'`innerHTML` avec des données utilisateur.
- Unité `g` = restant des bobines `neuve` + `entamee` de la cible ; `neuves` = nombre de bobines `neuve`. Terminées et sorties ne comptent jamais.
- Déclenchée si valeur actuelle < seuil (strict). Seuil entier ≥ 1.
- Une alerte par cible ; doublon → 409 « Une alerte existe déjà pour <cible> ».
- Libellé de cible : matière → « <Matière> (toutes marques) » ; référence → libellé de la référence.
- Erreurs de validation : 400. Tests : `.venv/bin/pytest -q`, `node --test tests/js/*.test.mjs`, `node tests/e2e/smoke.mjs`.

## Review Focus

1. Base v3 réelle migrée en v4 : aucune donnée modifiée, table vide. → `test_migrates_v3_to_v4`.
2. Archive de sauvegarde v3 (sans `stock_alerts`) restaurée : zéro alerte, pas de refus. → `test_import_archive_without_alerts`.
3. Suppression d'une référence ou d'une matière portant une alerte : l'alerte disparaît, pas d'erreur. → `test_alert_removed_with_target`.
4. Bobine entamée ou terminée : n'entre pas dans « neuves » ; terminée/sortie n'entre pas dans `g`. → `test_counting_rules`.
5. Alerte de matière : toutes les marques de cette matière comptent. → `test_counting_rules`.

---

### Task 1: Serveur

**Files:** Modify `filament_manager/app/schema.sql`, `db.py`, `routers/stats.py`, `routers/backup.py`, `main.py` ; Create `filament_manager/app/alerts.py`, `routers/alerts.py`, `tests/fixtures/schema_v3.sql` (copie de `schema.sql` actuel avant modification), `tests/test_stock_alerts.py` ; Modify `tests/test_db.py`.

**Interfaces — Produces:**
- `GET /api/stock-alerts` → `[{id, material_id, filament_id, unit, threshold, target_label, current, triggered}]`, trié par `target_label` (casefold).
- `POST /api/stock-alerts`, `PUT /api/stock-alerts/{id}` corps `{material_id?: int, filament_id?: int, unit: "g"|"neuves", threshold: int ≥ 1}` → l'alerte (même forme). Ni ou les deux cibles → 400 « Choisissez une matière ou une référence ». Cible inexistante → 400 « Matière inconnue » / « Référence inconnue ».
- `DELETE /api/stock-alerts/{id}` → `{"ok": true}`.
- `GET /api/dashboard` ajoute `restock`: alertes déclenchées (même forme).
- `alerts.list_alerts(conn) -> list[dict]`.

- [ ] Step 1: `tests/fixtures/schema_v3.sql` = schéma actuel ; tests : `test_migrates_v3_to_v4` (base v3 avec une bobine → v4, bobine intacte, `stock_alerts` vide, `user_version` 4), `test_counting_rules` (PLA Bambu + PLA Elegoo : neuve 1000 g, entamée 400 g, terminée, vendue ; alerte matière PLA `g` 2000 → current 1400 triggered ; `neuves` 3 → current 1 triggered ; alerte référence `neuves` 1 → non déclenchée si 1 neuve ; exactement au seuil → non déclenchée), `test_crud_and_errors` (doublon 409 avec le message, deux cibles 400, seuil 0 → 400, PUT change l'unité), `test_alert_removed_with_target`, `test_dashboard_restock`, `test_import_archive_without_alerts`.
- [ ] Step 2: RED.
- [ ] Step 3: schéma — section finale `-- Alertes de stock (version 4)` : `stock_alerts(id INTEGER PRIMARY KEY, material_id INTEGER NULL REFERENCES materials(id) ON DELETE CASCADE, filament_id INTEGER NULL REFERENCES filaments(id) ON DELETE CASCADE, unit TEXT NOT NULL CHECK (unit IN ('g','neuves')), threshold INTEGER NOT NULL CHECK (threshold >= 1), CHECK ((material_id IS NULL) <> (filament_id IS NULL)))` + index uniques partiels sur `material_id` et `filament_id`. `db.py` : `MIGRATION_V3` = texte entre les marqueurs V3 et V4, `MIGRATION_V4` = après V4 ; étape 3 → 4. Backup : table absente d'une archive → `[]`.
- [ ] Step 4: GREEN + suite complète.
- [ ] Step 5: commit « Alertes de stock (serveur) ».

### Task 2: Interface

**Files:** Create `static/js/alerts.js`, `static/js/alert-dialog.js`, `tests/js/alerts.test.mjs` ; Modify `views/settings.js`, `views/filaments.js`, `views/dashboard.js`, `views/spools.js` (query `material_id`), `style.css`, `tests/e2e/smoke.mjs`.

**Interfaces — Produces:**
- `alertRule(a) -> string` : « moins de 2 bobines neuves » / « moins de 1 bobine neuve » / « moins de 2 000 g ».
- `currentText(unit, value) -> string` : « 3 bobines neuves », « 1 bobine neuve », « 1 400 g ».
- `previewAlert({ material_id, filament_id, unit, threshold }, summaries, materials) -> { target_label, current, triggered }` (même calcul que le serveur, sur `api/filaments/summary` : `counts.neuve`, `remaining_g`).
- `openAlertDialog({ alert?, filament_id?, onSaved })`.

- [ ] Step 1: tests JS de `alertRule`, `currentText`, `previewAlert` (matière toutes marques, référence, strict) ; étape e2e : créer « PLA — moins de 3 bobines neuves » dans Paramètres avec la phrase de contrôle visible, carte « À racheter » au tableau de bord, lien vers `#/bobines?material_id=…` qui filtre, bouton « Créer une alerte » sur une fiche référence pré-rempli, suppression.
- [ ] Step 2: RED ; Step 3: implémenter ; Step 4: trois suites GREEN, captures 390 px relues ; Step 5: commit « Alertes de stock (interface) ».

### Task 3: Bêta

- [ ] Sur `main` : `scripts/make-beta.sh installation-emplacements 0.4.0-beta.10`, commit, push.
