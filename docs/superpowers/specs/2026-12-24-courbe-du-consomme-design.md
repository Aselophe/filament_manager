# Courbe du consommé d'une bobine — conception

Demande : « sur les bobines, un graphique en ligne pour savoir le consommé en % et g, par rapport à la date et l'heure ; n'afficher
que les valeurs dans le registre ; s'il n'y a rien, ne rien mettre ».

**Pourquoi** : voir à quelle vitesse une bobine se vide.
**À éviter** : une carte de plus sur une fiche déjà longue ; un point qui n'a jamais été noté.

## Ce qu'on voit

- Fiche de la bobine, en haut de « Historique du restant » : une courbe, un point par relevé, à sa vraie date et heure.
- Grammes à gauche, % du filament au départ à droite : la même mesure, sur les mêmes lignes.
- Sous la courbe, le dernier relevé en clair ; toucher un point montre le sien.
- Aucun relevé : pas de courbe. Un seul : un point. Ni départ à 0 g, ni sortie du stock : ce ne sont pas des relevés.

## Approches

1. Consommé total à chaque relevé (retenue) : départ moins restant. Un restant corrigé à la hausse fait redescendre la courbe : la
   correction se voit, elle n'est pas comptée comme une consommation.
2. Grammes retirés à chaque relevé : une correction donnerait une valeur négative, et on ne voit pas où en est la bobine.
3. Total par jour : perd l'heure, demandée.

## Choix

- Calculs purs dans `use-chart.js`, testés sans navigateur ; données de `api/spools/{id}/events`, rien à ajouter au serveur ni à la base.
- Les dates écrites sous la courbe sont celles de relevés, autant qu'il en tient sans se toucher.
- Couleur de « Consommation » dans la Comptabilité ; celle du filament serait invisible en blanc.
