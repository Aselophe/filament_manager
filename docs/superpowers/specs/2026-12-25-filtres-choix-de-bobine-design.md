# « Mettre une bobine » : filtres qui se réduisent entre eux

## Pourquoi

Demande : en haut des filtres « tout, entamé, neuf » ; le modèle sous la marque, seulement une fois la marque choisie ; et ne plus
proposer ce qui ne donne aucune bobine (« si je sélectionne PETG et que je n'ai pas de noir, le noir disparaît, et vice versa »).

## Règles

- État (Toutes, Entamées, Neuves) : un seul choix à la fois. Les autres rangées gardent plusieurs choix possibles.
- Modèle : ceux des marques choisies, sous Marque. Plus de marque choisie : la rangée disparaît et son choix est oublié.
- Chaque rangée montre ce qui existe parmi les bobines qui vont avec les choix des **autres** rangées : son propre choix ne la
  réduit pas, sinon on ne pourrait plus en changer ni en ajouter un.
- Un choix en cours reste coché et visible, même s'il ne donne rien pour l'instant : « Bambu Lab ou Elegoo, en rouge ou blanc » doit
  rester possible. Si un changement ne laisse plus aucune bobine, les autres choix qui bloquent sont enlevés.
- Une seule marque dans le stock : pas de rangée Marque, comme avant, et ses modèles sont proposés tout de suite.
- La recherche écrite ne réduit pas les rangées  : elles bougeraient à chaque lettre.

## Approches

1. **Un module de calcul à part, `pick-filters.js` (retenue)** : choix multiples, testable sans navigateur.
2. Étendre `facets.js` : prévu pour un seul choix par menu, et partagé par trois pages.
3. Griser au lieu de masquer : la personne demande que ça disparaisse, et la fenêtre est déjà longue.
