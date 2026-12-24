# Une bobine à 0 g n'est plus « Terminée » d'office

## Pourquoi

Le restant de départ est souvent mis au jugé, surtout pour les bobines sans puce. Un calcul qui arrive à 0 g ne prouve donc
pas que la bobine est vide. Demande : « je préfère pas qu'elle passe à fini si réellement il reste du filament, sauf si
l'AMS le dit, car la valeur mise à la main n'est pas certaine ».

## Règle

Une bobine arrivée à 0 g par un calcul ou une saisie (impression validée, −50 g, 0 % tapé, relevé corrigé) reste
« Entamée », garde sa place et affiche « À vérifier ». Elle devient « Terminée » seulement si :

- la personne le dit : « Terminée », « Terminer » ou « Elle est finie » ;
- ou l'AMS l'a vue se vider **pendant** l'impression, et le calcul arrive aussi à 0 g quand l'impression est validée.

L'AMS l'a vue se vider : la place qui alimentait la buse passe d'occupée à vide pendant que l'imprimante imprime, deux
lectures de suite, et y reste. Après une coupure du suivi de plus de deux minutes, on ne conclut rien. Une place vide à un autre moment ne prouve rien : la bobine a pu être retirée. Le « 0 % » d'une puce non
plus : il peut rester une dizaine de grammes. Si l'AMS l'a vue se vider mais que le calcul donne encore des grammes, la
ligne à valider le signale et la personne décide.

## Approches

1. **Une table des relevés à 0 g non confirmés (retenue).** Ce qui n'y est pas est terminé : les bobines déjà terminées et
   les anciennes sauvegardes gardent leur sens sans rien modifier, et une version plus ancienne ouvre toujours la base.
2. Une colonne sur les relevés : refusée par le module normal quand on y restaure une sauvegarde de la bêta.
3. Bloquer le calcul à 1 g : simple, mais affiche un poids faux.

## Hors sujet

Les bobines déjà « Terminée » ne changent pas. Pas de nouveau réglage ni de nouvel état : le filtre « Entamée » les montre.
Alertes de stock inchangées : elles comptent les bobines neuves ou les grammes, et une bobine à vérifier compte 0 g.

## Étapes

1. Base : tables `unsure_empty` (relevé) et `ran_out_lines` (ligne d'impression), migration sans modification de données.
2. État : `terminee` seulement si le dernier relevé à 0 g est confirmé ; la place n'est libérée que dans ce cas.
3. Suivi : repérer la bobine qui se vide, le garder avec l'impression, terminer à la validation.
4. Écrans : « À vérifier » sur l'accueil, les listes et la fiche ; « Elle est finie » ou un nouveau poids.
5. Traductions, documentation, parcours dans le navigateur.
