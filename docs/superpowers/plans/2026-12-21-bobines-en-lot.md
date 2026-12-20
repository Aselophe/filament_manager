# Bobines en lot — Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Coût propre à chaque bobine dans toute la comptabilité ; champ « Conditionnement » ; créer N bobines identiques en une saisie, prix donné par bobine ou pour le lot.

**Architecture:** Un endpoint `POST /api/spools/batch` crée toutes les bobines dans la transaction de la requête (tout-ou-rien) et répartit un prix de lot avec `costing.allocate_fees` (parts égales, centimes restants aux premières). Le formulaire « Nouvelle bobine » existant gagne « Quantité » et « par bobine / pour le lot » et appelle cet endpoint quand la quantité dépasse 1.

**Tech Stack:** inchangée (FastAPI, SQLite, JS ES modules, pytest, node:test, playwright-core).

**Spec:** `docs/superpowers/specs/2026-12-21-bobines-en-lot-design.md`

## Global Constraints

- Interface en français, sans emoji ; URL relatives ; jamais d'`innerHTML` avec des données utilisateur (`h()`).
- Quantité : entier de 1 à 50, défaut 1. Quantité 1 : comportement actuel inchangé (même requête `POST api/spools`, même navigation).
- Prix pour le lot : parts égales, centimes restants aux premières bobines (5000 / 3 → 1667, 1667, 1666) ; prix vide → toutes sans prix.
- Quantité > 1 : emplacement STOCK uniquement.
- Tests : `.venv/bin/pytest -q`, `node --test tests/js/*.test.mjs`, `node tests/e2e/smoke.mjs`.

## Review Focus

1. Référence ou commande inconnue dans un lot → erreur, aucune bobine créée (pas de lot partiel). → `test_batch_invalid_creates_nothing`.
2. Prix de lot plus petit que la quantité en centimes (0.02 CHF pour 3) → 1, 1, 0 sans erreur. → `test_batch_lot_price_tiny`.
3. Quantité > 1 avec un emplacement AMS → refus 400 « Plusieurs bobines : emplacement Stock uniquement ». → `test_batch_refuses_ams_location`.
4. Quantité hors bornes (0, 51) ou `price_mode` inconnu → 422. → `test_batch_bounds`.
5. Frais de commande répartis ensuite au prorata comme pour des bobines saisies une à une. → `test_batch_fees_share`.

---

### Task 0: Coût propre à chaque bobine

**Files:**
- Modify: `filament_manager/app/services/ledger.py` (`load_groups`), `filament_manager/app/routers/stats.py`, `filament_manager/app/routers/spools.py` (exit-preview), `filament_manager/app/routers/settings.py`, `filament_manager/app/costing.py` (retirer `group_key`), `filament_manager/app/static/js/views/settings.js`
- Test: `tests/test_costs_per_spool.py` ; retirer `tests/test_costing.py::test_group_key_translucent` (fonction supprimée)

**Interfaces:**
- Produces: `load_groups(conn) -> dict[tuple, Group]`, une entrée par bobine, clé `(spool_id,)` ; plus de paramètre `by_color`. `read_settings` / `GET|PUT /api/settings` : seulement `low_threshold_g` (un `group_by_color` envoyé par un ancien client est ignoré, pas une erreur).

- [ ] **Step 1: Write the failing tests** (`tests/test_costs_per_spool.py`) :
  - `test_exit_cost_is_own_spool_cost` : même référence, n° A achetée 2026-10-15 sans prix, n° B 2026-12-13 à 864 → `exit-preview` de B = 864 ; après vente à 1100, `stats/exits` : `exit_cost_cents == 864`, `result_cents == 236`.
  - `test_consumption_cost_is_own_spool_cost` : A à 1000 (1000 g), B à 2000 (1000 g), relevé B → 800 g → `stats/summary` `consumed_cost_cents == 400`.
  - `test_stock_value_per_spool` : même données après le relevé → `stock_value_cents == 1000 + 1600`.
  - `test_settings_without_group_by_color` : `GET /api/settings` n'a pas `group_by_color` ; `PUT` `{"low_threshold_g": 50, "group_by_color": true}` → 200.
