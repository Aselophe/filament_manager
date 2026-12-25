# Journal des modifications

## 0.8.4

- « Mettre une bobine » : nouveau filtre tout en haut, « Toutes », « Entamées » ou « Neuves ».
- Marque choisie : ses modèles apparaissent juste en dessous, à filtrer aussi.
- Les filtres se réduisent entre eux : ce que vous n'avez pas disparaît. Avec PETG choisi, le noir n'est plus proposé si vous n'avez pas
  de PETG noir, et inversement.
- Accueil : quand l'imprimante voit vide une place où une bobine est notée, « Ranger la bobine » la range tout de suite, à côté de
  « C'est normal ». L'application demande où, et la place se libère.

## 0.8.2

- Comptabilité, « Détail par bobine » : deux colonnes, « Réussi » et « Raté », avec les grammes et leur part. Un tiret veut dire qu'il n'y
  a rien. Avant, le chiffre seul à droite était celui des ratées, sans que ce soit clair.
- Les grammes sans réponse, avec défauts ou de test sont écrits sous le nom de la bobine : ils ne sont ni réussis, ni ratés.

## 0.8.1

- Caméra en direct : la vidéo pouvait tourner une seconde puis se figer, alors que « En direct » restait affiché. Elle passe maintenant
  par le même chemin que dans Home Assistant (WebRTC), presque sans retard. Si ce chemin n'est pas possible, par exemple de loin,
  l'ancien est utilisé, corrigé, avec de six à vingt secondes de retard.
- « En direct » porte un compteur : tant qu'il avance, l'image est vraiment en direct. Si elle se fige, « Image arrêtée » s'affiche et
  la connexion reprend toute seule.

## 0.8.0

Toutes les nouveautés essayées dans la bêta. Vos données sont gardées telles quelles.

**À savoir si vous suivez vos impressions** : à la fin, les grammes sont maintenant retirés tout seuls, même pour une impression ratée ou
arrêtée. En cas de doute sur la bobine ou le poids, l'accueil demande d'abord. Pour être toujours consulté : Paramètres > Suivi des
impressions > « Me demander avant de retirer ». Si vous n'aviez jamais touché à ce réglage, il passe en automatique ; sinon, votre
choix est gardé. Les impressions déjà en attente ne changent pas.

Mots et écrans plus simples
- « Références » s'appelle maintenant « Filaments », et « gamme » disparaît : ce sont les réglages communs à « toutes les couleurs ».
- Nouvelle bobine : un seul formulaire, même pour un filament que vous n'avez jamais eu.
- Les filtres sont de petits boutons à toucher ; « Effacer les filtres » apparaît dès qu'il y en a un.
- Accueil, fiche d'une bobine, commande et Comptabilité plus courts : l'essentiel d'abord, le reste s'ouvre en touchant son titre.
- Sur téléphone, « Impressions » est dans la barre du bas.

Impression en cours (imprimante suivie dans Home Assistant)
- Heure de début, fin prévue, temps restant et grammes déjà imprimés, avec les températures.
- Bambu Lab, si Home Assistant les donne : image de la pièce et humidité des AMS, et dans la page Impressions, la caméra ; touchez son
  image pour la voir en direct.

Fin d'une impression
- Le message dit ce qui a été retiré et demande seulement comment est la pièce : réussie, avec défauts, ratée ou test. Seules les 3
  dernières questions restent ouvertes ; une impression sans réponse n'est comptée ni réussie, ni ratée.
- Bambu Lab : photo de la pièce prise par la caméra à la fin, à agrandir d'un toucher. Pas de photo si la lumière est éteinte.
- « Corriger les grammes », « Changer la bobine » et « Annuler le retrait », même si la bobine a servi depuis.

Impressions faites
- Historique, Comptabilité et fiche de la bobine montrent le nombre, les grammes et le coût de chaque résultat. Une impression arrêtée compte comme ratée, y compris celles déjà dans l'historique.
- Chaque nouvelle impression garde ses réglages (températures, vitesse, valeur K…). « Reprendre ces réglages » les remet dans ceux du filament.
- « −50 g », « −100 g », « −250 g » et le poids exact comptent maintenant comme une impression.
- « Notes » sur chaque impression : un texte et une évaluation de 1 à 10.
- « Noter la valeur K », quand l'imprimante ne la donne pas (X2D, X1, H2, P2S).
- Filtres par période, matière, couleur, filament et résultat.
- Paramètres > Historique et images : choisissez combien de temps garder les images et l'historique.

