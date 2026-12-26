> **Version d'essai (0.8.4-beta.1).** Ce module bêta est indépendant de « Gestion filaments » :
> ses données sont séparées et il peut tourner en même temps. Pour essayer avec vos bobines :
> **Paramètres > Données du module normal > Copier les données dans la bêta**.
> Ce que vous faites dans la bêta ne touche jamais le module normal, et n'y passe pas tout seul :
> voir « Passer ses données d'un module à l'autre » plus bas.

# Gestion filaments — Filothèque

Ce module (l'application Filothèque) suit votre stock de bobines de filament : restant, emplacement dans les AMS, réglages par buse, achats et coûts dans votre devise (CHF par défaut, au choix dans les Paramètres).

## Installation

1. Dans Home Assistant, ouvrez **Paramètres > Applications > Installer une application** : le **Magasin d'applications** s'ouvre. N'utilisez pas la **Marketplace** (anciennement HACS), elle refuse ce dépôt.
2. Menu **⋮** (en haut à droite) > **Dépôts** : ajoutez `https://github.com/Aselophe/filotheque`, puis fermez.
3. Rechargez la page : la section du dépôt « Filothèque » apparaît. Ouvrez « Gestion filaments (bêta) » et cliquez sur **Installer**.
4. Une fois l'installation terminée, cliquez sur **Démarrer**.
5. Activez **Afficher dans la barre latérale**. Le module apparaît alors sous le nom « Filaments bêta » dans le menu de gauche.

Avant Home Assistant 2026.2, les applications s'appelaient « modules complémentaires » : ouvrez alors
**Paramètres > Modules complémentaires > Boutique des modules complémentaires**. Les intitulés exacts peuvent varier selon la version.

### Installation locale (sans dépôt)

Pour installer une copie modifiée, copiez le dossier `filament_manager_beta` entier dans le dossier `addons` de Home Assistant (avec le module « Samba share » ou « Terminal & SSH »), de façon à obtenir `addons/filament_manager_beta/config.yaml`. Dans le magasin, menu **⋮** > **Rechercher des mises à jour** : le module apparaît dans **Modules complémentaires locaux**.

## Au quotidien

**Premiers pas.** L'accueil d'une application vide propose les deux étapes : votre installation (imprimantes, AMS si
vous en avez, lieux de rangement), puis une première **bobine**. Avec **Nouveau filament**, sa marque, sa matière et sa couleur se
tapent dans le même formulaire : le **filament** est créé en même temps, ou repris si vous l'avez déjà. Un filament, c'est une marque, une matière et
une couleur ; vous pouvez en avoir plusieurs bobines.

**Quand vous imprimez.** Sur l'accueil, touchez **⇄** sur une bobine en place : retirer 50, 100 ou
250 g, ou le poids exact donné par votre logiciel d'impression, changer de bobine, la ranger ou la marquer terminée, lire ses réglages d'impression et la fiche fabricant. Sur la
fiche d'une bobine, **Corriger le restant** le note en %, en grammes, ou en poids lu sur la balance (la bobine vide est déduite).

**À 0 g selon l'application.** Le poids noté peut être faux, donc la bobine n'est pas « Terminée » d'office : elle garde sa
place et affiche « À vérifier ». Répondez « Elle est finie », ou notez ce qu'il en reste environ. Avec le suivi des impressions,
elle passe à « Terminée » à la validation des grammes si l'AMS l'a vue se vider pendant l'impression.

**Vos imprimantes.** **Paramètres > Mon installation** : une ligne par imprimante, de n'importe quelle marque. Indiquez
combien de bobines sont posées dessus, et vos boîtiers (AMS, AMS HT, CFS, ACE…) seulement si vous en avez.

**Noter une impression.** Bouton **Impression** de l'accueil. Choisissez le fichier de votre logiciel d'impression
(`.gcode`, `.gcode.3mf` ou `.bgcode`) : les grammes se remplissent, il reste à vérifier la bobine. Sans fichier, tapez
les grammes. Le fichier est lu sur votre appareil, il n'est jamais envoyé. Ceci marche sans rien d'autre.

**Suivre les impressions (facultatif).** Si votre imprimante est déjà dans Home Assistant, choisissez-la dans
**Paramètres > Suivi des impressions**. L'accueil montre alors l'impression en cours et prévient si la bobine ne suffira pas
ou si l'imprimante voit une autre bobine que celle notée. À la fin, les grammes sont retirés tout seuls, et l'accueil demande
seulement comment est la pièce. Ce que chaque imprimante donne :

| Imprimante | Intégration | Ce que l'application reçoit |
| --- | --- | --- |
| Bambu Lab, avec ou sans AMS | ha-bambulab | les grammes de chaque bobine |
| Klipper (Voron, Creality K1, Sovol…) | Moonraker | la longueur utilisée, convertie en grammes |
| Creality | Creality (K1, K2…) | la longueur utilisée, convertie en grammes |
| Elegoo | Elegoo | les grammes ou la longueur, selon le modèle |
| Prusa, OctoPrint | PrusaLink, OctoPrint | la fin de l'impression : vous tapez les grammes, ou vous donnez le fichier |
| Autre | n'importe laquelle | choisissez vous-même les capteurs dans « Capteurs lus » |

- **Ce que voit l'imprimante** (Bambu Lab) : chaque place de l'accueil montre la matière, la couleur, et le reste si la bobine a
  une puce Bambu Lab. Si aucune bobine n'y est notée, **Choisir la bobine** propose celles de votre stock qui correspondent.
  Si l'imprimante voit vide une place où une bobine est notée, l'accueil le dit : **Ranger la bobine** demande où et libère la place.
- **Bobines Bambu Lab reconnues** : notez une bobine à sa place une première fois ; sa marque doit contenir « Bambu ».
  L'application retient sa puce en une minute environ, et la place affiche « reconnue ». Si l'accueil signale une autre couleur
  ou matière alors que c'est la bonne, touchez **C'est normal**. Pour une couleur mal notée, **Corriger la
  couleur** montre les deux couleurs et leurs codes avant de changer celle du filament. Ensuite, mettez-la dans n'importe quelle place de l'AMS : elle
  y est notée toute seule, et celle qui y était notée repasse en « Stock ». Une bobine terminée ou sortie du stock ne revient
  jamais toute seule. Si l'AMS en reconnaît une autre que celle notée, l'accueil le dit : **C'est bien elle** associe la puce à
  la bobine notée. Les autres marques n'ont pas cette puce.
- **Reste estimé par l'AMS** (bobine reconnue par sa puce) : la fiche de la bobine le montre sous le restant. C'est une estimation :
  le calcul de l'application est en général plus juste, sauf pour une bobine déjà entamée que vous n'avez jamais notée, comptée
  pleine. **Corriger** reprend le chiffre de l'AMS ; sans rien toucher, rien ne change. Pendant une impression, ou tant qu'elle
  n'est pas validée, attendez : ses grammes seraient comptés deux fois.
- **Image, humidité et caméra** (Bambu Lab, avec ha-bambulab) : l'accueil montre l'image du modèle en cours et l'humidité de
  chaque AMS ; à la validation, chaque impression montre sa pièce et la garde
  dans l'historique et sur la fiche de la bobine, aussi longtemps que vous le choisissez (voir **Historique et images**). La page **Impressions** montre aussi la caméra
  pendant l'impression, avec une image toutes les dix secondes. Touchez-la pour la voir en direct, touchez-la encore pour arrêter.
  Pendant le direct, un compteur avance avec la vidéo ; si elle se fige, « Image arrêtée » s'affiche et la connexion reprend seule. Ce que Home Assistant n'a pas n'est pas affiché : pour l'image, l'imprimante a parfois besoin d'une clé USB ou
  d'une carte ; pour la caméra d'une X1, H2, P2S ou X2D, activez dans l'imprimante l'accès à la vidéo sur le réseau local
  (« LAN Mode Liveview »).
- **Plein écran** : touchez l'image du modèle ou la photo de fin, ou l'icône dans le coin de la caméra. La croix referme. Sur un
  téléphone tenu droit, une image en largeur est tournée : couchez le téléphone. Sur iPhone, l'image remplit l'application
  plutôt que l'écran entier.
- **Photo de fin** (Bambu Lab, avec ha-bambulab) : dès que l'impression finit ou s'arrête, l'application garde ce que montre la caméra.
  La photo aide à dire si la pièce est réussie, et reste dans l'historique ; elle suit les mêmes durées que les images. Rien n'est
  envoyé à l'imprimante : si la lumière du caisson est éteinte, il n'y a pas de photo. L'application réessaie pendant deux minutes.
- **Réglages de l'impression en cours** (Bambu Lab, avec ha-bambulab) : l'accueil montre l'heure de début, la fin prévue, le temps restant et les températures
  de la buse, du plateau et du caisson ; la page **Impressions** ajoute le temps d'impression, les températures réglées, chaque buse, la couche et la
  vitesse. Home Assistant ne donne la valeur K que pour les A1, A2 et P1 : pour les autres (X2D, X1, H2, P2S), c'est celle que vous
  avez notée dans les réglages du filament pour la buse montée, écrite « K noté ». **Noter la valeur K**, dans la page **Impressions**, l'ajoute pendant l'impression ou après.
- **« ≈ 35 / 90 g »** : grammes déjà imprimés, estimés d'après l'avancement, sur le poids prévu. Avec plusieurs bobines, c'est le
  total : Home Assistant ne dit pas combien chacune a déjà donné.
- **Réglages gardés avec chaque impression** : dépliez une impression de l'historique pour voir les températures, le diamètre de
  buse, la vitesse la plus élevée, les couches, la durée, la valeur K et le débit. La fiche de la bobine les montre en une ligne
  par impression, pour comparer vos essais. Ils ne changent plus quand vous modifiez les réglages du filament.
  - Température : celle réglée le plus longtemps. Vitesse : le mode et son pourcentage, Home Assistant ne donne pas de mm/s.
  - « Réglages notés » : ceux de l'application pour ce filament et la buse montée, copiés à la fin de l'impression.
  - **Reprendre ces réglages** remplit les réglages du filament, pour la buse montée, avec ceux de l'impression : vérifiez, puis
    enregistrez. Rien n'est envoyé à l'imprimante. Avec plusieurs bobines, le bouton n'apparaît pas ; avec deux buses, la température de buse reste à remplir.
  - Les impressions d'avant la 0.7.22 n'ont que leur début et leur durée, si elles étaient suivies.
- Une impression suivie n'est pas à noter : elle apparaît dans Impressions à la fin.
- **À la fin d'une impression**, réussie, ratée ou arrêtée, les grammes sont retirés aussitôt : « 45 g déjà retirés de… ». Il reste
  à dire comment est la pièce ; répondre ne retire rien de plus. Sans réponse, le message part au bout d'un jour, ou dès que trois
  impressions plus récentes sont finies : l'impression reste « Terminée », comptée « Sans réponse » et non réussie. Vous pouvez répondre plus tard dans l'historique. **Corriger**, ou l'historique plus tard, change la bobine ou les grammes, ou annule le retrait.
- **Quand il y a un doute** (poids inconnu, place sans bobine notée, bobine changée pendant l'impression, fin non vue…), rien n'est
  retiré : l'accueil le dit, explique pourquoi et vous demande : corrigez, puis **Retirer**, ou **Ne rien retirer**.
- Pour que l'application demande toujours, choisissez **Me demander avant de retirer** dans **Paramètres > Suivi des impressions**.
- S'il fallait plus de grammes que le restant noté, la bobine passe à 0 g et reste « À vérifier » : dites si elle est finie, ou
  notez ce qu'il en reste.
- **Messages** : au choix, un message quand une bobine ne suffira pas, ou aussi à la fin de l'impression.
- Une impression arrêtée est estimée selon son avancement (« Environ 12 g ») : corrigez les grammes si besoin. Elle compte toujours comme ratée.
- Quand un AMS passe tout seul à une deuxième bobine identique, tout est compté sur la première : changez la bobine ou
  les grammes de l'impression.
- Imprimante sans AMS qui ne dit pas quelle bobine sert (plusieurs bobines posées dessus) : choisissez-la à la fin.
- Le module doit tourner pendant l'impression. Sans suivi, tout le reste marche normalement.

**La page Impressions** garde l'historique, le filament utilisé et son coût par mois. **Corriger les grammes** ajuste
le stock, et **Annuler le retrait** remet les grammes sur les bobines, même si elles ont servi depuis. Un restant que vous avez noté
depuis ne bouge pas ; une bobine sortie du stock ne change plus. Les boutons **Période** (jour, semaine depuis
lundi, mois ou année en cours), **Matière**, **Couleur**, **Filament** et **Résultat** filtrent l'historique : touchez-en un pour
voir ses choix, et sa croix pour l'enlever. **Effacer les filtres** les enlève tous, comme sur Bobines et
Filaments ; ce bouton apparaît dès qu'un filtre est choisi. Dans un cadre, au-dessus des **Impressions faites** : le nombre d'impressions, les grammes, la part et le prix de chaque résultat, pour ce qui est
filtré. Avec un seul résultat choisi, sa part reste celle de toutes les impressions des autres filtres.

**Notes.** Le bouton **Notes** d'une impression, à la fin, dans l'historique ou sur la fiche de la bobine, garde un texte et une
évaluation de 1 à 10, tous deux facultatifs. Une icône montre qu'un texte est écrit, une étoile porte l'évaluation. L'avis sur un
filament (« Mon avis ») est à part.

**Une autre bobine a servi que celle notée ?** Ouvrez l'impression dans l'historique, puis **Changer la bobine** : les grammes
reviennent sur l'ancienne et sont retirés de la nouvelle, même si elles ont servi depuis. La fenêtre montre les deux restants
avant de valider. Un restant noté à la main depuis ne bouge pas, sauf si vous cochez **Corriger aussi le restant noté
depuis** : utile après un poids estimé, ou un « −50 g » d'avant la 0.7.12, pas après une pesée. Tous les grammes vont à la nouvelle bobine, sans partage.

**Résultat d'une impression.** Une impression arrêtée est toujours ratée. Pour une impression terminée, choisissez
**Réussie**, **Avec défauts** (mal imprimée, mais utilisable), **Ratée** (à jeter) ou **Test** (essai, calibrage) en
validant ou en notant ses grammes, ou changez-le plus tard dans la page Impressions ou sur la fiche de la bobine : le
stock ne bouge pas. La **Comptabilité** montre pour la période choisie le nombre, les grammes, la part et le coût de
chaque résultat, avec le détail par bobine, et le graphique montre les réussies et les ratées mois par mois ; la fiche
d'une bobine montre les mêmes chiffres pour elle seule. Les pièces avec défauts, les tests et les impressions sans réponse
ont leur propre ligne : ils ne comptent ni comme réussis, ni comme ratés. Les retraits rapides (−50 g…) comptent
comme des impressions réussies : juste après, la fiche de la bobine permet de changer leur résultat ou de les annuler.
Corriger le restant et ignorer une impression ne comptent pas. Si votre imprimante ne dit ni « terminée » ni son avancement, l'application note ses impressions « Arrêtée », donc
ratées : notez-les plutôt à la main.

**Quand vous commandez.** Créez la **commande** (frais de port, douane, taxes, suivi des colis), puis ajoutez-y ses
bobines. Elles restent « Commandée », hors du stock, jusqu'à leur arrivée : **Tout recevoir**, ou **Reçue → ranger…**
sur une seule. Les frais sont répartis sur les bobines selon leur prix : c'est leur **coût réel**.

**Quand une bobine part.** Sur sa fiche, **Vendre, donner ou jeter** : vendue (avec un client si vous voulez), donnée ou
jetée. Le **bénéfice** est le prix de vente moins le coût réel du filament restant ; il reste vide (—) si la bobine n'a
pas de prix d'achat.

**Ne plus tomber à court.** **Paramètres > Alertes de stock** (ou « Créer une alerte » sur un filament) : l'accueil
affiche « À racheter » dès que le stock passe sous le seuil choisi. Pour recevoir aussi un message, choisissez votre
téléphone dans **Me prévenir par un message**, au même endroit, puis touchez **Envoyer un essai** : le téléphone est dans
la liste s'il utilise l'application Home Assistant. Vous recevez un seul message par alerte ; il en repart un si le stock
remonte puis redescend.

**Étiqueter ses bobines.** Bouton **Étiquette** sur la fiche d'une bobine (une image de 50 × 30 mm), ou **Étiquettes**
dans la page Bobines pour une planche A4 à imprimer en taille réelle et à découper. Ensuite, **Scanner** puis viser
l'étiquette ouvre la fiche de la bobine. Le code se lit avec le bouton Scanner de l'application, pas avec l'appareil photo
du téléphone.

**Réglages d'impression.** Dans **Plus** → **Réglages d'impression**, remplissez une seule fois la fiche d'un filament (marque,
modèle s'il y en a un, et matière) : toutes ses couleurs la reprennent. Une couleur peut avoir ses propres valeurs.

**Retrouver.** La recherche accepte plusieurs mots dans n'importe quel ordre, avec ou sans accents
(« foret polymaker »). Dans Bobines, elle cherche aussi la note, le fournisseur, le client et le numéro (« #12 »).

## Langue

L'application est en français et en anglais. Elle suit la langue du téléphone ou du navigateur (français si elle le demande, anglais sinon) ; pour la fixer, ouvrez **Paramètres > Apparence > Langue**. Le choix est gardé dans ce navigateur.

## Où sont les données

Toutes les données (base de données et photos des bobines) sont conservées dans le dossier de données du module, géré par Home Assistant. Elles survivent à un redémarrage, à une mise à jour et à une réinstallation du module tant que celui-ci n'est pas désinstallé.

Les sauvegardes de Home Assistant (**Paramètres > Système > Sauvegardes**) incluent les données du module. Une sauvegarde complète, ou une sauvegarde partielle où « Gestion filaments » est coché, suffit pour les retrouver.

Pendant une sauvegarde de Home Assistant, le module est arrêté brièvement puis redémarré automatiquement : la base de données est ainsi copiée dans un état cohérent. L'application est indisponible pendant ces quelques instants.

## Sauvegarde manuelle et restauration

Dans l'application, ouvrez **Paramètres**, section **Sauvegarde** :

- **Télécharger une sauvegarde** produit une archive (fichier zip) contenant les données et les photos. Conservez-la ailleurs que sur Home Assistant.
- **Restaurer une sauvegarde** remplace toutes les données actuelles par celles de l'archive choisie, après confirmation. Une copie de sécurité des données remplacées est conservée dans le dossier de données du module. Une archive invalide est refusée sans toucher aux données en place.
- **Copies de sécurité** : avant chaque restauration, et avant d'effacer d'anciennes impressions (**Historique et images**), les données sont copiées dans une archive (`avant-import-AAAAMMJJ-HHMMSS.zip`). Les 5 copies les plus récentes sont conservées, les plus anciennes sont supprimées automatiquement. Elles sont listées sous le bouton de restauration, avec leur date et leur taille, et se téléchargent ou se restaurent en un bouton.

### Passer ses données d'un module à l'autre (normal ↔ bêta)

Le module normal et la bêta ont **chacun leurs données** : rien ne passe de l'un à l'autre tout seul, ni pendant
les essais, ni quand une nouveauté de la bêta devient définitive.

**Du module normal vers la bêta**, un bouton suffit : dans la bêta, **Paramètres > Données du module normal > Copier les
données dans la bêta**. Le module normal doit être démarré ; s'il est arrêté, sa dernière sauvegarde automatique du
dossier partagé est prise, s'il y en a une. Rien n'est changé dans le module normal.

**Dans l'autre sens**, ou à la main :

1. dans le module qui a les bonnes données : **Paramètres > Sauvegarde > Télécharger une sauvegarde** ;
2. dans l'autre : **Paramètres > Sauvegarde > Restaurer une sauvegarde**, avec ce fichier.

La restauration **remplace toutes les données** du module qui la reçoit (une copie de sécurité est gardée).
Elle marche quand ce module est **à la même version ou plus récent** que celui qui a fait la sauvegarde ; une
sauvegarde d'une version plus récente est refusée, ou reprise sans ses nouveautés. En pratique : du module normal vers la
bêta, toujours ; de la bêta vers le module normal, une fois la version définitive installée.

Vous passez de la bêta au module normal ? **Arrêtez ensuite la bêta.** Vos réglages d'alertes et l'imprimante suivie sont
copiés aussi : si les deux modules tournent, chaque message arrive deux fois.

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

Les sauvegardes sont listées sous ce réglage. **Restaurer** revient à l'une d'elles, après deux confirmations ; une copie
de sécurité des données remplacées est gardée. **Télécharger** en garde un exemplaire ailleurs.

## Caméra et codes-barres

Le scan de code-barres en direct utilise la caméra du téléphone ou de l'ordinateur. Les navigateurs ne l'autorisent que sur une page en HTTPS : si votre Home Assistant est ouvert en HTTP simple (par exemple `http://adresse-locale:8123`), le scan en direct n'est pas disponible. Dans ce cas, l'application propose de prendre une photo du code-barres, ou vous pouvez utiliser une douchette USB (le code est alors saisi dans le champ de recherche).

## Heure

Les dates et heures enregistrées suivent le fuseau horaire de Home Assistant, transmis au module au démarrage. Réglez-le dans **Paramètres > Système > Général**.

## Mise à jour

1. Avant une mise à jour importante, téléchargez une sauvegarde depuis les Paramètres de l'application.
2. Dans **Paramètres > Applications > Installer une application**, menu **⋮** puis **Rechercher des mises à jour**.
3. Ouvrez « Gestion filaments (bêta) » et cliquez sur **Mettre à jour**. Les données ne sont pas touchées ; la base se met à jour toute seule au premier démarrage.

Installation locale : remplacez le dossier `addons/filament_manager_beta` par la nouvelle version, augmentez le numéro de `version` dans `config.yaml` si besoin, puis faites les étapes 2 et 3.