- [ ] **Step 2: Run** `.venv/bin/pytest -q tests/test_costs_per_spool.py` → FAIL (exit 0 au lieu de 864, etc.).
- [ ] **Step 3: Implement** ; libellés « FIFO » / « plus ancienne bobine de la référence d'abord » de l'interface remplacés par « coût de cette bobine » (`spool.js` aperçu de sortie, `stats.js`, docstrings).
- [ ] **Step 4: Run** `.venv/bin/pytest -q` → PASS ; e2e → PASS.
- [ ] **Step 5: Commit** `git commit -m "Coût propre à chaque bobine (fin du FIFO par référence)"`

### Task 0b: Conditionnement

**Files:** `filament_manager/app/static/js/views/spool.js`, `filament_manager/app/static/js/views/spools.js`, `filament_manager/app/routers/stats.py` (CSV) ; Test: `tests/test_catalog.py`, `tests/e2e/smoke.mjs`

- [ ] **Step 1: Tests** : `test_spools_csv_has_conditionnement` (bobine `support: "personnel"` → colonne « Conditionnement » = « Recharge » ; `marque` → « Livrée avec sa bobine » ; null → vide). e2e : le formulaire de nouvelle bobine a un champ « Conditionnement » avec l'option « Recharge » ; une bobine recharge affiche « Recharge » dans sa ligne de la liste.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** : libellés uniquement (« Conditionnement », « Non renseigné », « Livrée avec sa bobine », « Recharge » ; « Support vide (g) » reste, aide inchangée) ; sous-ligne de la liste : `Neuve · Recharge · n° 12` ; colonne CSV « Conditionnement » après « Poids initial (g) ».
- [ ] **Step 4: Run** les trois suites → PASS. **Step 5: Commit** `git commit -m "Conditionnement : livrée avec sa bobine ou recharge"`

### Task 1: Serveur — `POST /api/spools/batch`

**Files:**
- Modify: `filament_manager/app/routers/spools.py`
- Test: `tests/test_spools_batch.py`

**Interfaces:**
- Produces: `POST /api/spools/batch`, corps `{"spool": <SpoolBody>, "quantity": int 1..50, "price_mode": "unit" | "lot"}` (`price_mode` défaut `"unit"`) → `{"spools": [<sortie bobine>, …]}` dans l'ordre de création. `"unit"` : chaque bobine reçoit `spool.price_cents` ; `"lot"` : `allocate_fees(spool.price_cents, [1]*quantity)` si le prix n'est pas nul, sinon `None` partout.
- Déclarer la route avant `/spools/{spool_id}`.

- [ ] **Step 1: Write the failing tests** (`tests/test_spools_batch.py`, avec `make_filament` de `conftest`) :
  - `test_batch_unit_price` : quantity 4, price_cents 6000, unit → 4 bobines, toutes 6000, même `order_id`, `location == "STOCK"`.
  - `test_batch_lot_price_split` : 5000, lot, 3 → prix `[1667, 1667, 1666]` dans l'ordre des id.
  - `test_batch_lot_price_tiny` : 2, lot, 3 → `[1, 1, 0]`.
  - `test_batch_lot_no_price` : price_cents absent, lot, 2 → `[None, None]`.
  - `test_batch_invalid_creates_nothing` : filament_id inconnu → 400, `GET /api/spools?include_finished=1` vide ; idem order_id inconnu.
  - `test_batch_refuses_ams_location` : location "AMS1-1", quantity 2 → 400, aucune bobine.
  - `test_batch_bounds` : quantity 0 → 422, 51 → 422, price_mode "x" → 422.
  - `test_batch_fees_share` : commande avec 300 de port, lot 3 à 3000 → `fee_share_cents` `[100, 100, 100]`.