Bobines
- Une bobine qui arrive à 0 g selon le calcul n'est plus « Terminée » d'office : elle affiche « À vérifier » et vous répondez.
- Fiche de la bobine : une courbe du filament utilisé. Avec une puce Bambu Lab, le reste estimé par l'AMS est aussi affiché.
- Couleur différente dans l'imprimante : le message montre les deux couleurs et propose de corriger.

## 0.7.5

- Bobines Bambu Lab reconnues par leur puce : mettez-en une dans l'AMS, elle est notée toute seule à la bonne place. Celle qui y
  était notée repasse en « Stock ». La première fois, notez-la vous-même ; l'application retient sa puce.
- Si l'AMS reconnaît une autre bobine que celle notée, l'accueil le signale ; « C'est bien elle » corrige.
- Les bobines sans puce Bambu Lab ne changent pas : vous les choisissez comme avant.

## 0.7.4

Les nouveautés essayées dans la bêta : vos imprimantes et le suivi des impressions. Vos données sont gardées telles quelles.

- Mes imprimantes : déclarez les vôtres, de n'importe quelle marque, avec ou sans AMS (Paramètres > Mon installation).
  Vos AMS et vos supports externes sont repris tels quels dans « Mon imprimante », à renommer. Sans AMS, la place « Externe » porte maintenant le nom de l'imprimante.
- Poids exact : à côté de −50, −100 et −250 g, un champ pour taper les grammes donnés par votre logiciel d'impression.
- Nouvelle page Impressions : notez une impression à la main ou avec le fichier de votre logiciel d'impression, retrouvez
  l'historique, le filament utilisé et son coût par mois. Une impression retirée du stock peut être annulée.
- Suivi des impressions (facultatif, coupé au départ) : si votre imprimante est dans Home Assistant, choisissez-la dans
  Paramètres > Suivi des impressions. L'accueil montre l'impression en cours, ses bobines et les grammes prévus, prévient
  si une bobine ne suffira pas, puis propose les grammes à retirer. Au choix, il les retire tout seul quand tout est sûr.
- Bambu Lab, Klipper, Creality, Elegoo, Prusa et OctoPrint sont reconnues ; les autres se règlent capteur par capteur. Ce
  que chaque marque donne est expliqué dans la documentation. Aucune intégration n'est obligatoire.
- Bambu Lab : chaque place de l'accueil montre ce que l'imprimante y voit (matière, couleur, et le reste quand l'AMS le
  connaît), et « Choisir la bobine » propose d'abord celles de votre stock qui correspondent.

## 0.7.2

- Code-barres inconnu : « Associer à une référence existante » ouvre de nouveau la liste des références (le bouton ne faisait
  plus rien), et la référence choisie garde tout le reste, « translucide » compris.
- Restaurer une ancienne sauvegarde : les bobines terminées ne bloquent plus une place d'AMS.
- Couleurs : « Noir » et « noir » ne font plus qu'une dans les menus et dans « Mettre une bobine », et le lien d'une
  alerte montre toutes les bobines concernées.
- Anglais : « Bloquée », « Plus livrable » et « Pas compatible » sont traduits partout.

## 0.7.1

- Accueil : le bouton ⇄ d'une place (AMS ou support externe) a deux raccourcis de plus, « Réglages d'impression » pour la
  buse montée et « Fiche fabricant », à lire sans quitter l'accueil.
