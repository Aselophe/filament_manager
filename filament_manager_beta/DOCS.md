> **Version d'essai (0.4.4-beta.12).** Ce module bêta est indépendant de « Gestion filaments » :
> ses données sont séparées et il peut tourner en même temps. Pour essayer avec vos bobines,
> cliquez « Télécharger une sauvegarde » dans les Paramètres du module normal, puis
> « Restaurer une sauvegarde » dans les Paramètres de la bêta.
> Rien de ce que vous faites dans la bêta ne touche le module normal. En revanche, ne restaurez
> pas une sauvegarde de la bêta dans le module normal : ses emplacements de stock y sont inconnus.

# Gestion filaments

Ce module suit votre stock de bobines de filament : restant, emplacement dans les AMS, réglages par buse, achats et coûts en CHF.

## Installation

Ce module s'installe en local, sans passer par un dépôt en ligne. Les intitulés exacts des menus de Home Assistant peuvent varier légèrement selon la version.

1. Rendez le dossier de configuration accessible depuis votre ordinateur. Deux possibilités :
   - le module « Samba share » : une fois démarré, le partage réseau affiche un dossier `addons` ;
   - ou le module « Terminal & SSH », pour copier les fichiers en ligne de commande.
2. Copiez le dossier `filament_manager` (le dossier entier, avec tout son contenu) dans le dossier `addons` de Home Assistant (`/addons`). On doit obtenir, par exemple, `addons/filament_manager/config.yaml`.
3. Dans Home Assistant, ouvrez **Paramètres > Modules complémentaires > Boutique des modules complémentaires**.
4. Cliquez sur le menu **⋮** (trois points, en haut à droite) puis sur **Rechercher des mises à jour**. Rechargez la page si nécessaire.
5. Une section **Modules complémentaires locaux** apparaît : ouvrez « Gestion filaments » et cliquez sur **Installer**.
6. Une fois l'installation terminée, cliquez sur **Démarrer**.
7. Activez **Afficher dans la barre latérale**. Le module apparaît alors sous le nom « Filaments » dans le menu de gauche.

Si la section « Modules complémentaires locaux » n'apparaît pas, vérifiez que le dossier est bien directement dans `addons` (et non dans un sous-dossier) et que le fichier `config.yaml` s'y trouve.

## Où sont les données

Toutes les données (base de données et photos des bobines) sont conservées dans le dossier de données du module, géré par Home Assistant. Elles survivent à un redémarrage, à une mise à jour et à une réinstallation du module tant que celui-ci n'est pas désinstallé.

Les sauvegardes de Home Assistant (**Paramètres > Système > Sauvegardes**) incluent les données du module. Une sauvegarde complète, ou une sauvegarde partielle où « Gestion filaments » est coché, suffit pour les retrouver.

Pendant une sauvegarde de Home Assistant, le module est arrêté brièvement puis redémarré automatiquement : la base de données est ainsi copiée dans un état cohérent. L'application est indisponible pendant ces quelques instants.

## Sauvegarde manuelle et restauration

Dans l'application, ouvrez **Paramètres**, section **Sauvegarde** :

- **Télécharger une sauvegarde** produit une archive (fichier zip) contenant les données et les photos. Conservez-la ailleurs que sur Home Assistant.
- **Restaurer une sauvegarde** remplace toutes les données actuelles par celles de l'archive choisie, après confirmation. Une copie de sécurité des données remplacées est conservée dans le dossier de données du module. Une archive invalide est refusée sans toucher aux données en place.
- **Copies de sécurité** : avant chaque restauration, les données remplacées sont copiées dans une archive (`avant-import-AAAAMMJJ-HHMMSS.zip`). Les 5 copies les plus récentes sont conservées, les plus anciennes sont supprimées automatiquement. Elles sont listées sous le bouton de restauration, avec leur date et leur taille, et peuvent être téléchargées puis restaurées comme une sauvegarde ordinaire.

## Sauvegarde automatique

Le module fait seul une sauvegarde par jour (même archive que « Télécharger une sauvegarde »), au démarrage puis
dans l'heure qui suit le changement de jour. Toutes celles du dernier mois sont gardées ; au-delà, une par mois
(la dernière du mois) : les 12 dernières (par défaut) ou toutes, selon le réglage. La place totale utilisée est
affichée avec la liste.

Dans **Paramètres > Sauvegarde automatique**, choisissez où les ranger :

- **Dans le module** : dans le dossier de données du module (effacé si le module est désinstallé ; pas recopié
  dans les sauvegardes de Home Assistant, qui contiennent déjà les données elles-mêmes).
- **Dans le dossier partagé de Home Assistant** : `/share/filament_manager_beta`, visible avec Samba ou l'éditeur de
  fichiers ; conservé si le module est désinstallé.
- **Les deux**, ou **Désactivée**.

Les sauvegardes sont listées sous ce réglage et se téléchargent ; pour revenir en arrière, utilisez
« Restaurer une sauvegarde » avec le fichier téléchargé.

## Caméra et codes-barres

Le scan de code-barres en direct utilise la caméra du téléphone ou de l'ordinateur. Les navigateurs ne l'autorisent que sur une page en HTTPS : si votre Home Assistant est ouvert en HTTP simple (par exemple `http://adresse-locale:8123`), le scan en direct n'est pas disponible. Dans ce cas, l'application propose de prendre une photo du code-barres, ou vous pouvez utiliser une douchette USB (le code est alors saisi dans le champ de recherche).

## Heure

Les dates et heures enregistrées suivent le fuseau horaire de Home Assistant, transmis au module au démarrage. Réglez-le dans **Paramètres > Système > Général**.

## Mise à jour

1. Remplacez le dossier `addons/filament_manager` par la nouvelle version (via Samba ou SSH, comme à l'installation). Les données ne sont pas dans ce dossier : elles ne sont pas touchées.
2. Ouvrez le fichier `config.yaml` du dossier et augmentez le numéro de `version` (par exemple `"0.1.0"` devient `"0.1.1"`). Sans cela, Home Assistant ne détecte pas la nouvelle version.
3. Dans **Paramètres > Modules complémentaires > Boutique des modules complémentaires**, menu **⋮** puis **Rechercher des mises à jour**.
4. Ouvrez « Gestion filaments » et cliquez sur **Mettre à jour**.

Avant une mise à jour, téléchargez une sauvegarde depuis les Paramètres de l'application.
