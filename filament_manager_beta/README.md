# Gestion filaments

Module complémentaire pour Home Assistant, à installer en local, pour gérer son stock de bobines de filament d'imprimante 3D :

- bobines, restant, emplacements (AMS 1 et 2, bobine externe, stock) ;
- références (marque, modèle, matière, couleur) et réglages par buse ;
- commandes avec répartition des frais, coût de revient par bobine et comptabilité du stock en CHF ;
- sauvegarde et restauration depuis l'interface.

L'interface est en français et s'ouvre dans la barre latérale de Home Assistant.

Architectures prises en charge : `amd64` et `aarch64`.

Le guide d'installation pas à pas se trouve dans l'onglet **Documentation** du module (fichier `DOCS.md`). En résumé : copier le dossier `filament_manager` dans `/addons`, rechercher les mises à jour dans la boutique des modules complémentaires, puis installer le module depuis la section « Modules complémentaires locaux ».
