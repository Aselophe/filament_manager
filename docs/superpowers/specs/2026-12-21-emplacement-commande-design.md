# Emplacement « Commandé » — conception courte

## Intention
Une bobine achetée mais pas encore arrivée est rangée à l'emplacement « Commandé ». Elle ne compte **nulle part dans
le stock** tant qu'elle n'est pas arrivée (décision de l'utilisateur).

## Décisions
- Emplacement fixe `COMMANDE`, libellé « Commandé », type `ordered` : illimité, non supprimable, hors imprimante.
- Ne compte pas dans : alertes de stock, valeur du stock (total, neuves, entamées, par marque/matière/couleur),
  stock par matière de l'accueil, cumul des références (« pleines », poids restant). Les dépenses (comptabilité)
  restent comptées à la date d'achat, comme aujourd'hui.
- Ajout d'une bobine depuis une commande : emplacement « Commandé » par défaut (modifiable). Hors commande : « Stock ».
- Fiche commande : bouton « Commande reçue » qui range toutes ses bobines « Commandé » dans Stock ou un emplacement
  de stock choisi ; étiquette d'état « Commandée » et résumé « 3 commandées ».
- Une bobine commandée ne peut pas recevoir de relevé de restant (409 « Bobine commandée : rangez-la d'abord ») ;
  elle peut être déplacée partout (dont un AMS : c'est sa réception).
- Filtre Lieu : « Commandé » ; « Tout le stock » ne l'inclut pas.
- Migration 5 → 6 : l'index « une bobine par place » exclut aussi `COMMANDE`.

## Approches
1. **Emplacement spécial** (retenue) : réutilise tout le mécanisme des emplacements ; une seule règle « hors stock ».
2. Statut « commandée » à part : toucherait le calcul d'état de toutes les bobines et l'historique ; plus risqué.
