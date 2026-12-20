# Ajout de plusieurs bobines identiques en une fois — conception (courte)

**Intention :** gagner du temps quand une commande contient plusieurs rouleaux identiques : une seule saisie
pour N bobines, avec le prix donné par bobine ou pour le lot entier.

**Objectifs :** champ « Quantité » (1 à 50, défaut 1) et choix « par bobine / pour le lot » dans le formulaire
« Nouvelle bobine » (depuis une commande ou non) ; création tout-ou-rien.
**Non-objectifs :** pas d'objet « lot » : une fois créées, ce sont des bobines séparées, modifiables et supprimables
une par une (décision de l'utilisateur). Pas de modification groupée après coup.
**Anti-objectif :** une saisie à quantité 1 ne doit rien changer à l'usage actuel.

**Règles :**
- Prix pour le lot : réparti à parts égales, les centimes restants vont aux premières bobines
  (50 CHF / 3 → 16.67, 16.67, 16.66). Prix vide → toutes sans prix.
- Toutes les bobines : même référence, commande, date, poids, support, tare, note.
- Quantité > 1 : emplacement masqué, tout en STOCK.
- Après enregistrement : quantité 1 → fiche de la bobine (comme aujourd'hui) ; quantité > 1 → fiche de la commande
  si une commande est choisie, sinon liste des bobines ; message « N bobines ajoutées ».
- Ligne de résumé sous le prix : « 4 bobines à 60.00 CHF, total 240.00 CHF » (ou la répartition du lot).

**Approches envisagées :**
1. *Retenue* — nouvel endpoint `POST /api/spools/batch` (`{spool: SpoolBody, quantity, price_mode}`) qui crée tout
   dans une transaction ; la répartition du prix est faite côté serveur (réutilise la logique d'arrondi existante).
   Tout-ou-rien garanti, une seule requête.
2. N appels `POST /api/spools` depuis l'interface — aucun changement serveur, mais un échec au milieu laisse un lot
   partiel (le même défaut que la relecture avait relevé pour la duplication de référence).
3. Créer une bobine puis N−1 « Dupliquer » — la duplication existante ne garde pas la commande et ne permet pas de
   prix différents ; écartée.

**Laissé au constructeur :** nom exact des champs, présentation du choix par bobine / pour le lot (boutons radio).

---

## Ajouts validés le 2026-12-21

### Coût propre à chaque bobine (remplace le FIFO par référence)

**Constat :** la vente de la bobine n° 35 (8.64 CHF) a été comptée 0.00 CHF : le coût était pris sur la plus ancienne
bobine de la même référence (n° 26, sans prix). La même règle s'applique aux impressions et à la valeur du stock.
**Décision (option 1, choisie par l'utilisateur) :** chaque bobine a son propre coût partout. Coût d'une consommation
= grammes × coût réel de cette bobine / poids initial ; coût d'une sortie = restant × même taux ; valeur du stock =
somme des restants valorisés au taux de leur bobine. Les chiffres passés sont recalculés.
**Option écartée :** coût propre pour les sorties seulement, FIFO pour les impressions — les deux règles comptent
deux fois le même prix.
**Conséquence :** le paramètre « Regrouper par couleur pour le calcul des coûts » disparaît (API, écran Paramètres).

### Conditionnement (renommage du champ « Support »)

Libellé « Conditionnement » ; choix « Livrée avec sa bobine » (valeur stockée `marque`) et « Recharge » (`personnel`) ;
aucune donnée modifiée. Affiché dans la liste des bobines (« Recharge » à côté du statut), colonne « Conditionnement »
dans l'export CSV des bobines ; fait partie des champs communs d'un lot.