- [ ] **Step 2: Run** `.venv/bin/pytest -q tests/test_spools_batch.py` → FAIL (404).
- [ ] **Step 3: Implement** `BatchBody(spool: SpoolBody, quantity: int = Field(ge=1, le=50), price_mode: Literal["unit","lot"] = "unit")` et `create_spools_batch(body, conn)` : refus si `quantity > 1` et `location != "STOCK"` ; insertion comme `create_spool` (réutiliser `_resolve_spool_body`, `SPOOL_COLS`), une ligne par bobine, en remplaçant `price_cents` par la part calculée ; quantité 1 avec un emplacement AMS reste permise (même `_place` que `create_spool`).
- [ ] **Step 4: Run** `.venv/bin/pytest -q` → PASS.
- [ ] **Step 5: Commit** `git commit -m "Création de bobines en lot (serveur)"`

### Task 2: Interface — quantité et prix par bobine / pour le lot

**Files:**
- Modify: `filament_manager/app/static/js/views/spool.js` (`spoolForm`, `renderNew`), `filament_manager/app/static/style.css` si besoin
- Create: `filament_manager/app/static/js/lot.js` ; Test: `tests/js/lot.test.mjs`
- Modify: `tests/e2e/smoke.mjs`

**Interfaces:**
- Consumes: `POST api/spools/batch` (Task 1).
- Produces: `lot.js` : `splitLot(totalCents: number|null, n: number) -> Array<number|null>` (même règle que le serveur, pour l'aperçu) et `lotSummary(priceCents, n, mode) -> string` :
  - unit : `"4 bobines à 60.00 CHF, total 240.00 CHF"` ; lot : `"3 bobines : 16.67 CHF (×2), 16.66 CHF, total 50.00 CHF"` ; lot divisible : `"4 bobines à 15.00 CHF, total 60.00 CHF"` ; prix vide : `"4 bobines sans prix"` ; n = 1 → `""`.

- [ ] **Step 1: Write the failing tests** `tests/js/lot.test.mjs` : `splitLot(5000, 3)` → `[1667, 1667, 1666]` ; `splitLot(2, 3)` → `[1, 1, 0]` ; `splitLot(null, 2)` → `[null, null]` ; les quatre chaînes de `lotSummary` ci-dessus.
- [ ] **Step 2: Run** `node --test tests/js/*.test.mjs` → FAIL.
- [ ] **Step 3: Implement** `lot.js` (montants via `chf` de `format.js`).
- [ ] **Step 4: e2e** dans `smoke.mjs`, step « (h) commande : 3 bobines pour le lot » : créer une commande par l'API, ouvrir `#/bobine/nouvelle?order_id=<id>`, choisir la référence, Quantité 3, Prix 50, « pour le lot » ; le résumé affiche « 16.67 CHF (×2), 16.66 CHF » ; le champ Emplacement est masqué ; enregistrer → hash `#/commande/<id>`, la fiche liste 3 bobines, total des prix 50.00 CHF. Step « (i) quantité 1 inchangée » : nouvelle bobine sans quantité → on arrive sur `#/bobine/<n>`.
- [ ] **Step 5: Implement** dans `spoolForm` (création seulement) : champ « Quantité » (`numberInput`, défaut 1), radios « par bobine » / « pour le lot » (classe `.radio` existante, visibles si quantité > 1), ligne de résumé `lotSummary` mise à jour à la saisie, champ Emplacement masqué si quantité > 1. `read()` renvoie aussi `quantity` et `price_mode`. `renderNew` : quantité 1 → `POST api/spools` comme aujourd'hui ; sinon `POST api/spools/batch`, toast « N bobines ajoutées », navigation vers `#/commande/<order_id>` si commande, sinon `#/bobines`. Quantité invalide (non entière, < 1, > 50) → erreur « Quantité : nombre entier de 1 à 50 ».
- [ ] **Step 6: Run** les trois suites → PASS ; capture téléphone 390×844 du formulaire avec quantité 3, relue.
- [ ] **Step 7: Commit** `git commit -m "Ajout de bobines en lot depuis le formulaire"` ; puis version `0.3.0` dans `filament_manager/config.yaml` et entrée `## 0.3.0` dans `filament_manager/CHANGELOG.md`, commit `Version 0.3.0`.
