# Références en cascade — conception courte

## Intention
La liste des références répète le nom complet à chaque ligne. Sur demande, elle se range en cascade
marque > matière > modèle (s'il y en a un) > couleur, et chaque ligne n'écrit plus que la couleur.

## Décisions
- Case « Regrouper par marque » dans Références. Décochée au départ : la liste actuelle ne change pas sans choix.
- Choix enregistré avec les paramètres (`references_view` : `liste` ou `groupes`), donc le même sur téléphone et PC.
- Marque, matière et modèle se replient d'un toucher ; tout est ouvert de base. Un groupe replié le reste le temps de
  la session.
- Référence sans modèle : ses couleurs sont directement sous la matière, avant les modèles.
- Modèles comparés comme les gammes (sans espaces de bord ni majuscules).
- Recherche ou menu choisi : tous les groupes s'ouvrent, pour ne cacher aucun résultat.
- Hors sujet : la page Bobines, qui a déjà ses groupes.

## Approches
1. **Case dans la page, choix gardé dans la base** (retenue) : visible là où elle sert, commune aux appareils.
2. Choix dans Paramètres > Affichage : plus loin de la liste, moins facile à essayer.
3. Remplacer la liste : contraire à « seulement si on le souhaite ».
