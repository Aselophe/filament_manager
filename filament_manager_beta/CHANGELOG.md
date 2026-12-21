# Journal des modifications

## 0.4.4-beta.14

- Accueil, bobines dans l'AMS : températures buse, plateau et caisson. Celles des réglages de la buse
  montée, sinon la plage de la fiche fabricant (« Plateau 70–80 °C »). Puis facteur K, ratio de débit,
  débit max et vitesse.
- Sous le pourcentage et les grammes : la réserve de la même référence, « Réserve : 2 neuves · 1 en
  commande », ou « Pas de neuve en réserve » en rouge.

## 0.4.4-beta.13

- Nouvelle page « Réglages filament » (menu) : les gammes (marque + modèle + matière) avec leur fiche
  fabricant et leurs réglages par buse, saisis une seule fois pour toutes les couleurs.
- Fiche fabricant : température buse, plateau et caisson (min et max), vitesse max, ventilateur
  (min et max), séchage (température et durée), ramollissement, densité, plateau conseillé, lien de la
  fiche technique, note.
- Réglages par buse : nouvelles valeurs ratio de débit et débit volumétrique max (en plus des
  températures, de la vitesse et du facteur K).
- Fiche d'une référence : chaque valeur indique sa source, « gamme » ou « couleur ». « Modifier pour
  cette couleur » change une valeur pour cette couleur seulement (la valeur de la gamme en gris) ; un
  champ vidé reprend la gamme. Les réglages déjà saisis sont gardés comme valeurs de la couleur.
- Accueil et fiche bobine : réglages de la buse montée, gamme comprise.
- Les sauvegardes faites avant cette version se restaurent normalement.

## 0.4.4-beta.12

- Comptabilité : « Les plus consommées » devient un graphique en fromage des références consommées dans la
  période. La légende à droite donne la couleur de chaque part, la référence, les grammes et la part en %.
  Au-delà de 8 références, les plus petites sont regroupées dans « Autres ». Toucher une référence ouvre
  sa fiche. Le classement des bobines est retiré.

## 0.4.4-beta.11

- Comptabilité : graphique à la place de « Par mois ». Séries à cocher (Achats, Consommation, Ventes,
  Dons et pertes), affichage en CHF ou en kg, filtres Matière et Marque. Il suit la période choisie en
  haut (par mois, par année au-delà de 24 mois). Toucher une colonne affiche ses chiffres dessous ;
  « Voir les chiffres » ouvre le tableau complet.
- Commandes : carte « À recevoir » en haut de la page pour les commandes pas encore livrées ou livrées en
  partie, avec une étiquette orange « Pas livrée » ou jaune « Partielle 2/5 », aussi dans la liste. Les
  groupes qui en contiennent sont ouverts.

## 0.4.4-beta.10

- Comptabilité : le coût du filament utilisé est mis en avant, comme le dépensé : « 12.30 CHF utilisés
  (1.95 kg) » dans le résumé et la comparaison, « … utilisé · … kg » pour chaque mois, et dans la
  répartition. Les bobines vendues, données ou jetées n'y sont pas (elles restent dans Sorties de stock).
- Par mois : le nom du mois passe au-dessus des barres, plus longues sur téléphone.
- Export « Dépenses de la période » : nouvelle colonne « Coût utilisé (CHF) ».

## 0.4.4-beta.9

- Comptabilité : un seul choix Marque / Matière / Fournisseur, dans « Prix moyen au kg », règle aussi
  « Répartition » (son titre l'indique : « Répartition par matière »). Changer ce choix ou toucher
  « Voir plus » ne recharge plus toute la page.
- « Ce mois » et « Cette année » suivent la date du jour, même si la page est restée ouverte au passage
  du mois ou de l'année.
- « Tout » sans aucune donnée affiche « Aucune donnée dans la période » au lieu d'une ligne à zéro.
- Bobines : la sélection posée par un lien (tableau de bord, comptabilité) s'efface en revenant par le
  menu Bobines.
- Lecteurs d'écran : les boutons de période et de regroupement sont annoncés comme des groupes nommés.

## 0.4.4-beta.8

- Comptabilité repensée : un seul choix de période en haut (Ce mois, Cette année, Année dernière, Tout,
  ou Du… Au…) pour toute la page.
- Résumé : dépensé, kg utilisés et leur coût, comparaison avec la période précédente, ventes, dons,
  pertes, valeur du stock aujourd'hui et montant en commande.
- Par mois (par année au-delà de 24 mois) : barres du dépensé et des kg utilisés ; touchez un mois pour
  le détail bobines, port, douane, taxes, autres.
- Prix moyen au kg par marque, matière ou fournisseur (les bobines sans prix ne le faussent pas).
- Répartition : touchez une marque ou une matière pour voir ses bobines. Les plus consommées : 5, puis
  « Voir plus ».
- Nouveaux exports CSV : commandes, sorties de la période, dépenses de la période.
- Les étiquettes indiquent la date : « Terminée le 12.12.2026 », « Vendue le 03.11.2026 ».

## 0.4.4-beta.7

- Double confirmation : toute suppression (bobine, référence, commande, photo, relevé, alerte, buse, emplacement,
  AMS, éléments des listes) et la restauration d'une sauvegarde demandent une seconde validation
  « Dernière vérification ». Annuler à n'importe quelle étape ne change rien.

## 0.4.4-beta.6

- Bobine terminée : elle n'est plus rangée nulle part (plus de « Stock » ni d'étagère affichés à côté de
  « Terminée ») ; son étagère ou sa place se libère. Le filtre Lieu ne montre que les bobines présentes.
