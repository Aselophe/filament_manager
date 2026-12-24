# Reconnaître les bobines Bambu Lab — conception

Demande : « ok ça marche pour moi », en réponse à « Voulez-vous que j'ajoute la reconnaissance automatique par l'AMS ? Elle ne
servirait qu'aux bobines Bambu Lab, pas à vos Azure Film. »

**Pourquoi** : mettre une bobine Bambu Lab dans l'AMS suffit ; plus besoin de le noter dans Filothèque.
**Non-objectifs** : lire les puces avec le téléphone ; changer le restant d'après l'AMS ; créer une bobine toute seule.
**À éviter** : déplacer ou associer la mauvaise bobine sans que cela se voie.

## Ce qu'on voit

- **Première fois** : une bobine de marque Bambu Lab est notée à une place, l'AMS y lit une puce inconnue, matière et couleur
  vont ensemble : la puce est retenue pour cette bobine. Rien à faire. Sinon, « Choisir la bobine » comme aujourd'hui.
- **Ensuite** : la bobine est notée toute seule à la place où l'AMS la voit, même si elle vient du stock ou d'une autre place.
  Celle qui y était notée repasse en « Stock ». La place dit « PLA · 62 % · reconnue ».
- **Désaccord** : l'AMS reconnaît une autre bobine que celle notée, ou une puce jamais vue alors que la bobine notée en a une.
  « À vérifier » le dit, avec « C'est bien elle », qui associe la puce à la bobine notée.
- Fiche de la bobine : « Puce Bambu Lab : reconnue par l'AMS ».

## Règles

- Identité : `tray_uuid`, commun à la bobine. `tag_uid` est propre à chacune des deux puces collées de part et d'autre : selon la
  place, l'AMS lit l'une ou l'autre. Une bobine n'a qu'une puce retenue : une correction remplace la précédente.
- Déplacer seulement quand la puce **change** à une place : un choix fait à la main n'est jamais défait à la lecture suivante.
- Une seule lecture sans puce ne compte pas : l'AMS peut rater une lecture.
- Retenir seulement après deux lectures de suite avec la même bobine notée, et jamais une puce qui appartient déjà à une bobine, même terminée : on note
  souvent « Terminée » avant de changer la bobine dans l'AMS.
- Une bobine terminée ou sortie du stock n'est jamais remise en place toute seule.
- Le déplacement se fait après l'enregistrement d'une impression finie : elle garde ses bobines.
- Table à part (`spool_chips`, version 13) : le module normal ignore les tables qu'il n'a pas, mais refuserait une colonne.

## Approches

1. **Retenir la puce à la première utilisation, puis noter tout seul** (retenue) : rien à saisir.
2. Demander confirmation pour chaque puce : plus sûr, mais une question par bobine.
3. Deviner la bobine par matière, couleur et reste : se trompe entre deux bobines identiques, ce que la puce sert à éviter.
