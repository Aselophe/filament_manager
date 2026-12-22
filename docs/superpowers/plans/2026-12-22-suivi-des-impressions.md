# Suivi des impressions — plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (exécution dans la session).

**Goal:** suivre les impressions de toute imprimante : prévoir, montrer, retirer, annuler, garder l'historique.

**Spec:** `docs/superpowers/specs/2026-12-22-suivi-des-impressions-design.md`

## Global Constraints

Bêta seulement ; aucune dépendance ; français + `i18n-en.js` ; 390 px, zones ≥ 40 px ; migration 11 → 12 sans perte ;
aucun code repris des intégrations ; tout est coupé au départ.

## Découpage

| Fichier | Rôle |
|---|---|
| `services/ha_printers.py` | modèle Home Assistant ; capteurs → lecture commune à toutes les marques |
| `printers.py`, `routers/printers.py` | imprimantes déclarées, à qui est chaque place |
| `services/print_places.py` | place lue (AMS 2 place 3) → emplacement de cette imprimante |
| `services/print_job.py` | pur : suite de lectures → impression finie (quoi, combien, quel doute) |
| `services/print_log.py` | base : proposer, retirer, annuler, ignorer, historique, coût |
| `services/print_checks.py` | bobine insuffisante, place qui ne correspond pas |
| `services/prints.py` | la boucle : lit, suit, enregistre, prévient |
| `routers/prints.py` | API |
| `js/print-card.js`, `js/print-live.js`, `js/slicer-file.js`, `views/prints.js`, `views/prints-settings.js` | écrans |

## Review Focus

- Deux sources de filament dans la même impression (X2D) : aucune bobine n'est chargée du total des autres.
- Home Assistant redémarré, imprimante éteinte, impression suivante déjà lancée : ni perte silencieuse ni double retrait.
- Annuler après une pesée, une vente ou une autre impression : refusé avec la raison, jamais un restant faux.
- Fichier d'impression énorme, d'un autre logiciel ou abîmé : message clair, page réactive.
- Fausse alerte de couleur : une fois tue, elle ne revient que si la place change.

## Tasks

Chacune : test qui échoue, code, test qui passe, commit.

- [x] 1. Base v12 ; imprimantes déclarées avec ou sans AMS (API, places, accueil), sauvegarde dans les deux sens.
- [x] 2. `ha_printers` + `print_places` (Bambu une et deux buses, Elegoo, Moonraker, Creality, PrusaLink, OctoPrint).
- [x] 3. `print_job` : fin, arrêt, hors ligne, fin non vue, mélange AMS/externe, longueur.
- [x] 4. `print_log` + API : proposer, retirer, automatique, annuler, historique, coût, impression notée à la main.
- [x] 5. `print_checks` + messages.
- [x] 6. Lecture des fichiers de tranchage (JS).
- [x] 7. Écrans, traductions, documentation.
- [x] 8. Essai du vrai code ha-bambulab avec une X2D, relecture, vérification complète.