- Plus rapide avec beaucoup de bobines (accueil environ 3 fois plus rapide).
- Retour à la liste des bobines à l'endroit où on l'avait quittée ; recherche plus fluide.
- Photo réduite sur le téléphone avant l'envoi.
- Sauvegarde automatique : 12 sauvegardes mensuelles par défaut ; place totale affichée.
- Mots « neuves / terminées » partout (plus « pleines / vides »).
- Supprimer une commande : la confirmation indique les frais retirés du coût des bobines.
- Message clair si deux actions se croisent (« Réessayez dans un instant »).
- Module : versions des bibliothèques figées, journal allégé, redémarrage automatique s'il ne répond plus.

## 0.4.4-beta.5

- Accueil, Valeur du stock : en petit sous chaque prix, le nombre de bobines et le poids restant (« 10 bobines ·
  7.75 kg » pour le total, les neuves et les entamées ; « 9 neuves · 1 entamée · 6.75 kg » par marque, matière et
  couleur).

## 0.4.4-beta.4

- Seuil bas retiré (le poids réel des bobines n'est pas connu assez précisément) : plus de carte « Règles » dans
  Paramètres, plus d'encadré « Alertes de seuil bas » sur l'accueil, plus de barre rouge. Les alertes de stock
  (« À racheter ») ne changent pas.

## 0.4.4-beta.3

- Sauvegarde automatique : une par jour, gardée un mois, puis une par mois (la dernière du mois). Dans
  Paramètres > Sauvegarde automatique : où les ranger (dans le module, dans le dossier partagé de Home Assistant
  `/share/filament_manager_beta`, les deux, ou désactivée) et combien de sauvegardes mensuelles garder (toutes ou
  les 12 dernières) ; liste des sauvegardes à télécharger.
- Le module demande l'accès au dossier partagé de Home Assistant (`share`).

## 0.4.4-beta.2

- Accueil, encadré « En commande » : toucher une ligne (par ex. « Bambu Lab Basic PETG Blanc × 7 ») ouvre la
  fenêtre « Réception » : nombre de bobines arrivées (les autres restent en commande) et où les ranger.

## 0.4.4-beta.1

- Nouvel emplacement « Commandé » : une bobine ajoutée depuis une commande y va par défaut. Elle ne compte pas
  dans le stock tant qu'elle n'est pas arrivée (valeur du stock, stock par matière, alertes de stock, cumul des
  références).
- Fiche commande : bouton « Commande reçue » pour ranger d'un coup toutes ses bobines commandées (Stock ou un
  emplacement de stock) ; étiquette « Commandée ».
- Accueil : encadré « En commande » par commande (fournisseur, date, nombre de bobines, prix) puis par référence
  (marque, matière, couleur, nombre, prix).
- Bobines : « Commandée » dans le menu État, « Commandé » dans le menu Lieu (hors de « Tout le stock »).

## 0.4.3

- Fiche commande : sous chaque bobine, une étiquette de couleur indique son état (Neuve, Entamée avec le
  pourcentage restant, Terminée, Vendue, Donnée, Jetée) et son emplacement (AMS, Stock, Cave…) tant qu'elle est
  chez soi ; résumé en haut (« 4 neuves · 2 entamées · 1 vendue »).

## 0.4.2

- Alertes de stock : une alerte de matière peut viser une couleur (facultatif), par exemple « PETG Noir
  (toutes marques) » ; sans couleur, toute la matière comme avant.

## 0.4.1

- Correctif : le mot « null » ne s'affiche plus en haut du tableau de bord (aucune alerte de stock déclenchée)
  ni sur la fiche d'une référence sans alerte.

## 0.4.0

- Paramètres › Mon installation : nombre d'AMS (4 places ou AMS HT à 1 place, jusqu'à 4 de chaque, ou aucun),
  supports externes (0, 1 ou 2), nom de l'emplacement par défaut (« Stock »), et emplacements de stock libres
  (bureau, cave…) sans limite de bobines. L'installation existante (2 AMS, 1 support externe) est reprise telle quelle.
- Bobines : menus Marque, Matière, Couleur (qui s'adaptent entre eux), État (dont Vendue, Donnée, Jetée et les 3
  ensemble) et Lieu (AMS entier, stock, emplacements) ; case « Tout déplier ». Une bobine sortie ou terminée affiche
  « Vendue », « Donnée », « Jetée » ou « Terminée » au lieu de son emplacement.
- Références : menus Marque, Matière, Couleur sous la recherche.
- Commandes : classées par année, fournisseur et mois (ordre réglable dans Paramètres) ; commandes entièrement
  consommées en gris, masquées ou normales (réglable) ; case « Tout déplier ».
- Alertes de stock (« À racheter ») : par matière ou par référence, en grammes ou en bobines neuves ; réglées dans
  Paramètres ou depuis la fiche d'une référence, affichées en tête du tableau de bord.
- Accueil : valeur du stock neuves / entamées, détaillée par marque › matière › couleur et par matière › couleur ;
  stock par matière cliquable, avec le nombre de bobines neuves et des pastilles de couleur cliquables.
- Comptabilité : détail des sorties de stock replié, ouvert d'un clic.
- Après une mise à jour, l'interface n'est plus bloquée sur « Chargement… » par d'anciens fichiers gardés en cache.
- La base existante est mise à jour automatiquement au démarrage, sans perte de données.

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
