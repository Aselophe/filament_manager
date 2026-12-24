# Impressions réussies et ratées

## Pourquoi

Demande : « sur la comptabilité, on peut marquer les ratés et sur la bobine ? en grammes, %, aussi les réussis, etc. », puis
« si on arrête l'impression, c'est de toute manière une ratée ». Savoir combien de filament part dans les ratés, et avec
quelles bobines.

## Règle

- Une impression **arrêtée** est ratée, toujours : rien à choisir.
- Une impression **terminée** est réussie, sauf si la personne la marque ratée : à la validation, en la notant à la main, ou
  plus tard dans l'historique et sur la fiche de la bobine. Une bobine peut finir son impression et la pièce être ratée.
- Comptent les impressions retirées du stock. Pas celles à valider, ni les ignorées, ni les retraits rapides (−50 g…), qui
  ne sont pas des impressions.
- Le pourcentage est la part des **grammes retirés pour des impressions**, jamais une part du restant, souvent noté au jugé.

## Écrans

- **Comptabilité**, carte « Impressions réussies et ratées », pour la période choisie : nombre, grammes, %, coût ; détail par
  bobine replié, celles qui ont le plus de ratés d'abord.
- **Graphique de la Comptabilité** (« et sur le graphique, il n'y a pas ») : une barre « Ratées » à côté de la consommation,
  affichée au départ, en rouge foncé, distinct des autres séries en clair et en sombre. Mêmes chiffres que la carte, sauf
  les bobines supprimées, absentes aussi de la consommation.
- **Fiche de la bobine**, carte « Impressions » : les mêmes chiffres pour elle seule, et ses impressions repliées, à marquer.
  Absente tant que la bobine n'a servi à aucune impression.
- **Page Impressions** : « Ratée » dans l'historique, un bouton pour changer, et le nombre de ratées par mois.

## Approches

1. **Une table des impressions terminées marquées ratées (retenue).** Ce qui n'y est pas suit la règle ; l'historique existant
   se lit sans rien modifier, et le module normal ouvre toujours une sauvegarde de la bêta.
2. Une colonne sur les impressions : refusée par le module normal quand on y restaure une sauvegarde de la bêta.
3. Marquer les relevés de restant : couvrirait les retraits rapides, mais ils ne disent pas à quoi le filament a servi.

## Suite : quatre résultats

Demande : « marquer une pièce comme test, comme mal imprimée, et peut-être d'autres choix ou rien ; sur le graphique, les
pièces réussies aussi ; s'il y en a trop ou si cela devient ambigu, ne le fais pas ».

- Un seul résultat par impression : **Réussie**, **Avec défauts** (« mal imprimée » se confondait avec « ratée » : ici la
  pièce sert quand même), **Ratée** (à jeter), **Test** (essai, calibrage). Une phrase sous le choix le dit. Pas d'autre choix.
- Aucun « taux de réussite » à interpréter : chaque résultat a sa ligne et sa part, le tout fait 100 %. « Avec défauts » et
  « Tests » n'apparaissent que s'il y en a.
- Une impression arrêtée reste ratée, même un test (règle donnée par la personne).
- Après coup, une liste déroulante remplace le bouton « Marquer ratée ».
- Graphique : « Réussies » en plus de « Ratées ». Pas de barre pour les deux autres : huit séries seraient illisibles sur
  téléphone ; elles restent dans Consommation et dans la carte.
- Base version 16 : `print_results(print_id, result)` remplace `failed_prints`, dont les lignes sont reprises, y compris
  depuis une sauvegarde de la 0.7.9 ou de la 0.7.10.

## Limite connue

Une imprimante qui revient au repos sans dire « terminée » ni donner son avancement est déjà notée « Arrêtée » : elle compte
donc comme ratée. Cela ne concerne pas les Bambu Lab.

## Étapes

1. Base version 15 : table `failed_prints`, migration sans modification de données, sauvegardes anciennes acceptées.
2. Marquer : validation, note à la main, changement après coup ; refus pour une impression arrêtée.
3. Chiffres : par période et par bobine.
4. Écrans, traductions, documentation, parcours dans le navigateur.
