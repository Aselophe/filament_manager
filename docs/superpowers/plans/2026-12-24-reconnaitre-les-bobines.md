# Reconnaître les bobines Bambu Lab — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (exécution dans la session).

**Goal:** une bobine Bambu Lab mise dans l'AMS est notée toute seule à sa place.

**Architecture:** le relevé de 30 s lit `tray_uuid` ; `print_chips` garde puce → bobine ; `print_trays.settle` retient ou déplace ;
`print_checks` signale un désaccord.

**Spec:** `docs/superpowers/specs/2026-12-24-reconnaitre-les-bobines-design.md`

## Global Constraints

Bêta seulement ; aucune dépendance ; français + `i18n-en.js` ; 390 px, zones ≥ 40 px ; migration 12 → 13 sans perte ; une
sauvegarde de la bêta s'ouvre toujours dans le module normal.

## Review Focus

- Bobine changée dans l'application avant de l'être dans l'AMS : le choix tient, la vieille puce n'est pas prise par la nouvelle.
- « Terminée » puis nouvelle bobine notée avant l'échange : même chose.
- Deux bobines échangées entre deux places : les deux suivent, aucune ne finit en stock.
- Échange juste après la fin d'une impression : les grammes restent proposés pour l'ancienne bobine.
- Imprimante éteinte puis rallumée : rien ne bouge.

## Tasks

Chacune : test qui échoue, code, test qui passe, commit. Tests Python dans `tests/test_print_chips.py`, ignorés sans le service.

- [ ] 1. Base v13 `spool_chips(chip PRIMARY KEY, spool_id → spools ON DELETE CASCADE)`, sauvegarde ;
  `ha_printers` : `loaded[place]["chip"]` (`tray_uuid` en majuscules, None si absent ou tout à zéro).
- [ ] 2. `print_chips` : `owner(conn, chip) -> int | None`, `link(conn, chip, spool_id)`, `has_chip(conn, spool_id) -> bool` ;
  `print_trays.settle(conn, printer_id, reading, before: dict[str, str]) -> dict[str, str]` (puces par emplacement, à garder dans
  l'état), appelé par `prints._look` après l'enregistrement, avant `start_places`.
- [ ] 3. Doute `puce` { recognised } ; `/prints/doubts/ok` associe la puce ; `matches` : la bobine reconnue d'abord, jamais celles
  qui ont une autre puce ; `live` : `trays[..].known`, `spools` ; `spool_out_by_id` : `chip`.
- [ ] 4. Écrans : « reconnue », doute et « C'est bien elle », accueil redessiné si une bobine a bougé, fiche ; anglais ; parcours (cg).
- [ ] 5. Documentation, journal, 0.7.5-beta.1, relecture, vérification complète.
