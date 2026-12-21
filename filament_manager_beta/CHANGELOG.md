# Journal des modifications

## 0.3.1

- Liste des bobines : coût réel de chaque bobine (prix + part des frais de la commande), « sans prix » si aucun prix
  n'est saisi ; sur la ligne de chaque référence, nombre de bobines affichées et total de leur coût réel.

## 0.3.0

- Comptabilité : chaque bobine est comptée à son propre prix (impressions, ventes, dons, pertes, valeur du stock).
  Auparavant, le coût était pris sur la plus ancienne bobine de la même référence. Les chiffres passés sont recalculés.
  Le paramètre « Regrouper par couleur pour le calcul des coûts » disparaît.
- Nouvelle bobine : champ « Quantité » pour créer plusieurs bobines identiques en une fois, avec le prix par bobine
  ou pour le lot (réparti à parts égales, centimes restants aux premières bobines).
- « Support » devient « Conditionnement » : « Livrée avec sa bobine » ou « Recharge » ; affiché dans la liste des
  bobines et dans l'export CSV.

## 0.2.0

- Références : case « Translucide » (pastille quadrillée, « translucide » ajouté au libellé).
- Choix de la couleur par pastilles : couleurs déjà utilisées et palette de 15 couleurs.
- Bouton « Dupliquer » sur la fiche d'une référence (reprend les réglages d'impression, pas les codes-barres).
- Liste des bobines regroupée par marque, matière et couleur, avec le cumul de chaque référence.
- Fiche référence : bloc « Cumul » (pleines, entamées, vides, vendues, données, jetées, poids restant).
- La base existante est mise à jour automatiquement au démarrage, sans perte de données.

## 0.1.0

- Première version.
