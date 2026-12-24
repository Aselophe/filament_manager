# Réglages de l'impression en cours — conception

Demande : « sur la page d'accueil, là où c'est marqué En ce moment : pour la pièce qui s'imprime, voir les réglages, valeur K,
température buse, plateau, chambre, etc., les variables utiles », avec la consigne de ne pas en faire trop.

**À éviter** : un accueil chargé, une valeur K qu'on croirait lue dans l'imprimante alors qu'elle est notée à la main.

## Ce qu'on voit

- Accueil : une ligne, « Fin vers 20:31 · Buse 218 °C · Plateau 60 °C · Caisson 38 °C » (la buse qui imprime), et la valeur K à
  côté de la place de chaque filament.
- Page Impressions : chaque buse, plateau, caisson, avec la température réglée ; couche ; vitesse.
- Ce que Home Assistant ne donne pas n'est pas affiché.

## Approches

1. Une ligne sur l'accueil, le détail sur la page Impressions, qu'un appui sur la carte ouvre déjà (retenue).
2. Un détail replié dans la carte : un geste de plus au même endroit que le lien, et la carte se redessine toutes les 30 s.
3. Tout sur l'accueil : trop chargé.

## Choix

- ha-bambulab ne donne la valeur K que pour les A1, A2 et P1. Ailleurs, dont la X2D : le facteur K des réglages du filament pour la
  buse montée, écrit « K noté ». Celle de l'imprimante passe devant.
- Températures reconnues au nom du capteur, sans celui de l'imprimante, dans les 21 langues de ha-bambulab (vérifié sur ses
  traductions). Couches, vitesse et fin : à leur icône, leur unité ou leurs états possibles.
- 0 °C réglé veut dire « pas chauffé » : rien n'est écrit. Une fin déjà passée n'est pas montrée.
- Ventilateurs, wifi, durée totale : laissés de côté, ils ne servent pas à décider pendant une impression.
