# Ce que l'imprimante voit dans chaque place — conception

Demande : « il reçoit pas les valeurs des AMS ? ». Choix du propriétaire : « Afficher et proposer la bobine ».

**Pourquoi** : ne plus recopier dans Filothèque ce que l'AMS sait déjà.
**Non-objectif** : changer le stock ou le restant tout seul. L'imprimante propose, la personne choisit.

## Ce qu'on voit

- Accueil, sur chaque place suivie : « Imprimante : ● PLA · 62 % ». Matière et couleur ; le reste seulement si l'AMS le
  connaît vraiment (puce RFID d'une bobine Bambu Lab, ou poids donné) : sans puce, il donne 0 ou −1, qui ne veut rien dire.
- Place vide dans Filothèque, occupée dans l'imprimante : matière et couleur à la place de « Vide », et « Choisir la bobine ».
- « Mettre une bobine » et « Changer de bobine » montrent d'abord les bobines du stock qui correspondent : même famille de
  matière, couleur proche, pas déjà sur une imprimante ; la plus proche d'abord, entamée avant neuve.
- AMS vu par l'imprimante mais pas déclaré : signalé, avec le lien vers « Mon installation » ; « C'est normal » le fait taire.
- L'avertissement « aucune bobine n'est notée » disparaît : la place le montre déjà.

- Retour du 23 décembre, sur une vraie X2D : le bouton « Impression » ouvrait une fenêtre vide pendant une impression suivie.
  Il montre maintenant celle en cours, ses bobines et les grammes prévus ; « Noter une impression » prévient du double compte.

## Approches

1. Étendre le relevé de 30 s déjà fait (retenue) : aucune demande de plus à Home Assistant.
2. Lire à l'ouverture de l'accueil : plus frais, mais l'accueil attendrait Home Assistant.
3. Reconnaître la bobine par sa puce et la noter toute seule : seulement pour les bobines Bambu Lab ; pas demandé.

Relevé de plus de cinq minutes, imprimante éteinte ou marque qui ne donne pas ses places : rien n'est affiché.

## Tâches

1. Relevé : `loaded[place]` gagne `percent`, `grams` ; tests dans test_ha_printers.
2. `/api/prints/live` : `trays` { emplacement : ce qui est vu }, `uses` ; `/api/prints/matches?location=` ; test_prints.
3. Accueil et fenêtre de choix ; tests JS, parcours Chrome (ce).
4. Essai dans Home Assistant avec les données X2D, captures, documentation, relecture, version 0.7.4-beta.1.
