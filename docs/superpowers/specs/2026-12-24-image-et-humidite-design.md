# Image de l'impression, humidité des AMS, caméra — conception

Demandes : « une image de l'impression en cours, l'humidité des AMS, ou ça devient trop compliqué ? » ; « la caméra, sur la
page des impressions, sinon ça va trop surcharger » ; « et une image de la pièce quand on valide les impressions ».

**Pourquoi** : voir d'un coup d'œil ce qui s'imprime, et reconnaître la pièce au moment de valider ses grammes.
**À éviter** : un accueil chargé. Pas de réglage, pas d'alerte, pas de caméra sur l'accueil.

## Ce qu'on voit

- Accueil, « En ce moment » : petite image du modèle à côté du nom, pendant l'impression.
- Accueil, titre de chaque AMS : une goutte et un pourcentage.
- « Impressions terminées » : l'image de la pièce, celle de cette impression-là même si une autre a commencé.
- Page Impressions, pendant l'impression : la caméra, une image toutes les dix secondes tant que la page est affichée.
- Ce qui manque ne laisse pas de vide. Une caméra qui ne répond pas est dite, sans garder la dernière image.

## Approches

1. Copier l'image du modèle dès qu'elle arrive et la ranger avec l'impression à sa fin (retenue) : Home Assistant n'a que celle
   de l'impression en cours.
2. Montrer directement l'image de Home Assistant : plus simple, mais fausse à la validation dès que la suivante a commencé.
3. Caméra en vidéo : demande WebRTC ou HLS à travers l'ingress ; des images fixes suffisent.

## Choix

- Fichiers dans `DATA_DIR/prints`, sans colonne en base ; nom = numéro et date de fin, pour qu'une sauvegarde restaurée ne montre
  pas la pièce d'une autre. Nettoyage à chaque fin d'impression : restent les
  images à valider, celles des impressions faites avec une bobine pas encore finie, et les 30 dernières (une bobine peut être
  marquée finie par erreur) ; 300 au plus. Elles se voient aussi dans l'historique et sur la fiche de la bobine (demande du
  24 décembre : « les images, tu ne les as pas mises sur les impressions »). Elles ne sont pas dans la sauvegarde exportée.
- Home Assistant peut montrer encore l'ancienne image quand l'impression suivante démarre : sa date est retenue, elle est ignorée.
- Seulement ha-bambulab, reconnue à ses noms traduits ; seulement les entités de l'imprimante suivie.
- L'humidité à 0 veut dire « pas mesurée ». AMS à deux zones : la plus humide.
