# Sauvegarde automatique — conception courte

## Intention
Ne jamais perdre ses données sans y penser : une sauvegarde par jour, conservée un mois, puis une par mois.

## Décisions (utilisateur)
- Une sauvegarde par jour (même archive .zip que « Sauvegarder », restaurable telle quelle).
- Conservation : toutes celles des 31 derniers jours ; au-delà, la plus récente de chaque mois (celle du dernier jour
  si Home Assistant tournait ce jour-là).
- Paramètres > Sauvegarde, « Sauvegarde automatique » :
  - Où : « Dans le module » (défaut), « Dans le dossier partagé de Home Assistant », « Les deux », « Désactivée ».
  - Sauvegardes mensuelles : « Toutes » (défaut) ou « Les 12 derniers mois ».
  - Liste des sauvegardes automatiques (date, taille, endroit) à télécharger.

## Mes choix
- Fichiers `auto-AAAA-MM-JJ.zip` ; module : `/data/backups/auto/` ; dossier partagé : `/share/<slug>/`
  (`/share/filament_manager`, la bêta `/share/filament_manager_beta` : jamais mélangées). config.yaml : `map: share:rw`.
- Vérification au démarrage puis toutes les heures : si la sauvegarde du jour manque à un endroit choisi, elle est
  écrite (fichier temporaire puis renommage) ; ensuite le tri de conservation est appliqué à cet endroit seulement.
  Changer d'endroit n'efface rien à l'ancien endroit.
- Dossier partagé inaccessible : indiqué dans la liste (« Dossier partagé inaccessible ») ; le module continue.

## Approches
1. **Tâche de fond dans le module** (retenue) : rien à installer, marche même sans automatisation HA.
2. Automatisation Home Assistant appelant une API : dépend d'une configuration par l'utilisateur ; écartée.
