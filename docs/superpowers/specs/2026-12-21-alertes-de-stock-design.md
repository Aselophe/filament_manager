# Alertes de stock (« À racheter ») — conception courte

## Intention

Prévenir quand il est temps de racheter du filament. L'utilisateur choisit ce qu'il surveille
(une matière, toutes marques confondues, ou une référence précise) et, pour chaque alerte, l'unité :
grammes restants ou nombre de bobines neuves. Le propriétaire utilisera « bobines neuves » ; d'autres
utilisateurs voudront des grammes : le choix est par alerte. Priorité : simple et compréhensible par tous,
formulé en phrases.

## Décisions (validées)

- Le « Seuil bas » existant (Paramètres › Règles, par bobine : « cette bobine est presque finie ») reste
  tel quel. Les alertes de stock s'ajoutent (« il est temps de racheter »).
- Cible : une matière **ou** une référence (pas une bobine numérotée).
- Unité par alerte : `g` = restant de toutes les bobines neuves et entamées de la cible ;
  `neuves` = nombre de bobines au statut « neuve ». Terminées et sorties du stock ne comptent jamais.
- Déclenchement : valeur actuelle **strictement inférieure** au seuil (« moins de 2 bobines neuves » :
  alerte à 1 ou 0).
- Prévenir dans l'application seulement (pas de notification Home Assistant pour l'instant).

## Interface

- Paramètres : carte **« Alertes de stock »** sous « Règles » : liste en phrases
  (« PLA (toutes marques) — moins de 2 kg », « Bambu PLA Basic Noir — moins de 2 bobines neuves »),
  Modifier / Supprimer, bouton **« Ajouter une alerte »**.
- Fenêtre d'alerte : « Que surveiller ? » (Une matière / Une référence, puis le menu correspondant) ;
  « Prévenir quand il reste moins de » [nombre] [bobines neuves | grammes] ; phrase de contrôle en direct :
  « Prévenu quand il restera moins de 2 bobines neuves de Bambu PLA Basic Noir. Aujourd'hui : 3 bobines
  neuves, pas d'alerte. » (ou « … alerte déclenchée »).
- Fiche d'une référence : bouton « Créer une alerte » (ou « Modifier l'alerte » s'il y en a une),
  fenêtre pré-remplie sur cette référence.
- Tableau de bord : carte **« À racheter »** en tête, seulement s'il y a au moins une alerte déclenchée :
  « PLA : 1 400 g restants (alerte sous 2 000 g) » ; « Bambu PLA Basic Noir : 1 bobine neuve (alerte sous 2) ».
  Lien : référence → sa fiche ; matière → liste des bobines filtrée sur cette matière (`#/bobines?material_id=…`).

## Approches considérées

1. **Table d'alertes dédiée, calcul côté serveur** (retenue) : une ligne par alerte, valeur calculée à
   chaque lecture à partir des bobines ; le tableau de bord et la page Paramètres lisent la même chose.
2. Champs « seuil » sur les tables matières et références : moins de code, mais deux endroits à gérer et
   pas de liste unique des alertes à montrer.
3. Calcul côté navigateur seulement : la fenêtre de contrôle en a besoin, mais le tableau de bord ne doit
   pas recharger toutes les bobines ; le serveur reste la référence.

## Choix laissés au constructeur (pris par l'assistant)

- Une seule alerte par cible (matière ou référence) : en créer une seconde est refusé
  (« Une alerte existe déjà pour PLA ») ; on la modifie.
- Seuil : entier ≥ 1 (grammes ou bobines).
- Suppression d'une matière ou d'une référence : ses alertes partent avec (ON DELETE CASCADE).
- Migration `user_version` 3 → 4 ; sauvegarde : la table est incluse ; une archive plus ancienne sans
  cette table se restaure avec zéro alerte.
- Grammes saisis en g (le champ accepte « 2000 ») ; affichage avec le format de grammes existant.
