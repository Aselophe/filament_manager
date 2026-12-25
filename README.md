<p align="center">
  <img src="docs/images/logo.png" width="112" alt="Logo Filothèque">
</p>

<h1 align="center">Filothèque</h1>

<p align="center">
  <strong>Le gestionnaire de bobines de filament pour Home Assistant.</strong><br>
  Stock, restant, places d'AMS, réglages d'impression, commandes et coûts — sur le téléphone comme sur le PC.
</p>

<p align="center"><strong>Français</strong> · <a href="README.en.md">English</a> · <a href="https://aselophe.github.io/filotheque/">Page de présentation</a></p>

<p align="center">
  <img alt="Home Assistant add-on" src="https://img.shields.io/badge/Home%20Assistant-module%20compl%C3%A9mentaire-41BDF5?logo=homeassistant&logoColor=white">
  <img alt="Version" src="https://img.shields.io/badge/version-0.8.4-5b4ff5">
  <img alt="Architectures" src="https://img.shields.io/badge/arch-amd64%20%7C%20aarch64-555">
  <img alt="Langue" src="https://img.shields.io/badge/interface-fran%C3%A7ais%20%7C%20anglais-0b5cad">
  <img alt="Licence MIT" src="https://img.shields.io/badge/licence-MIT-22a06b">
</p>

<p align="center">
  <img src="docs/images/apercu.png" alt="Filothèque : accueil avec l'impression en cours, fenêtre rapide d'une place d'AMS, fiche d'une bobine" width="900">
</p>

---

## Pourquoi Filothèque ?

Quand on a plusieurs dizaines de bobines, on finit par ne plus savoir **ce qui reste**, **où elles sont**, **quels
réglages marchent** et **combien elles ont coûté**. Filothèque répond à ces questions depuis la barre latérale de
Home Assistant :

- un **tableau de bord** qui montre chaque place de vos AMS et supports externes, avec le restant de la bobine et
  les réglages à utiliser ;
- un **suivi du restant** en pourcentage, en grammes ou en pesant la bobine (le support vide est déduit) ;
- vos **impressions**, notées à la main ou suivies par Home Assistant : les grammes sont alors retirés tout seuls à la fin ;
- vos **filaments** (marque, modèle, matière, couleur) avec leurs réglages par buse, votre avis et vos
  avertissements ;
- les **commandes**, la répartition des frais de port, le **coût réel** de chaque bobine et une **comptabilité**.

Tout reste chez vous : aucune ressource externe, aucun compte, aucune donnée envoyée ailleurs.

## Fonctions

### 🏠 Accueil
- Bobines posées sur vos imprimantes, avec ou sans AMS (AMS, AMS 2 Pro, AMS lite, AMS HT…), déclarées dans **Mon installation**.
- Pour chaque bobine en place : couleur entourée d'un **anneau du restant**, poids restant, réserve de bobines
  neuves, températures buse / plateau / caisson, facteur K, ratio de débit, débit max (affichage réglable : tout,
  températures seulement, ou rien).
- **En ce moment** : l'impression en cours, avec son avancement et, pour une Bambu Lab, l'heure de fin et les grammes déjà
  imprimés (imprimante suivie dans Home Assistant).
- **Place vide** : un toucher pour y mettre une bobine. Les filtres État, Marque (puis ses modèles), Matière et Couleur
  ne proposent que ce que vous avez ; les bobines entamées viennent d'abord.
- **Place occupée** : bouton ⇄ pour retirer ce qui vient d'être imprimé (−50 / −100 / −250 g, ou le poids exact), changer de
  bobine, la ranger (en choisissant où) ou la marquer terminée (avec confirmation), et lire ses réglages
  d'impression et la fiche fabricant.
- Valeur du stock (neuves, entamées, par marque, par matière), stock par matière avec ses couleurs, alertes
  « À racheter » (aussi par message de Home Assistant, si vous le voulez), bobines en commande.
- Raccourcis : scanner un code, noter une impression, nouvelle commande, comptabilité.

### 🖨️ Imprimantes et impressions
- Imprimantes de **toutes marques**, une ou plusieurs, avec ou sans AMS.
- **Noter une impression** à la main ou d'après le fichier du logiciel d'impression (`.gcode`, `.gcode.3mf`, `.bgcode`) ;
  historique avec filtres (période, matière, couleur, filament, résultat), filament utilisé et coût par mois.
