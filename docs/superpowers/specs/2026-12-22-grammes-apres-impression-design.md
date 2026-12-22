# Grammes proposés après une impression — conception courte

## Intention

Noter ce qu'une impression a consommé sans deviner entre −50 et −100 g. L'idée (retirer le filament utilisé à la fin
d'une impression) est connue ; le code est le nôtre. **ha-bambulab reste facultatif** : c'est la demande du propriétaire.

## Fonctionnement

- **Sans ha-bambulab** : rien ne change, sauf un champ « Autre poids » à côté de −50, −100, −250 g (fenêtre ⇄ de
  l'accueil et fiche d'une bobine), pour taper le poids donné par le logiciel d'impression. Plus que le restant : refusé.
- **Avec ha-bambulab** : Paramètres › « Fin d'impression », choix de l'imprimante à suivre ; « Non » par défaut.
  À la fin d'une impression, l'accueil propose les grammes par bobine. **Rien n'est retiré sans validation** ; chaque
  poids se corrige ; « Ignorer » efface la proposition.
- La bobine est celle notée à cette place **au moment de la fin** : une bobine changée ensuite n'est pas touchée.
- Impression arrêtée : grammes prévus × avancement, marqués « estimé ».
- Pas de poids par place : une ligne par bobine sur l'imprimante, poids à taper. Place inconnue ou vide : bobine à choisir.
- Restant changé depuis la fin de l'impression (bobine pesée, −50 g) : la ligne le signale, sans bloquer.
- Poids supérieur au restant : la ligne prévient que la bobine passera à « Terminée ».

## Approches considérées

1. **Interroger Home Assistant depuis le module (retenue)** : l'accès existe déjà pour les alertes ; rien à configurer.
   Un modèle Home Assistant rend les capteurs de l'intégration, reconnus par leur forme et non par leur nom, qui est traduit.
2. Automatisation Home Assistant qui appelle Filothèque : à écrire par chaque utilisateur, trop compliqué.
3. Parler directement à l'imprimante : ni Home Assistant ni ha-bambulab, mais codes d'accès et protocole à maintenir.

## Limites acceptées

- Une seule imprimante suivie (deux imprimantes auraient chacune un « AMS 1 »).
- Le module lit l'état toutes les 30 secondes : une impression dont il n'a pas vu la fin avant que la suivante commence est
  ignorée (la proposer risquerait de la compter deux fois).
- Pas de retrait automatique ni d'alerte « la bobine va finir » : étapes suivantes, si le propriétaire les veut.
