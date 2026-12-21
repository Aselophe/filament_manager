# Graphique de comptabilité et commandes à recevoir

Demande : « dans la comptabilité un graphique avec les périodes sélectionnables, achat, vente, consommation,
matière etc. ; pour les commandes, celles pas livrées ou partiellement, les mettre en évidence (onglet
Commandes) ». Esquisse approuvée (« ok »).

## Graphique (remplace la carte « Par mois »)
- Suit la période du haut de page ; par mois, par année au-delà de 24 mois (`/api/stats/periods`).
- Séries cochables (boutons à bascule) : Achats, Consommation, Ventes, Dons et pertes ; défaut Achats +
  Consommation. Barres groupées par période, une couleur fixe par série (palette catégorielle validée :
  bleu, orange, aqua, jaune ; pas re-colorée quand on décoche).
- Unité CHF ou kg. Achats kg = poids des bobines achetées ; Ventes / Dons et pertes kg = grammes sortis.
- Filtres Matière et Marque (`material_id`, `brand_id` sur `/api/stats/periods`). Filtré, les frais
  comptent par quote-part des bobines (à leur date d'achat) ; non filtré, règle actuelle (frais à la date
  de commande).
- Toucher / survoler une période : détail sous le graphique (achats : bobines + frais, consommation CHF
  et kg, ventes, dons et pertes). « Voir les chiffres » : tableau complet (accessibilité, contraste).
- SVG dessiné par l'add-on, aucune dépendance.

## Commandes à recevoir
- Une commande est « Pas livrée » si toutes ses bobines sont Commandé, « Partielle » si une partie l'est.
- Carte « À recevoir (N) » en haut de la page Commandes (plus récentes d'abord), visible même groupes
  repliés ; étiquette orange « Pas livrée » / jaune « Partielle 2/5 » sur la ligne dans la liste.

## Approches écartées
- Bibliothèque de graphiques (Chart.js…) : dépendance et poids pour un besoin simple ; l'add-on reste
  hors ligne et sans build.
- Courbes : barres groupées lisent mieux des montants mensuels discrets.
