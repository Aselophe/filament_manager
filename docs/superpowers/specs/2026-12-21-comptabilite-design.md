# Comptabilité repensée — conception courte (approuvée : « ok » au croquis du 21.12.2026)

## Intention
Une page qu'on comprend d'un coup d'œil sur téléphone : combien j'ai dépensé et utilisé, quand, où j'achète le moins
cher ; plus les dates de fin / sortie visibles dans les étiquettes.

## Décisions
- Un seul choix de période en haut (Ce mois, Cette année, Année dernière, Tout, Du…Au) pour toute la page.
- Résumé : « X CHF dépensés · Y kg utilisés (Z CHF) » ; comparaison avec la période précédente de même durée
  (si la période a un début et une fin) ; ventes, dons, pertes ; valeur du stock aujourd'hui ; en commande.
- Par mois : barres horizontales (dépensé, kg utilisés) ; toucher un mois → bobines, port, douane, taxes, autres.
  Plus de 24 mois (ou « Tout » long) : par année.
- Prix moyen au kg (bobines achetées dans la période : coût réel / poids initial) et Répartition (dépensé, utilisé,
  barres de proportion) ; un seul choix Marque / Matière / Fournisseur pour les deux ; toucher une marque ou une
  matière ouvre ses bobines.
- Les plus consommées : 5, « Voir plus » jusqu'à 10.
- Sorties de stock : inchangé.
- Exports CSV : Bobines, Commandes, Sorties (période), Dépenses par mois (période).
- Les achats en commande restent comptés dans « dépensés » à leur date d'achat ; aussi montrés à part.
- Étiquettes d'état : « Terminée le 12.12.2026 », « Vendue le 3.11.2026 » (fiche commande, liste des bobines).

## Approches
1. Graphiques en HTML/CSS (barres) sans bibliothèque (retenue) : léger, hors ligne, cohérent avec le reste.
2. Bibliothèque de graphiques : plus de types de graphiques, mais un fichier lourd à embarquer ; inutile ici.
