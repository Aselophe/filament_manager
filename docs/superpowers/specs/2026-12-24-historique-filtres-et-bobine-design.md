# Historique des impressions : filtres, et changer la bobine après coup

## Pourquoi

Demande : « rajouter des filtres par matière, couleur, référence de bobine », « ratées, réussies », et pouvoir « changer la
référence de la bobine si par exemple la personne a changé la bobine sans informer ». Retrouver une impression, et rendre au
bon rouleau les grammes notés sur un autre.

## Filtres

- Dans la carte Historique, toujours visibles (choix du projet) : Matière, Couleur, Référence, Résultat. Chaque menu ne propose
  que ce qui a servi à une impression et va avec les autres choix. Avec un filtre : nombre d'impressions et grammes trouvés.
- Une impression à plusieurs bobines est trouvée si **une même** bobine correspond à tous les choix ; les grammes comptés sont
  ceux des bobines qui correspondent. « Réussies » et « Ratées » laissent de côté les impressions ignorées.
- Le tri se fait sur le serveur, l'historique arrivant par pages. Une bobine supprimée n'a plus de référence : ses impressions
  ne se trouvent que sans filtre de bobine.

## Période et chiffres (ajout du 24 décembre, le soir)

Demande : « afficher les réussites et ratées avec le pourcentage, prix, grammes du lot qui est filtré, ou tous si pas de
filtre », avec la période « aujourd'hui, semaine, mois, année », « le tout dans un visuel adapté et compréhensible ».

- Période en cours, d'après la fin de l'impression ; la semaine commence le lundi. Calculée par le serveur, à l'heure de Home
  Assistant, comme les dates de l'historique.
- Au-dessus de la liste : le total, puis une ligne par résultat, les mêmes que dans la Comptabilité et sur la fiche de la
  bobine. Un résultat choisi montre sa seule ligne, avec sa part de l'ensemble : 100 % ne dirait rien.
- Les impressions ignorées sont comptées à part, sans grammes. « Filament utilisé », par mois, ne suit pas les filtres.
- Les menus Matière, Couleur et Référence proposent tout ce qui a servi, quelle que soit la période : ils ne changent pas sous
  la main quand on passe d'une période à l'autre.
- « Effacer les filtres » (« un bouton pour supprimer tous les filtres, comme sur Références et Bobines ») : il n'existait nulle
  part, donc ajouté aux trois pages. Il efface aussi la recherche. D'abord caché tant qu'il n'y avait rien à effacer : la personne ne le trouvait pas. Depuis la 0.7.26, il est
  toujours visible, grisé s'il n'y a rien à effacer : juste sous les menus, ou à côté du titre « Historique ».
- Écarté : une carte séparée (loin des filtres), un graphique (la Comptabilité en a déjà un).

## Changer la bobine

Règle : tout devient **comme si la bonne bobine avait été notée dès le début**.

- L'ancienne bobine reprend les grammes, la nouvelle les perd, à la date de l'impression. Les restants **calculés** ensuite par
  d'autres impressions suivent : une impression à qui il manquait du filament prend ce qu'elle aurait pris, et l'inverse.
- Un restant **noté à la main** après l'impression ne bouge pas : une pesée est déjà juste. Comme un « −50 g » d'avant la
  0.7.12 s'enregistrait de la même façon, la fenêtre propose dans ce cas, et seulement là, de le corriger quand même. Une bobine confirmée finie reste à 0 g.
- La fenêtre montre avant de valider le restant avant et après de chaque bobine.
- Pas assez de filament sur la nouvelle : on retire ce qu'il y a, elle sera à vérifier ; le poids demandé est retenu, pour une
  autre correction. À 0 g à ce moment-là : refus.
- Une bobine vendue, donnée ou jetée : refus, son coût de sortie en dépend. On annule d'abord sa sortie.
- Seulement pour les impressions retirées du stock. « Réussie » ou « Ratée », le nom et la date ne changent pas.

## Approches

1. **Refaire les relevés comme si la bonne bobine avait été notée (retenue).** Marche même si la bobine a servi depuis, et la
   Comptabilité reste juste au bon mois.
2. Annuler puis valider sur l'autre bobine : refusé dès que le restant a changé, donc presque toujours.
3. Ajouter des relevés aujourd'hui (+ sur l'une, − sur l'autre) : simple, mais fausse une pesée faite entre-temps, et la
   consommation du mois.

## Limite

Une bobine changée au milieu d'une impression : tous ses grammes vont à la nouvelle, sans partage.

## Étapes

1. Filtres sur le serveur, puis menus. 2. Changement de bobine et aperçu (même calcul, annulé). 3. Fenêtre, traductions, notice,
parcours dans le navigateur. 4. Relecture, bêta 0.7.13-beta.1. La base ne change pas.

## Filtres en boutons (0.7.25-beta.1)

La personne n'aimait pas les cinq grands boutons de période et les quatre menus. Trois maquettes montrées : A, tout sur une ligne ;
B, tous les choix visibles ; C, un bouton « Filtrer ». Choix : A, avec les ronds de couleur de B.

- Un petit bouton par filtre. Il ouvre ses choix juste en dessous (pas de fenêtre flottante, plus sûr sur téléphone), un seul à la fois.
- Un filtre choisi se colore et montre son choix ; sa croix l'enlève, comme un deuxième appui sur le même choix.
- Couleur : un rond et son nom. Sans nom, deux teintes proches se confondent. Une couleur de plusieurs références prend la teinte de la première qui convient
  aux autres choix.
- Bobines et Références gardent leurs menus.