- **Résultat** de chaque impression : réussie, avec défauts, ratée ou test, avec leur part dans la comptabilité, vos **notes**
  et une évaluation de 1 à 10.
- **Suivi facultatif** par Home Assistant (Bambu Lab, Klipper, Creality, Elegoo, Prusa, OctoPrint…) : impression en cours,
  alerte si la bobine ne suffira pas, grammes retirés tout seuls à la fin. En cas de doute sur la bobine ou le poids,
  l'application demande d'abord ; vous pouvez aussi choisir qu'elle demande toujours. Avec une Bambu Lab : image de la pièce, heure de fin,
  températures, humidité des AMS, caméra (en direct quand l'imprimante le permet) et photo de la pièce finie.
- **Corriger après coup** : changer les grammes ou la bobine d'une impression, ou annuler le retrait, même si la bobine a
  servi depuis.
- **Réglages gardés** avec chaque impression, à reprendre dans ceux du filament : relevés sur l'imprimante avec une Bambu Lab
  (températures, vitesse…), sinon ceux que vous avez notés.
- **Bobines Bambu Lab reconnues** par leur puce : une fois associées, elles sont notées toutes seules à la bonne place de l'AMS.
  Si l'imprimante voit une place vide alors qu'une bobine y est notée, l'accueil propose de la ranger.

### 🧵 Bobines et filaments
- Liste regroupée par marque puis couleur, avec recherche, filtres (marque, matière, couleur, état, lieu) et
  cumul par filament (neuves, entamées, terminées, restant, coût).
- Fiche bobine : restant (%, g net ou poids brut), historique des relevés, courbe du filament utilisé, impressions faites, emplacement, photos, sortie du stock
  (vendue, donnée, jetée), duplication.
- Une bobine qui arrive à 0 g selon le calcul reste « **À vérifier** » : c'est vous qui dites si elle est finie.
- Création de **plusieurs bobines identiques** d'un coup, avec prix par bobine ou pour le lot.
- Filaments avec **codes-barres** (scan par caméra ou douchette USB), choix de couleur rapide (palette,
  couleurs déjà utilisées, nuances), translucide. Modèle facultatif ; liste simple ou en cascade.
- **Étiquettes** avec code QR, à l'unité ou en planche A4 : le scanner ouvre la fiche de la bobine.
- **Réglages communs à toutes les couleurs** d'un même filament : fiche fabricant (plages de températures,
  vitesse, séchage…) et réglages par buse, saisis une seule fois.

### ⭐ Mon avis et ⚠ avertissements
- Sur chaque filament : **note de 1 à 10**, commentaire, statut **OK / Plus livrable / Bloqué / Pas
  compatible**, visibles partout où on choisit une bobine.
