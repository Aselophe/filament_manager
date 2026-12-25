# Ranger la bobine depuis l'alerte « place vide »

**Pourquoi.** L'accueil dit « l'imprimante voit la place vide, « … » y est notée » et ne propose que « C'est normal ». Le plus souvent, la
bobine vient d'être retirée de l'AMS : il faut pouvoir la ranger d'ici, sans chercher sa place plus bas.

**Ce qu'on voit.** Pour ce doute seulement, « Ranger la bobine » avant « C'est normal ». Même suite que « Ranger » d'une place : choix de
l'emplacement (Stock directement s'il n'y en a pas d'autre), « Elle est finie » proposé à 0 g, puis « … libéré : bobine rangée (…) ».
Fermer la fenêtre ne change rien. À 390 px, les deux boutons passent sous la phrase.

**Limites.** Si la bobine a changé de place depuis l'affichage, rien n'est déplacé : la page est relue. Le doute n'est pas déclaré normal : si
la même bobine revient puis repart, il est signalé de nouveau. Ni la base ni l'API ne changent.

**Approches.** Retenue : réutiliser la fenêtre « Où ranger ». Écartées : ranger au Stock sans demander (faux avec plusieurs emplacements) ;
ouvrir la fenêtre complète de la place (un toucher de plus pour la même réponse).
