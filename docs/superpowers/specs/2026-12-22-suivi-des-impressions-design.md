# Suivi des impressions — conception

Remplace « Grammes proposés après une impression » (même jour), que le propriétaire a demandé d'approfondir :
« on doit faire un projet abouti », « j'ai la Bambu Lab X2D mais il doit convenir à tout le monde ».

## Intention

Le stock reste juste sans y penser, et une bobine ne finit pas au milieu d'une impression. Cela vaut quelle que soit
l'imprimante, avec ou sans Home Assistant branché dessus.

**Non-objectifs** : piloter l'imprimante, remplacer ses alertes, deviner un poids que personne ne connaît.
**Ce qui serait un échec** : retirer des grammes de la mauvaise bobine sans le dire ; avertir à tort sans pouvoir faire taire.

## Trois façons d'arriver au même historique

1. **Bambu Lab avec ha-bambulab** (facultatif) : poids par place, places, avancement.
2. **Autre imprimante déjà dans Home Assistant** (Klipper/Moonraker, PrusaLink, OctoPrint…) : on choisit ses capteurs, déjà
   devinés. Le filament peut être un poids ou une longueur (convertie avec la densité de la bobine). Sans capteur de filament,
   le poids se tape.
3. **Rien de tout cela** : « Noter une impression », à la main ou en choisissant le fichier du logiciel d'impression
   (`.gcode`, `.gcode.3mf`), lu dans le navigateur et jamais envoyé.

## Décisions

- **Plusieurs imprimantes** : chaque AMS et chaque support externe appartient à une imprimante ; à défaut, la première.
  Limites relevées : 8 supports externes, 16 AMS de chaque sorte.
- **X2D, H2D et autres deux buses** : `External Spool` des poids est la buse principale (droite), alors que l'appareil
  Home Assistant correspondant s'appelle `ExternalSpool2`. Le poids par place n'y dit que la source active : on retient
  toutes les sources vues pendant l'impression. AMS et externe mélangés : l'externe reçoit le total moins les places d'AMS.
- **Mode** : « proposer » (défaut) ou « retirer tout seul ». En automatique, on demande quand même si : impression arrêtée ou
  fin non vue, poids ou place inconnus, bobine changée en route, place qui ne correspond pas, bobine qui se viderait.
- **Annuler** un retrait : possible tant qu'aucun relevé plus récent n'existe sur la bobine ; la proposition revient.
- **Bobine insuffisante** : besoin prévu > restant noté, dès que le poids est connu ; accueil, et message au choix.
- **Place qui ne correspond pas** : vide, occupée sans bobine notée, autre matière, couleur très différente. Deux lectures de
  suite avant d'avertir ; « C'est normal » le fait taire tant que rien ne change. Couleur : écart franc seulement, car les
  couleurs saisies dans le logiciel d'impression sont approximatives.
- **Coût** : grammes retirés × coût réel de la bobine ; inconnu si le prix manque.
- Réglages et historique dans la sauvegarde ; l'impression en cours n'y est pas.

## Approches considérées

1. Interroger Home Assistant toutes les 30 s (retenue) : rien à configurer, l'accès existe déjà pour les alertes.
2. WebSocket de Home Assistant : immédiat et donne les identifiants stables, mais demande une dépendance.
3. Parler à chaque imprimante : un protocole par marque à maintenir.

## Limites acceptées

- Une seule buse « montée » à la fois dans Filothèque : les réglages affichés sur l'accueil ne distinguent pas deux buses.
- AMS qui passe seul à une deuxième bobine identique : tout est compté sur la première.
- `.bgcode` (Prusa binaire) non lu.