- Accueil : le raccourci « Nouvelle bobine » est retiré. Pour ajouter une bobine, passez par la page Bobines.
- Documentation : les menus portent leurs noms actuels dans Home Assistant (Magasin d'applications).

## 0.7.0

Toutes les nouveautés essayées dans la bêta depuis la 0.5.9. Vos données sont gardées telles quelles.

**Nouveau**

- Étiquettes : chaque bobine a la sienne, avec un code QR à coller dessus. « Scanner » ouvre alors directement sa fiche.
  Une étiquette seule (bouton « Étiquette » de la fiche) ou une planche A4 à découper (bouton « Étiquettes » de la page
  Bobines).
- Alertes « À racheter » : l'application peut aussi vous envoyer un message par Home Assistant, sur votre téléphone par
  exemple. À activer dans Paramètres > Alertes de stock. Le module demande pour cela l'accès à Home Assistant.
- Références : le modèle est facultatif, pour un filament qui n'en a pas (« Bambu Lab ASA Noir »).
- Références : cochez « Regrouper par marque » pour une liste en cascade, repliable : marque, matière, modèle, couleur.
- Références : les bobines commandées ont leur pastille, « 2 en commande », sous celle du stock.
- Recherche : plusieurs mots dans n'importe quel ordre, avec ou sans accents. Dans Bobines, elle cherche aussi le
  fournisseur, le client et le numéro (« #12 »), et signale les bobines terminées ou sorties trouvées.
- Sauvegardes : un bouton « Restaurer » sur chaque sauvegarde automatique et chaque copie de sécurité.
- Comptabilité : les ventes mois par mois (nombre, montant, bénéfice). Les ventes, dons et pertes ne sont plus
  répétés dans le résumé du haut : ils sont plus bas dans la page.
- Bobine vendue : sa fiche montre le bénéfice. À la vente, un message prévient si le prix d'achat manque.
- Nouvelle référence, nouvelle commande : un bouton « + » ajoute la marque, la matière ou le fournisseur manquant.
- Application vide : l'accueil propose les trois premières étapes.

**Plus simple**

- Paramètres : trois groupes, et sous chaque titre une phrase qui dit à quoi sert l'onglet.
- Bobines : chaque ligne ne répète plus la marque, la matière et la couleur, déjà écrites juste au-dessus.
- Commandes : une simple liste jusqu'à dix commandes ; les niveaux à déplier ne reviennent qu'au-delà.
- Un lien en haut des fiches ramène à la liste. Après « Enregistrer », une référence montre son nom à jour.
- « Pas de neuve en réserve » n'est plus écrit en rouge. Les grands montants ont un séparateur de milliers.
- Mots plus clairs : « Compta » (« Dépenses », sur l'accueil), « Accueil » (« Tableau de bord »), « Bénéfice » (« Résultat »), « Type de bobine »
  (« Conditionnement »), « Poids de la bobine vide » (« Support vide »), « Mes bobines » (« Cumul »), « Gammes »
  (« Réglages filament »), « Vendues, données ou jetées » (« Sorties (les 3) »), « Actives » dans le menu État. Les titres
  des colonnes des exports CSV suivent.

**Corrigé**

- Une bobine vendue sans prix d'achat ne compte plus comme du bénéfice. Le prix moyen au kg ne compte plus les frais des
  bobines sans prix.
- « translucide » n'est plus écrit deux fois quand le nom de la couleur le dit déjà.
- Boutons « −50 g » : un double toucher par erreur n'est envoyé qu'une fois.
- Une sauvegarde refusée ne fait plus disparaître une ancienne copie de sécurité ; la devise suit la sauvegarde restaurée.
- Anglais complété ; nombres et ponctuation ne se coupent plus en fin de ligne.
- Entretien : système de base Debian 13, traitement des photos Pillow 13.

## 0.5.9

- Fiche d'un client : chaque bobine vendue indique son prix d'achat et le bénéfice, en plus du prix de vente (en
  rouge si la vente est à perte). Le bénéfice est le même que le « Résultat » de la Compta : pour une bobine entamée
  ou avec des frais de commande, le coût réel du restant est aussi indiqué. Sans prix d'achat, le bénéfice reste vide (—).
- Clients : le bénéfice total de chaque client est indiqué dans la liste des clients et en haut de sa fiche, sous le
  nombre de bobines achetées. Les bobines sans prix d'achat ne sont pas comptées ; leur nombre est précisé.

## 0.5.7

- Liste des bobines : la bulle d'une bobine vendue est plus petite. Elle indique « Vendue », la date dessous, puis
  le prénom et le nom du client, sans « Vendue le » ni « Client : ».

## 0.5.6

- Bobine vendue : le client est indiqué en haut de sa fiche (« Client : Jean Dupont », le nom ouvre la fiche
  du client) et sous « Vendue le … » dans la liste des bobines.
- Liste des bobines : l'étiquette d'une bobine sortie passe à la ligne au lieu de couper le nom de la bobine.

## 0.5.5

- **Clients** : nouvelle page « Clients » (menu Plus) avec recherche (nom, e-mail, téléphone, adresse). Fiche :
  prénom, nom, adresse, e-mail, téléphone, note ; seul un nom ou un prénom est demandé.
- **Vente** : Sortir du stock → Vendue propose un « Client (facultatif) » avec recherche ; un client absent de
  la liste s'ajoute sur place (« Ajouter « … » comme nouveau client »). Sans client : « client inconnu ».
- La fiche d'un client montre ce qui lui a été vendu, quand et à quel prix, avec le total ; la bobine vendue
  indique son client. Compta : colonne « Client » dans le détail des sorties et l'export CSV.
- Supprimer un client garde ses ventes (sans client). Les clients sont compris dans la sauvegarde.
- **Commandes** : chaque bobine « Commandée » se reçoit seule (« Reçue → ranger… », avec le choix de
  l'emplacement) ; « Tout recevoir » en deux étapes, avec un récapitulatif à confirmer. L'encadré indique
  combien de bobines sont reçues.
- Base de données en version 11 (mise à jour automatique au démarrage).

## 0.5.3

- Restauration : une sauvegarde faite avec une version 0.4.x est de nouveau acceptée (refusée depuis la 0.5.0 :
  « Archive non reconnue », sans toucher aux données). Une sauvegarde d'une version plus récente reste refusée.
- Documentation : comment passer ses données entre le module normal et la bêta (sauvegarde puis restauration).

## 0.5.2

- **Paramètres** : sections repliables (on ne voit que les titres ; un toucher l'ouvre), pastilles du haut qui
  ouvrent la section choisie, liens directs vers la bonne section depuis les autres pages.
- **Accueil, « En commande »** : numéro de la commande (toucher la ligne ouvre la commande) et un bouton
  « Suivre » par colis qui a un lien de suivi.

## 0.5.1

- **Français et anglais** : automatiquement selon la langue du téléphone ou du navigateur, ou au choix dans
  Paramètres > Apparence (Automatique, Français, English). Interface, messages, exports CSV et palette ; vos
  données restent comme vous les avez écrites.
- **Devise au choix** (Paramètres > Devise et heure) : CHF, euro, dollar américain, livre sterling, dollar
  canadien ou australien, sans conversion des montants ; le fuseau horaire (celui de Home Assistant) y est
  affiché.
- **Fournisseurs** : site internet, téléphone et e-mail, en liens à toucher.
- **Commandes** : lien de la commande chez le fournisseur et suivi d'un ou plusieurs colis (transporteur,
  numéro et lien de suivi) ; carte « Livraison et contact » avec un bouton « Suivre » par colis.
- Base de données version 10, mise à jour automatique au premier démarrage, sans rien modifier.

## 0.5.0

Nouveau look « Filothèque »
- Nom, logo et icône (onglet du navigateur, écran d'accueil du téléphone, module dans Home Assistant).
- Navigation avec icônes : barre flottante sur téléphone, barre latérale claire sur PC ; cartes arrondies,
  ombres douces, animations discrètes, fenêtres qui montent du bas sur téléphone.
- Paramètres > Apparence : 5 couleurs d'accent et mode automatique, clair ou sombre (gardés dans le
  navigateur) ; sommaire en pastilles pour aller directement à une section ; Modifier / Supprimer en icônes.
- Noms des références sans matière répétée (« Bambu Lab PLA Basic Noir »).

Accueil
- Salutation et raccourcis (Nouvelle bobine, Scanner, Commande, Dépenses).
- Places d'AMS : anneau du restant autour de la couleur ; AMS vide sur une ligne ; « Aucune buse montée »
  dit une seule fois. Paramètres > Accueil : afficher tout (températures, K, débit…), les températures
  seulement, ou rien.
- Place vide : un toucher pour « Mettre une bobine » (pastilles Marque, Matière, Couleur à choix multiple ;
  entamées d'abord, puis neuves). Place occupée : la carte ouvre la fiche, le bouton ⇄ ouvre une fenêtre
  rapide (−50 / −100 / −250 g, Changer de bobine, Ranger, Terminée). La bobine qui sort : choix de
  l'emplacement de rangement s'il en reste. « Terminée » : confirmation claire avec ce qu'il reste.
- Valeur du stock dans la couleur d'accent ; bande des couleurs en stock sous chaque matière.

Bobines, références, fiches
- Bobines : un niveau de moins (marque > couleur > référence), matière en étiquette, pastilles des couleurs
  sur chaque marque, petit anneau du restant.
- Références : nombre de bobines en stock à droite de chaque ligne.
- Fiche bobine : en-tête à la couleur de la bobine, boutons −50 / −100 / −250 g, actions rares à part.
- Nouvelle bobine : recherche de référence, couleur de la référence choisie à côté du menu.
- Référence, code couleur : aperçu, code modifiable et 5 nuances ; le grand sélecteur derrière « Autre… ».
- Changer la marque, la matière ou le modèle d'une référence : sa fiche fabricant et ses réglages suivent.

Mon avis et avertissements
- Sur chaque référence : statut (OK, ⊘ Plus livrable, ⛔ Bloquée, ⚠ Pas compatible), note de 1 à 10,
  commentaire ; visibles dans les listes ; références bloquées ou pas compatibles barrées, en fin de liste
  et confirmées avant d'aller dans l'AMS.
- Paramètres > Avertissements (« Appliquer de la colle », « Se coince dans l'AMS »…), à cocher sur une gamme
  ou une référence ; rappelés à chaque mise sur l'imprimante ; triangle ⚠ pour les revoir (accueil, Bobines,
  Références).

Données
- Base de données version 9 (avis et avertissements), mise à jour automatique au premier démarrage, sans
  rien modifier. Après cette mise à jour, on ne peut plus revenir à une version 0.4.x du module.

## 0.4.4

Commandes et réception
- Nouvel emplacement « Commandé » : une bobine ajoutée depuis une commande y va par défaut et ne compte
  pas dans le stock tant qu'elle n'est pas arrivée.
- Fiche commande : bouton « Commande reçue » pour ranger d'un coup ses bobines (Stock ou un emplacement).
- Accueil, encadré « En commande » par commande puis par référence ; toucher une ligne ouvre la
  « Réception » (nombre arrivé et où les ranger).
- Page Commandes : carte « À recevoir » pour les commandes pas livrées ou livrées en partie, avec une
  étiquette « Pas livrée » ou « Partielle 2/5 ».

Accueil
- Bobines dans l'AMS : températures buse, plateau et caisson (réglages de la buse montée, sinon la fiche
  fabricant), facteur K, ratio de débit, débit max et vitesse, et la réserve de la même référence
  (« Réserve : 2 neuves · 1 en commande », ou « Pas de neuve en réserve » en rouge).
- Valeur du stock : nombre de bobines et poids restant sous chaque prix.
- Seuil bas retiré ; les alertes de stock (« À racheter ») restent.

Réglages filament (nouvelle page)
- Par gamme (marque + modèle + matière) : fiche fabricant (températures buse, plateau et caisson min et
  max, vitesse, ventilateur, séchage, ramollissement, densité, plateau conseillé, fiche technique, note)
  et réglages par buse (températures, vitesse, facteur K, ratio de débit, débit max).
- Toutes les couleurs de la gamme reprennent ces valeurs ; chaque valeur peut être changée pour une seule
  couleur.

Comptabilité repensée
- Un seul choix de période pour toute la page, résumé avec dépensé, coût du filament utilisé (sans les
  bobines vendues, données ou jetées) et comparaison avec la période précédente.
- Graphique Achats, Consommation, Ventes, Dons et pertes en CHF ou en kg, filtres Matière et Marque.
- Prix moyen au kg, répartition, « Les plus consommées » en graphique en fromage.
- Nouveaux exports CSV : commandes, sorties et dépenses de la période.

Bobines et sécurité
- Bobine terminée ou sortie : elle n'est plus rangée nulle part et sa date est affichée
  (« Terminée le 12.12.2026 »).
- Double confirmation pour toute suppression et pour la restauration d'une sauvegarde.
- Sauvegarde automatique : une par jour gardée un mois, puis une par mois ; dans le module, dans
  `/share/filament_manager` de Home Assistant, ou les deux (Paramètres).
- Plus rapide avec beaucoup de bobines, photos réduites avant l'envoi, messages plus clairs.

## 0.4.3

- Fiche commande : sous chaque bobine, une étiquette de couleur indique son état (Neuve, Entamée avec le
  pourcentage restant, Terminée, Vendue, Donnée, Jetée) et son emplacement (AMS, Stock, Cave…) tant qu'elle est
  chez soi ; résumé en haut (« 4 neuves · 2 entamées · 1 vendue »).

## 0.4.2

- Alertes de stock : une alerte de matière peut viser une couleur (facultatif), par exemple « PETG Noir
  (toutes marques) » ; sans couleur, toute la matière comme avant.

## 0.4.1

- Correctif : le mot « null » ne s'affiche plus en haut du tableau de bord (aucune alerte de stock déclenchée)
  ni sur la fiche d'une référence sans alerte.

## 0.4.0

- Paramètres › Mon installation : nombre d'AMS (4 places ou AMS HT à 1 place, jusqu'à 4 de chaque, ou aucun),
  supports externes (0, 1 ou 2), nom de l'emplacement par défaut (« Stock »), et emplacements de stock libres
  (bureau, cave…) sans limite de bobines. L'installation existante (2 AMS, 1 support externe) est reprise telle quelle.
- Bobines : menus Marque, Matière, Couleur (qui s'adaptent entre eux), État (dont Vendue, Donnée, Jetée et les 3
  ensemble) et Lieu (AMS entier, stock, emplacements) ; case « Tout déplier ». Une bobine sortie ou terminée affiche
  « Vendue », « Donnée », « Jetée » ou « Terminée » au lieu de son emplacement.
- Références : menus Marque, Matière, Couleur sous la recherche.
- Commandes : classées par année, fournisseur et mois (ordre réglable dans Paramètres) ; commandes entièrement
  consommées en gris, masquées ou normales (réglable) ; case « Tout déplier ».
- Alertes de stock (« À racheter ») : par matière ou par référence, en grammes ou en bobines neuves ; réglées dans
  Paramètres ou depuis la fiche d'une référence, affichées en tête du tableau de bord.
- Accueil : valeur du stock neuves / entamées, détaillée par marque › matière › couleur et par matière › couleur ;
  stock par matière cliquable, avec le nombre de bobines neuves et des pastilles de couleur cliquables.
- Comptabilité : détail des sorties de stock replié, ouvert d'un clic.
- Après une mise à jour, l'interface n'est plus bloquée sur « Chargement… » par d'anciens fichiers gardés en cache.
- La base existante est mise à jour automatiquement au démarrage, sans perte de données.

## 0.3.1

- Liste des bobines : coût réel de chaque bobine (prix + part des frais de la commande), « sans prix » si aucun prix
  n'est saisi ; sur la ligne de chaque référence, nombre de bobines affichées et total de leur coût réel.

## 0.3.0

- Comptabilité : chaque bobine est comptée à son propre prix (impressions, ventes, dons, pertes, valeur du stock).
  Auparavant, le coût était pris sur la plus ancienne bobine de la même référence. Les chiffres passés sont recalculés.
  Le paramètre « Regrouper par couleur pour le calcul des coûts » disparaît.
- Nouvelle bobine : champ « Quantité » pour créer plusieurs bobines identiques en une fois, avec le prix par bobine
  ou pour le lot (réparti à parts égales, centimes restants aux premières bobines).
- « Support » devient « Conditionnement » : « Livrée avec sa bobine » ou « Recharge » ; affiché dans la liste des
  bobines et dans l'export CSV.

## 0.2.0

- Références : case « Translucide » (pastille quadrillée, « translucide » ajouté au libellé).
- Choix de la couleur par pastilles : couleurs déjà utilisées et palette de 15 couleurs.
- Bouton « Dupliquer » sur la fiche d'une référence (reprend les réglages d'impression, pas les codes-barres).
- Liste des bobines regroupée par marque, matière et couleur, avec le cumul de chaque référence.
- Fiche référence : bloc « Cumul » (pleines, entamées, vides, vendues, données, jetées, poids restant).
- La base existante est mise à jour automatiquement au démarrage, sans perte de données.

## 0.1.0

- Première version.
