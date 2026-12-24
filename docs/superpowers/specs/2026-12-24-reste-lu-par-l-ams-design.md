# Reste lu par l'AMS — conception

Demande : « donc au choix c'est possible, comment bien faire », puis « la valeur calculée par toi sera certainement plus juste que
l'AMS, donc tu peux afficher la valeur, et à voir si on souhaite corriger ».

**Pourquoi** : une bobine Bambu Lab déjà entamée, jamais notée, est comptée pleine ; l'AMS connaît à peu près son reste.
**Non-objectifs** : changer le restant tout seul ; alerter ou rappeler ; les bobines sans puce et le support externe.
**À éviter** : compter deux fois une impression ; terminer une bobine d'après l'AMS.

## Ce qu'on voit

Fiche de la bobine, sous le restant, si l'AMS y lit sa puce : « L'AMS estime environ 480 g. [Corriger] », et dessous :
- « Le calcul de l'application est en général plus juste. »
- ou, sans aucun relevé : « Jamais notée : l'application la compte pleine. »
- ou, impression en cours ou à valider : « Pour corriger, attendez que l'impression soit finie et validée. », sans bouton.

L'accueil ne change pas : il montre déjà le pourcentage lu.

## Règles

- Puce retenue pour cette bobine, et lue à la place où elle est notée. Lecture de moins de cinq minutes.
- Grammes donnés par Home Assistant, sinon pourcentage d'une bobine pleine de cette référence ; jamais plus
  que le filament au départ. À 0 % : rien.
- Écart de 1 % ou moins : le chiffre, sans « Corriger » (l'AMS compte par 1 %).
- L'AMS a déjà déduit une impression en cours ou à valider, l'application pas encore : corriger la compterait deux fois.
  Vaut aussi pour une impression à valider sans bobine, ou d'une autre imprimante où la bobine était au début.
- « Corriger » est vérifié par le serveur : refusé si le chiffre a changé depuis l'affichage. C'est un relevé comme un autre, à
  modifier ou supprimer dans l'historique de la bobine.

## Approches

1. **Une ligne sur la fiche** (retenue) : visible quand on regarde la bobine, silencieuse sinon.
2. Une question sur l'accueil pour chaque bobine jamais notée : écartée, la personne ne veut pas être relancée.
3. Suivre l'AMS tout seul : écarté, son chiffre est moins juste que le calcul.

## Tâches

1. `print_estimate.py`, `GET` et `POST /api/prints/estimate/{spool_id}` ; tests/test_print_estimate.py.
2. Ligne de la fiche (`print-estimate.js`), traduction ; tests JS, parcours Chrome.
3. Relecture, journal, documentation, version bêta après la version officielle.