- **Avertissements** que vous définissez (« Appliquer de la colle », « Se coince dans l'AMS »…), cochés sur un
  filament, pour une couleur ou pour toutes : rappelés chaque fois qu'une de ces bobines est mise sur l'imprimante, et toujours
  consultables via un triangle ⚠.

### 🧾 Commandes et comptabilité
- Commandes par fournisseur avec frais répartis sur les bobines, réception bobine par bobine ou « Tout
  recevoir » (« Commandé » puis rangé), suivi des livraisons partielles.
- **Clients** : fiche (nom, adresse, e-mail, téléphone), recherche, client facultatif à chaque vente
  (sinon « client inconnu ») et historique de ses achats, avec le bénéfice.
- Comptabilité par période : dépensé, utilisé, impressions réussies et ratées, prix moyen au kg, répartition par marque / matière /
  fournisseur, graphique, filaments les plus consommés, sorties du stock, **exports CSV**.
- Alertes de stock par matière, couleur ou filament, en grammes ou en bobines neuves.

### 🎨 Interface
- Pensée **téléphone d'abord**, confortable sur PC (barre latérale).
- Mode **clair, sombre ou automatique**, **5 couleurs d'accent** au choix.
- **Français et anglais**, devise au choix (CHF, EUR, USD…).
- Peut s'ajouter à l'écran d'accueil du téléphone, avec son icône.

### 💾 Données et sauvegardes
- Sauvegarde téléchargeable (données + photos) et restauration, avec copies de sécurité automatiques.
- Sauvegarde automatique quotidienne, dans le module et/ou dans le dossier partagé de Home Assistant.
- Les sauvegardes de Home Assistant incluent les données du module.
- Vous choisissez combien de temps garder l'historique des impressions et leurs images.

## Captures d'écran

| Impression en cours | Places d'AMS | Fenêtre rapide ⇄ | Mettre une bobine |
|:---:|:---:|:---:|:---:|
| <img src="docs/images/accueil.png" width="200" alt="Impression en cours"> | <img src="docs/images/ams.png" width="200" alt="Places d'AMS"> | <img src="docs/images/fenetre-rapide.png" width="200" alt="Fenêtre rapide ⇄"> | <img src="docs/images/mettre-bobine.png" width="200" alt="Mettre une bobine"> |

| Impressions | Bobines | Fiche bobine | Filaments |
|:---:|:---:|:---:|:---:|
| <img src="docs/images/impressions.png" width="200" alt="Impressions"> | <img src="docs/images/bobines.png" width="200" alt="Bobines"> | <img src="docs/images/fiche-bobine.png" width="200" alt="Fiche bobine"> | <img src="docs/images/filaments.png" width="200" alt="Filaments"> |

| Mon avis | Avertissements | Comptabilité | Mode sombre |
|:---:|:---:|:---:|:---:|
| <img src="docs/images/avis.png" width="200" alt="Mon avis"> | <img src="docs/images/rappel.png" width="200" alt="Avertissements"> | <img src="docs/images/compta.png" width="200" alt="Comptabilité"> | <img src="docs/images/sombre.png" width="200" alt="Mode sombre"> |

<p align="center"><img src="docs/images/pc-accueil.png" alt="Filothèque sur PC" width="900"></p>

*Captures faites avec des données d'exemple.*

## Installation

Filothèque est une **application de Home Assistant** (appelée « module complémentaire » ou « add-on » avant
Home Assistant 2026.2) : il faut Home Assistant OS ou Supervised. Architectures : `amd64` et `aarch64`.

> [!IMPORTANT]
> Filothèque s'installe depuis le **Magasin d'applications**, pas depuis la **Marketplace** (anciennement HACS).
> Si vous collez le lien du dépôt dans la Marketplace, elle le refuse avec le message
> « holds apps, the Marketplace does not install apps ».

### En un clic

[![Ajouter le dépôt à Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FAselophe%2Ffilotheque)

Le bouton ouvre votre Home Assistant, avec l'adresse du dépôt déjà remplie : confirmez avec **Ajouter**, puis
continuez à l'étape 3 ci-dessous.

### À la main

1. Dans Home Assistant : **Paramètres → Applications → Installer une application**. Le **Magasin d'applications**
   s'ouvre (avant Home Assistant 2026.2 : **Paramètres → Modules complémentaires → Boutique des modules
   complémentaires**).
2. Menu **⋮** (en haut à droite) → **Dépôts**, ajoutez :
   ```
   https://github.com/Aselophe/filotheque
   ```
3. Dans le magasin, le module **Gestion filaments** apparaît (l'application s'appelle Filothèque).
   S'il n'apparaît pas, rechargez la page. Cliquez sur **Installer**, puis **Démarrer**.
4. Activez **Afficher dans la barre latérale** : l'entrée « Filaments » ouvre l'application.

### Premiers pas

1. **Paramètres → Mon installation** : vos imprimantes, leurs AMS si vous en avez, et vos
   emplacements de stock (étagère, cave…).
2. **Paramètres** : marques (avec le poids du support vide), matières, fournisseurs, types de buse, et si vous le
   souhaitez vos avertissements.
3. **Buses** : ajoutez vos buses et indiquez celle qui est montée.
4. **Bobines → Nouvelle bobine**, puis **Nouveau filament** : le filament et sa bobine sont créés ensemble. Pour
   plusieurs bobines achetées d'un coup, passez par une commande.
5. Sur l'accueil, touchez une place vide de l'AMS pour y mettre une bobine.

La documentation complète (données, sauvegardes, caméra, heure, mise à jour) est dans l'onglet
**Documentation** du module : [`filament_manager/DOCS.md`](filament_manager/DOCS.md).

## Mise à jour

**Paramètres → Applications → Installer une application**, menu **⋮ → Rechercher des mises à jour**, puis
**Mettre à jour** sur le module.
Les données sont conservées ; la base se met à jour toute seule au premier démarrage.
Téléchargez une sauvegarde (Paramètres de l'application) avant une mise à jour importante.

Le [journal des modifications](filament_manager/CHANGELOG.md) détaille chaque version.

## Version normale et version bêta

Le dépôt contient deux modules :

| Module | Dossier | Pour qui |
|---|---|---|
| **Gestion filaments** | [`filament_manager/`](filament_manager) | l'usage de tous les jours |
| **Gestion filaments (bêta)** | [`filament_manager_beta/`](filament_manager_beta) | essayer les nouveautés avant tout le monde |

Les deux peuvent tourner en même temps : **leurs données sont séparées**. Ce que vous faites dans la bêta
(bobines, réglages, avis…) ne passe **pas** tout seul dans le module normal, même quand la nouveauté y devient
définitive. Pour copier vos données d'un module à l'autre, faites une sauvegarde puis une restauration :

1. dans le module qui a les bonnes données : **Paramètres > Sauvegarde > Télécharger une sauvegarde** ;
2. dans l'autre : **Paramètres > Sauvegarde > Restaurer une sauvegarde** avec ce fichier.

Du module normal vers la bêta, un bouton de la bêta fait les deux : **Paramètres > Données du module normal**.

La restauration remplace toutes les données du module qui la reçoit (une copie de sécurité est gardée). Elle
fonctionne si ce module est **à la même version ou plus récent** que celui de la sauvegarde ; sinon elle est
refusée, ou reprise sans ses nouveautés. Donc : du module normal vers la bêta, toujours ; de la bêta vers le module normal,
une fois la version définitive installée.

Vous passez de la bêta au module normal ? **Arrêtez ensuite la bêta.** Vos réglages d'alertes et l'imprimante suivie sont
copiés aussi : si les deux modules tournent, chaque message arrive deux fois.

## Développement

Le module est une application **FastAPI** (Python) avec une base **SQLite**, et une interface en **JavaScript
sans framework ni dépendance externe** (modules ES, CSS maison). Le français écrit dans le code est la
langue de référence ; les traductions anglaises sont dans `app/static/js/i18n-en.js` (clé = texte français).

```
filament_manager/            module normal (Dockerfile, config.yaml, DOCS.md, CHANGELOG.md)
  app/
    main.py                  application FastAPI, fichiers de l'interface
    schema.sql, db.py        schéma et migrations automatiques (version de la base dans PRAGMA user_version)
    routers/                 API : bobines, filaments, commandes, statistiques, sauvegardes…
    static/                  interface : index.html, style.css, js/ (une vue par page)
filament_manager_beta/       même chose, version bêta
scripts/make-beta.sh         génère la bêta à partir d'une version du module normal
scripts/captures.mjs         refait les captures d'écran de cette page avec des données d'exemple
site/                        page de présentation (français et anglais), publiée sur GitHub Pages
tests/                       tests Python (API), JavaScript (calculs) et parcours dans le navigateur
```

### Lancer en local

```bash
cd filament_manager
pip install -r requirements.txt
DATA_DIR=/tmp/filotheque SHARE_DIR=/tmp/filotheque-share uvicorn app.main:app --port 8099
# puis http://localhost:8099
```

### Tests

```bash
pip install -r filament_manager/requirements.txt pytest httpx
python -m pytest tests                              # API, module normal
ADDON=filament_manager_beta python -m pytest tests  # API, bêta

node --test tests/js/*.mjs                             # calculs de l'interface

npm install                                         # playwright-core
PYTHON=$(which python) node tests/e2e/smoke.mjs     # parcours complets dans Chrome
ADDON=filament_manager_beta PYTHON=$(which python) node tests/e2e/smoke.mjs
```

Les tests propres à une nouveauté de la bêta sont ignorés sur le module normal tant qu'elle n'y est pas.

## Contribuer

Les idées, les retours et les améliorations sont les bienvenus :

- **un bug ou une idée** : ouvrez une [issue](https://github.com/Aselophe/filotheque/issues/new/choose) avec le
  formulaire « Signaler un bug » ou « Proposer une idée » ;
- **du code** : lisez le [guide pour contribuer](CONTRIBUTING.md) (règles du projet, lancer en local, tests), puis
  proposez une pull request.

## Licence

Filothèque est publié sous [licence MIT](LICENSE) : vous pouvez l'utiliser, le modifier et le partager librement,
en gardant la mention de l'auteur.

---

<p align="center"><sub>Fait avec soin pour les imprimeurs 3D qui ont trop de bobines.</sub></p>
