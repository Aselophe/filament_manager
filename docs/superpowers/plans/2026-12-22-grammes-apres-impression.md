# Grammes proposés après une impression — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (exécution dans la session).

**Goal:** proposer, à la fin d'une impression, les grammes à retirer de chaque bobine, sans rendre ha-bambulab obligatoire.

**Architecture:** `services/prints.py` lit Home Assistant (`POST /api/template`), garde l'impression en cours dans
`print_watch.json` et écrit la proposition en base ; `routers/prints.py` la montre, l'applique ou l'efface ; l'accueil l'affiche.

**Spec:** `docs/superpowers/specs/2026-12-22-grammes-apres-impression-design.md`

## Global Constraints

Bêta seulement. Aucune dépendance ajoutée. Textes en français et traduits dans `i18n-en.js`. 390 px d'abord, zones ≥ 40 px.
Migration 11 → 12 sans toucher aux données. Aucun code repris de ha-bambulab ni de SpoolmanSync.

## Review Focus

- Home Assistant ou l'imprimante hors ligne en pleine impression : l'impression n'est ni perdue ni proposée trop tôt.
- Double toucher sur « Retirer », ou page restée ouverte sur une proposition traitée : jamais retiré deux fois.
- Bobine changée, vendue ou supprimée entre la fin et la validation : jamais une autre bobine à sa place.
- Module redémarré pendant l'impression : la fin est quand même proposée.
- Ancienne sauvegarde (sans ces tables) : se restaure.

## Tasks

### 1. Base et sauvegarde
- [ ] Tests : migration 11 → 12 garde les bobines ; ancienne archive restaurée ; réglage `print_watch` gardé.
- [ ] `finished_prints(id AUTOINCREMENT, name, ended_at, completed, total_g)`,
      `finished_print_lines(print_id, place, spool_id, grams)` ; `print_watch` = `off` ou identifiant d'appareil (32 hexa).

### 2. Lecture et suivi : `services/prints.py`
- [ ] Tests avec un faux Home Assistant : terminé, arrêté (estimé), hors ligne, redémarrage, sans répartition, place vide,
      nom changé, une seule proposition, deux imprimantes, capteurs aux noms traduits.
- [ ] `read_printers() -> list[dict]`, `slot_code(conn, tray) -> str | None`, `watch_prints(data_dir) -> int` ; boucle de 30 s.

### 3. API : `routers/prints.py`
- [ ] Tests : `GET /api/prints`, `GET /api/prints/printers`, `POST /api/prints/{id}/apply {lines: [{spool_id, grams}]}`
      (tout ou rien, deuxième envoi 404), `DELETE /api/prints/{id}`.

### 4. Interface
- [ ] Parcours Chrome : champ « Autre poids », carte de l'accueil (corriger, retirer, ignorer, choisir une bobine), réglage.
- [ ] `js/minus.js`, `js/print-card.js`, carte dans `views/settings.js`, traductions, style, DOCS, CHANGELOG, version.

### 5. Vérification
- [ ] Modèle essayé dans un vrai Home Assistant avec une fausse intégration `bambu_lab`.
- [ ] Relecture du code, suites complètes sur les deux modules, puis publication en bêta.
