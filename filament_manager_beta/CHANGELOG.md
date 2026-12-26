# Journal des modifications

## 0.8.5-beta.1

- Plein écran : touchez l'image du modèle, la photo de fin ou une photo de bobine pour la voir sur tout l'écran. La caméra a son bouton
  dans le coin, et le direct continue sans se reconnecter.
- Sur un téléphone tenu droit, la caméra et les photos en largeur sont tournées pour remplir l'écran.
- Historique : une ligne dépliée montre aussi l'image du modèle en plus grand.

## 0.8.4-beta.1

- « Mettre une bobine » : nouveau filtre tout en haut, « Toutes », « Entamées » ou « Neuves ».
- Marque choisie : ses modèles apparaissent juste en dessous, à filtrer aussi.
- Les filtres se réduisent entre eux : ce que vous n'avez pas disparaît. Avec PETG choisi, le noir n'est plus proposé si vous n'avez pas
  de PETG noir, et inversement.

## 0.8.3-beta.1

- Accueil : quand l'imprimante voit vide une place où une bobine est notée, « Ranger la bobine » la range tout de suite, à côté de
  « C'est normal ». L'application demande où, et la place se libère.

## 0.8.2-beta.1

- Comptabilité, « Détail par bobine » : deux colonnes, « Réussi » et « Raté », avec les grammes et leur part. Un tiret veut dire qu'il n'y
  a rien. Avant, le chiffre seul à droite était celui des ratées, sans que ce soit clair.
- Les grammes sans réponse, avec défauts ou de test sont écrits sous le nom de la bobine : ils ne sont ni réussis, ni ratés.

## 0.8.1-beta.1

- Caméra en direct : la vidéo pouvait tourner une seconde puis se figer, alors que « En direct » restait affiché. Elle passe maintenant
  par le même chemin que dans Home Assistant (WebRTC), presque sans retard. Si ce chemin n'est pas possible, par exemple de loin,
  l'ancien est utilisé, corrigé, avec de six à vingt secondes de retard.
- « En direct » porte un compteur : tant qu'il avance, l'image est vraiment en direct. Si elle se fige, « Image arrêtée » s'affiche et
  la connexion reprend toute seule.

## 0.7.34-beta.1

- Nouveau bouton « Notes » sur chaque impression : un texte et une évaluation de 1 à 10, facultatifs. Dans l'historique, une icône
  montre qu'un texte est écrit, et une étoile porte le chiffre.
- Accueil : « Comment est la pièce ? » ne reste ouvert que pour les 3 dernières impressions, les plus anciennes se ferment. Une
  impression dont les grammes ne sont pas encore retirés reste toujours visible.
- Une impression sans réponse reste « Terminée » : elle n'est plus comptée réussie, mais « Sans réponse ». Les résultats déjà
  comptés ne changent pas.

## 0.7.33-beta.1

- Photo de la pièce à la fin de l'impression, prise par la caméra de l'imprimante, aussi si l'impression s'arrête. Elle s'affiche quand
  on vous demande comment est la pièce, et reste dans l'historique ; touchez-la pour l'agrandir. Elle est gardée aussi longtemps que
  l'image du modèle (Paramètres > Historique et images). Si la lumière est éteinte ou la caméra coupée, il n'y a pas de photo.
- Valeur K que l'imprimante ne donne pas (X2D, X1, H2, P2S) : « Noter la valeur K », pendant l'impression ou dans l'historique. Elle
  est gardée avec l'impression et pour le filament.

## 0.7.32-beta.1

- Fin d'une impression suivie : les grammes sont retirés tout seuls, qu'elle soit réussie, ratée ou arrêtée. Le message le dit
  clairement (« 4 g déjà retirés de… ») et demande seulement comment est la pièce. Répondre ne retire rien de plus.
- Une impression arrêtée retire ce qui a été imprimé, estimé selon l'avancement. En cas de doute sur la bobine ou le poids,
  l'accueil demande comme avant, et précise que rien n'est encore retiré.
- Nouveau : « Corriger les grammes ». « Annuler le retrait » marche aussi quand la bobine a servi depuis.
- Les impressions déjà en attente ne changent pas. Si vous aviez choisi « Me proposer les grammes », ce choix est gardé : pour
  changer, Paramètres > Suivi des impressions.

## 0.7.31-beta.1

Contrôle de toute l'application avec l'œil d'un débutant. Vos données ne changent pas.

- **« Références » s'appelle maintenant « Filaments »**, et le mot « gamme » disparaît : les réglages communs sont ceux de « toutes les
  couleurs ».
- **Bobines et Filaments : les filtres sont les mêmes petits boutons que dans l'historique des impressions.**
- Fiche d'une bobine : « Corriger le restant » est replié, les lignes vides ne sont plus affichées, « Modifier » est à côté des
  informations. « Terminer » devient « Bobine finie », « Sortir du stock » devient « Vendre, donner ou jeter ».
- Impressions : « Ignorer » devient « Ne rien retirer ».
- Couleur différente dans l'imprimante : le message montre les deux couleurs et propose « Corriger la couleur », « C'est une autre
  bobine » ou « C'est normal ». Corriger montre d'abord les deux couleurs avec leurs codes et ne change que la couleur de ce
  filament. Sans puce Bambu Lab, deux bleus proches ne sont plus signalés, sauf si une autre de vos bobines y ressemble plus.
- Nouvelle commande : l'essentiel d'abord ; colis, douane, lien et note sont repliés. Les frais à zéro ne sont plus affichés.
- Comptabilité : les longues explications sont repliées sous « D'où viennent ces chiffres ? ».
- Pages encore vides : une phrase dit quoi faire, sans recherche ni filtres inutiles.
- Accueil : le raccourci « Impression » a de nouveau le même aspect que les autres. « Pas de réglage pour la buse montée » n'est plus
  répété sur chaque place : la fiche du filament le dit.

## 0.7.30-beta.1

- Page Impressions : touchez l'image de la caméra pour la voir en direct, avec quelques secondes de retard. Le direct s'arrête quand vous
  la touchez de nouveau ou quittez la page. Une caméra sans direct (A1, P1) donne à la place environ une image par seconde.

## 0.7.29-beta.1

- Bobines Bambu Lab à puce : la fiche montre aussi le reste estimé par l'AMS, sous le restant de l'application. « Corriger » le
  reprend, par exemple pour une bobine déjà entamée jamais notée. Sans rien toucher, rien ne change.

## 0.7.28-beta.1

- « Effacer les filtres » n'apparaît de nouveau que si un filtre est choisi, à la même place qu'avant la 0.7.26.

## 0.7.27-beta.1

- « En ce moment » : l'heure de fin, le temps restant et la couche s'affichent aussi quand Home Assistant ne donne pas l'icône de ces
  capteurs (cas d'une X2D). Si l'heure de fin manque ou est fausse, elle est calculée d'après le capteur « Temps restant ».
- Le nombre de couches est donc aussi gardé avec les prochaines impressions de ces imprimantes.

## 0.7.26-beta.1

- « Effacer les filtres » est maintenant toujours visible sur Bobines, Références et dans l'historique des impressions. Il est grisé
  quand il n'y a rien à effacer. Sur Bobines, « Étiquettes » est maintenant à côté du nombre de bobines.

## 0.7.25-beta.1

- Page Impressions : les filtres de l'historique tiennent en petits boutons. Touchez-en un pour voir ses choix juste en dessous, avec
  des ronds pour les couleurs. Un filtre choisi se colore, et sa croix l'enlève.

## 0.7.24-beta.1

- Page Impressions : dans l'historique, les totaux (réussies, ratées…) sont dans leur propre cadre, bien séparés de la liste, qui a
  maintenant son titre « Impressions faites ».

## 0.7.23-beta.1

- Historique des impressions : « Reprendre ces réglages » remplit les réglages du filament avec ceux d'une ancienne impression (températures,
  valeur K, débit). Vous les vérifiez avant d'enregistrer. Avec plusieurs bobines, le bouton n'apparaît pas.

## 0.7.22-beta.1

- Chaque impression garde ses réglages : températures de buse, de plateau et de caisson, diamètre de buse, vitesse la plus élevée,
  couches, durée, valeur K et débit. À voir dans l'historique des impressions, et en une ligne sur la fiche de la bobine, pour
  comparer vos essais. Ils ne changent plus quand vous modifiez les réglages du filament.
- Sans imprimante suivie, ce sont les réglages notés dans l'application pour ce filament. Les impressions déjà faites n'en ont pas.
- Heure de début et durée dans l'historique, aussi pour les impressions déjà suivies avant.
- « En ce moment » montre l'heure de début, le temps restant et les grammes déjà imprimés (« ≈ 35 / 90 g »), estimés d'après
  l'avancement. La page Impressions ajoute le temps d'impression.

## 0.7.21-beta.1

- Paramètres : nouvelle partie « Impressions », avec « Historique et images ». Elle montre combien d'impressions sont gardées et la
  place que prennent les images.
- Images : choisissez quand les effacer (dès que la bobine est finie, après plusieurs bobines finies, après une période, ou quand elles
  prennent trop de place), ou videz-les avec un bouton. Vos bobines et vos impressions restent.
- Historique et statistiques : tout est gardé, sauf si vous choisissez une durée. Les bobines, leur restant et les dépenses ne
  changent jamais. Avant d'effacer, l'application dit combien d'impressions partent et fait une copie de sécurité.

## 0.7.19-beta.1

- Page Impressions : l'historique montre les réussies et les ratées, avec leur nombre, leurs grammes, leur part et leur prix,
  pour ce qui est filtré, ou pour tout sans filtre. « Avec défauts » et « Tests » ont leur ligne s'il y en a.
- Choix de la période : aujourd'hui, semaine, mois ou année en cours.
- « Effacer les filtres » remet tous les choix à zéro : Impressions, Bobines et Références. Le bouton n'apparaît que si un
  filtre ou une recherche est actif.

## 0.7.17-beta.1

- Fiche de la bobine : une courbe du consommé, en grammes et en %, en haut de « Historique du restant ». Un point par relevé noté, à sa
  date et à son heure ; touchez-en un pour lire ses chiffres. Sans relevé, il n'y a pas de courbe.
- Un restant corrigé à la hausse fait redescendre la courbe : ce n'est pas une consommation.

## 0.7.16-beta.1

- Nouvelle bobine : un seul formulaire, même pour un filament que vous n'avez jamais eu. Choisissez « Nouveau filament », sa marque,
  sa matière et sa couleur ; la référence est créée avec la bobine, ou reprise si elle existe déjà.
- Commande, date, poids et note sont rangés sous « Plus de détails ».
- Accueil plus court : une impression où tout est sûr se valide sur une ligne, « Modifier » permet de la corriger d'abord. « À
  racheter » passe sous vos bobines en place.
- Sur téléphone, « Impressions » est dans la barre du bas.
- Mots plus simples : « Grammes » et « Balance » pour noter un restant, « Filament au départ », « Part des frais » ; « Gammes » s'appelle
  « Réglages d'impression ».
- Comptabilité plus courte : résumé, impressions et graphique d'abord ; le reste s'ouvre en touchant son titre, comme le choix des dates
  et les filtres du graphique. Rien n'a été retiré.

## 0.7.15-beta.1

- « En ce moment » montre l'heure de fin prévue, les températures de la buse, du plateau et du caisson, et la valeur K de chaque
  filament. La page Impressions ajoute les températures réglées, chaque buse, la couche et la vitesse.
- Pour Bambu Lab, avec Home Assistant. Il ne donne la valeur K que pour les A1, A2 et P1 : pour les autres, dont la X2D, c'est celle
  notée dans les réglages du filament (« K noté »).

## 0.7.14-beta.1

- Résultat d'une impression : en plus de « Réussie » et « Ratée », choisissez « Avec défauts » (mal imprimée, mais utilisable)
  ou « Test » (essai, calibrage), en notant ses grammes ou plus tard. Une impression arrêtée reste toujours ratée. L'historique
  se filtre aussi par ces résultats.
- Comptabilité et fiche de la bobine : les pièces avec défauts et les tests ont leur propre ligne, quand il y en a. Ils ne
  comptent ni comme réussis, ni comme ratés.
- Graphique de la Comptabilité : les réussies sont montrées à côté des ratées, mois par mois.

## 0.7.13-beta.1

- Page Impressions : l'historique se filtre par matière, couleur, référence, et réussies ou ratées.
- « Changer la bobine » sur une impression de l'historique, si une autre avait servi que celle notée : les grammes reviennent sur
  l'ancienne et sont retirés de la nouvelle, même si elles ont servi depuis. Les deux restants s'affichent avant de valider.
- Un restant noté à la main depuis l'impression ne bouge pas, sauf si vous le demandez.

## 0.7.12-beta.1

- « −50 g », « −100 g », « −250 g » et le poids exact comptent maintenant comme une impression : elle apparaît dans la page
  Impressions et dans les réussies et ratées de la Comptabilité. Sur la fiche de la bobine, marquez-la ratée ou annulez-la aussitôt.
- Corriger le restant (en %, en grammes ou sur la balance) n'est toujours pas une impression. Vos anciens retraits ne changent pas.

## 0.7.11-beta.1

- Image de la pièce aussi dans l'historique de la page Impressions et sur la fiche de la bobine.
- Les images sont gardées jusqu'à ce que la bobine soit finie, et toujours pour les 30 dernières impressions ; 300 au plus.
  Une impression faite avant la 0.7.6, notée à la main, ou dont l'image a déjà été supprimée, n'en a pas.

## 0.7.10-beta.1

- Comptabilité : le graphique montre aussi les impressions ratées, mois par mois, en argent ou en kg. Elles suivent les
  filtres Matière et Marque ; touchez « Ratées » pour les cacher.
- Sur téléphone, « Voir les chiffres » ne fait plus déborder la page : le tableau défile seul.

## 0.7.9-beta.1

- Impressions réussies et ratées : la Comptabilité montre leur nombre, leurs grammes, leur part et leur coût pour la période
  choisie, avec le détail par bobine. La fiche de chaque bobine montre les siennes.
- Marquez une impression « Réussie » ou « Ratée » en validant ou en notant ses grammes, ou plus tard dans la page Impressions
  ou sur la fiche de la bobine. Le stock ne bouge pas.
- Une impression arrêtée est toujours comptée ratée, y compris celles déjà dans l'historique.

## 0.7.8-beta.1

- Accueil : touchez la carte « En ce moment » pour ouvrir la page Impressions. Toucher un filament ouvre toujours sa fiche.

## 0.7.7-beta.1

- Une bobine qui arrive à 0 g selon le calcul n'est plus « Terminée » d'office : le poids noté à la main n'est pas toujours
  juste. Elle garde sa place et affiche « À vérifier ». Répondez « Elle est finie », ou notez ce qu'il en reste environ.
- Suivi des impressions : si l'AMS a vu la bobine se vider pendant l'impression et que le calcul arrive aussi à 0 g, elle
  passe à « Terminée » quand les grammes sont validés. Une place vide ne suffit pas : vous l'avez peut-être retirée.
- « Changer de bobine » et « Ranger » : « Elle est finie » est aussi proposé pour une bobine à 0 g.
- Les bobines déjà terminées ne changent pas.

## 0.7.6-beta.1

- Accueil : l'image du modèle à côté de l'impression en cours, et l'humidité à côté du titre de chaque AMS.
- Impressions à valider : chacune montre l'image de sa pièce, même si une autre impression a commencé depuis.
- Page Impressions : la caméra de l'imprimante pendant l'impression, une image toutes les dix secondes.
- Les images qui ne servent plus sont supprimées toutes seules : restent celles à valider et celles des 10 dernières impressions.
- Pour les imprimantes Bambu Lab suivies avec ha-bambulab. Ce que Home Assistant n'a pas n'est pas affiché.

## 0.7.5-beta.1

- Bobines Bambu Lab reconnues par leur puce : mettez-en une dans l'AMS, elle est notée toute seule à la bonne place. Celle qui y
  était notée repasse en « Stock ». La première fois, notez-la vous-même ; l'application retient sa puce.
- Si l'AMS reconnaît une autre bobine que celle notée, l'accueil le signale ; « C'est bien elle » corrige.
- Les bobines sans puce Bambu Lab ne changent pas : vous les choisissez comme avant.

## 0.7.4-beta.1

- Accueil : chaque place montre ce que l'imprimante y voit (matière, couleur, et le reste quand l'AMS le connaît).
- Place vide dans l'application, occupée dans l'imprimante : « Choisir la bobine » propose d'abord celles de votre stock qui
  correspondent, matière et couleur. Pareil avec « Changer de bobine ». Rien ne change sans votre choix.
- Impression en cours : les bobines utilisées et les grammes prévus sont affichés.
- Pendant une impression suivie, le bouton « Impression » montre celle en cours au lieu d'une fenêtre vide. Pas besoin de
  la noter : elle y apparaît à la fin.
- Un AMS que l'imprimante a et que vous n'avez pas déclaré est signalé ; « C'est normal » le fait taire.

## 0.7.3-beta.1

- Poids exact : à côté de −50, −100 et −250 g, un champ pour taper les grammes donnés par votre logiciel d'impression.
- Mes imprimantes : déclarez les vôtres, de n'importe quelle marque, avec ou sans AMS (Paramètres > Mon installation).
  Vos AMS et vos supports externes sont repris tels quels dans « Mon imprimante », à renommer.
- Nouvelle page Impressions : notez une impression à la main ou avec le fichier de votre logiciel d'impression, retrouvez
  l'historique, le filament utilisé et son coût par mois. Une impression retirée du stock peut être annulée.
- Suivi des impressions (facultatif, coupé au départ) : si votre imprimante est dans Home Assistant, choisissez-la dans
  Paramètres > Suivi des impressions. L'accueil montre l'impression en cours, prévient si une bobine ne suffira pas, puis
  propose les grammes à retirer de chaque bobine. Au choix, il les retire tout seul quand tout est sûr.
- Bambu Lab, Klipper, Creality, Elegoo, Prusa et OctoPrint sont reconnues ; les autres se règlent capteur par capteur. Ce
  que chaque marque donne est expliqué dans la documentation. Aucune intégration n'est obligatoire.

## 0.7.2-beta.1

- Code-barres inconnu : « Associer à une référence existante » ouvre de nouveau la liste des références (le bouton ne faisait
  plus rien), et la référence choisie garde tout le reste, « translucide » compris.
- Copier les données du module normal dans la bêta : les alertes sur le téléphone, l'endroit des sauvegardes et la vue des
  références restent ceux de la bêta, même jamais réglés. Avant, chaque alerte pouvait arriver deux fois.
- Restaurer une ancienne sauvegarde : les bobines terminées ne bloquent plus une place d'AMS.
- Couleurs : « Noir » et « noir » ne font plus qu'une dans les menus et dans « Mettre une bobine », et le lien d'une
  alerte montre toutes les bobines concernées.
- Anglais : « Bloquée », « Plus livrable » et « Pas compatible » sont traduits partout.

## 0.7.0-beta.8

- Accueil : le raccourci « Nouvelle bobine » est retiré. Pour ajouter une bobine, passez par la page Bobines.

## 0.7.0-beta.7

- Accueil : le bouton ⇄ d'une place (AMS ou support externe) a deux raccourcis de plus, « Réglages d'impression » pour la
  buse montée et « Fiche fabricant », à lire sans quitter l'accueil.

## 0.7.0-beta.6

- Paramètres : sous chaque titre, une phrase dit à quoi sert l'onglet, sans avoir à l'ouvrir.

## 0.7.0-beta.5

- Références : les bobines commandées ont leur pastille, « 2 en commande », sous celle du stock.

## 0.7.0-beta.4

- Références : cochez « Regrouper par marque » pour une liste plus légère, en cascade : marque, matière, modèle s'il y en a
  un, puis couleur. Tout est ouvert de base et chaque niveau se replie d'un toucher. Sans la case, la liste ne change pas.

## 0.7.0-beta.3

- Couleurs : « translucide » n'est plus écrit deux fois quand le nom de la couleur le dit déjà
  (« PolyLite PC Translucide »), ni ajouté à « Transparent ».
- Références : après « Enregistrer », la fiche remonte en haut pour montrer le nom à jour.

## 0.7.0-beta.2

- Références : le modèle est facultatif. Pour un filament qui n'en a pas, comme l'ASA de Bambu Lab, laissez le champ vide :
  la référence s'appelle alors « Bambu Lab ASA Noir », et sa gamme « Bambu Lab ASA ».

## 0.7.0-beta.1

- Étiquettes : chaque bobine a la sienne, avec un code QR à coller dessus. « Scanner » ouvre alors directement sa fiche.
  Une étiquette seule (image, bouton « Étiquette » de la fiche) ou une planche A4 à découper (PDF, bouton « Étiquettes »
  de la page Bobines).
- Alertes « À racheter » : l'application peut aussi vous envoyer un message par Home Assistant, sur votre téléphone par
  exemple. À activer dans Paramètres > Alertes de stock, avec un bouton d'essai.
- Sauvegardes : un bouton « Restaurer » sur chaque sauvegarde automatique et chaque copie de sécurité, sans passer par
  un fichier.
- Bêta seulement : « Copier les données dans la bêta » (Paramètres > Données du module normal) reprend vos vraies bobines
  en un bouton, sans rien changer dans le module normal.
- Comptabilité : les ventes mois par mois (nombre, montant, bénéfice). Ventes, dons et pertes ne sont plus affichés deux
  fois.
- Bobines : chaque ligne ne répète plus la marque, la matière et la couleur, déjà écrites juste au-dessus.
- Commandes : une simple liste jusqu'à dix commandes ; les niveaux à déplier ne reviennent qu'au-delà.
- Paramètres : trois groupes, Affichage, Mes listes et Sauvegardes.
- Accueil : « Pas de neuve en réserve » n'est plus en rouge ; le rouge est réservé à « À racheter ».
- Mots plus clairs : « Type de bobine » (au lieu de « Conditionnement », aussi dans l'export CSV des bobines), « Poids de la
  bobine vide » (« Support vide »), « Mes bobines » (« Cumul », qui ne montre plus les zéros), « Gammes » (« Réglages
  filament »), « Vendues, données ou jetées » (« Sorties (les 3) »).
- Anglais : le détail du graphique et les alertes sont traduits en entier.
- Une sauvegarde refusée ne fait plus disparaître une ancienne copie de sécurité, et deux restaurations lancées en même
  temps passent l'une après l'autre.
- Entretien : système de base plus récent (Debian 13).

## 0.6.0-beta.1

- Recherche : plusieurs mots dans n'importe quel ordre, avec ou sans accents (« foret polymaker » trouve « Polymaker …
  Vert forêt »). Dans Bobines, elle cherche aussi le fournisseur, le client et le numéro (« #12 »),
  et signale les bobines terminées ou sorties trouvées.
- Comptabilité : une bobine vendue sans prix d'achat ne compte plus comme du bénéfice ; le nombre de ventes laissées de
  côté est indiqué. Le prix moyen au kg ne compte plus les frais des bobines sans prix.
- Bobine vendue : le bénéfice est aussi sur sa fiche. À la vente, l'application prévient s'il est inconnu.
- Nouvelle référence, nouvelle commande : un bouton « + » ajoute la marque, la matière ou le fournisseur manquant sans
  quitter le formulaire.
- Un lien en haut de chaque fiche (bobine, référence, commande, client) ramène à sa liste.
- Application vide : l'accueil propose les trois premières étapes.
- Boutons « −50 g » : un double toucher par erreur n'est envoyé qu'une fois.
- Restauration d'une sauvegarde : la devise affichée est aussitôt celle de la sauvegarde.
- Mots unifiés : « Accueil » (au lieu de « Tableau de bord »), « Bénéfice » (au lieu de « Résultat », aussi dans l'export
  CSV des sorties) ; dans Bobines, le menu État affiche « Actives » (commandées, neuves et entamées), qui n'est plus coupé.
- Présentation : nombres et ponctuation ne se coupent plus en fin de ligne, milliers séparés dans les montants, cases à la
  couleur de l'application, points du menu « Plus » plus visibles, liens de contact plus faciles à toucher, pluriels exacts.
- Documentation : un guide « Au quotidien ». Traitement des photos mis à jour (Pillow 13).

## 0.5.9-beta.1

- Clients : le bénéfice total de chaque client est indiqué dans la liste des clients et en haut de sa fiche, sous le
  nombre de bobines achetées. Les bobines sans prix d'achat ne sont pas comptées ; leur nombre est précisé.

## 0.5.8-beta.1

- Fiche d'un client : chaque bobine vendue indique son prix d'achat et le bénéfice, en plus du prix de vente (en
  rouge si la vente est à perte). Le bénéfice est le même que le « Résultat » de la Compta : pour une bobine entamée
  ou avec des frais de commande, le coût réel du restant est aussi indiqué. Sans prix d'achat, le bénéfice reste vide (—).

## 0.5.7-beta.1

- Liste des bobines : la bulle d'une bobine vendue est plus petite. Elle indique « Vendue », la date dessous, puis
  le prénom et le nom du client, sans « Vendue le » ni « Client : ».

## 0.5.6-beta.1

- Bobine vendue : le client est indiqué en haut de sa fiche (« Client : Jean Dupont », le nom ouvre la fiche
  du client) et sous « Vendue le … » dans la liste des bobines.
- Liste des bobines : l'étiquette d'une bobine sortie passe à la ligne au lieu de couper le nom de la bobine.

## 0.5.5-beta.1

- Clients : nouvelle page « Clients » (menu Plus) avec recherche (nom, e-mail, téléphone, adresse). Fiche client :
  prénom, nom, adresse, e-mail, téléphone, note ; tout est facultatif sauf un nom ou un prénom.
- Sortir du stock → Vendue : champ « Client (facultatif) » avec recherche. Si le client n'existe pas, « Ajouter
  « … » comme nouveau client » ouvre sa fiche pré-remplie. Sans client, la vente est notée « client inconnu ».
- La fiche d'un client montre ses achats (bobine, date, prix) et leur total ; la bobine vendue indique son client.
- Compta : colonne « Client » dans le détail des sorties et dans l'export CSV.
- Supprimer un client garde ses ventes (sans client). Les clients sont compris dans la sauvegarde.

## 0.5.4-beta.1

- Commande pas encore livrée : chaque bobine « Commandée » a son bouton « Reçue → ranger… » pour la recevoir
  seule, en choisissant où la ranger (Stock ou un emplacement de stock).
- « Tout recevoir (N bobines) » en deux étapes : où ranger, puis un récapitulatif à confirmer (« Les 3 bobines
  encore en commande passent de « Commandé » à « Cave » »). Annuler au récapitulatif ne change rien.
- L'encadré indique combien de bobines sont reçues (« 9 sur 11 reçues · 2 en commande »).

## 0.5.3-beta.1

- Restauration : une sauvegarde faite avec une version 0.4.x est de nouveau acceptée (refusée depuis la 0.5.0 :
  « Archive non reconnue », sans toucher aux données). Une sauvegarde d'une version plus récente reste refusée.
- Documentation : comment passer ses données entre le module normal et la bêta (sauvegarde puis restauration).

## 0.5.2-beta.1

- Paramètres : chaque section est repliable (on ne voit que les titres ; un toucher l'ouvre). Les pastilles du
  haut ouvrent la section choisie ; les sections ouvertes sont retenues pendant la visite ; les liens « ajoutez-en
  dans les Paramètres » ouvrent directement la bonne section.
- Accueil, « En commande » : numéro de la commande sous le fournisseur (toucher la ligne ouvre la commande) et
  un bouton « Suivre » par colis qui a un lien de suivi.

## 0.5.1-beta.1

- Paramètres > Devise : CHF (par défaut), euro, dollar américain, livre sterling, dollar canadien ou dollar
  australien. Tous les montants, les libellés (« Prix d'achat (€) ») et les en-têtes des exports CSV suivent.
  Les montants déjà saisis ne sont pas convertis : seul le symbole change. Enregistré dans le module, donc le
  même sur tous vos appareils.
- Paramètres > Devise et heure : le fuseau horaire utilisé (celui de Home Assistant) est affiché, avec où le
  changer.
- Application en français et en anglais (English) : automatiquement selon la langue du téléphone ou du
  navigateur, ou au choix dans Paramètres > Apparence (Automatique, Français, English ; gardé dans ce
  navigateur). Toute l'interface, les messages d'erreur, les exports CSV et la palette de couleurs. Vos
  données (noms, notes, couleurs, avertissements) restent comme vous les avez écrites.
- Fournisseurs (Paramètres) : site internet, téléphone et e-mail, affichés en liens à toucher (ouvrir le site,
  appeler, écrire).
- Commandes : lien de la commande chez le fournisseur, et suivi d'un ou plusieurs colis (transporteur, numéro
  de suivi, lien de suivi). Sur la fiche, une carte « Livraison et contact » avec « Ouvrir la commande », les
  coordonnées du fournisseur et un bouton « Suivre » par colis.
- Base de données version 10 (contacts, lien et colis ajoutés ; migration automatique, rien de modifié).

## 0.4.4-beta.22

- Accueil, « Valeur du stock » : plus de dégradé violet-rose-orange ; carte comme les autres, montant et cases
  Neuves / Entamées dans la couleur d'accent (Paramètres > Apparence), en clair comme en sombre. Raccourci
  « Nouvelle bobine » dans la même couleur.

## 0.4.4-beta.21

Mon avis sur chaque référence
- Page d'une référence, carte « Mon avis » : statut (OK, ⊘ Plus livrable, ⛔ Bloquée, ⚠ Pas compatible), note
  de 1 à 10 (toucher la même note l'efface) et commentaire ou recommandation.
- Pastilles « ★ 8 » et statut visibles dans Références, dans Bobines (à côté du modèle), dans « Mettre une
  bobine » et sous le menu « Référence » d'une nouvelle bobine (avec le commentaire). Références bloquées ou
  pas compatibles barrées dans la liste, en fin de liste au moment de choisir une bobine, et confirmation
  demandée avant de les mettre dans l'AMS.

Avertissements
- Paramètres > Avertissements : votre liste (« Appliquer de la colle », « Pièce à faible adhérence », « Se coince
  dans l'AMS »…), à agrandir comme les marques et les matières.
- À cocher sur la page d'une gamme (repris par toutes ses couleurs) ou d'une référence précise.
- Rappel « À savoir avant d'imprimer » chaque fois qu'une de ces bobines est mise dans une place d'AMS ou un
  support externe (accueil ou fiche bobine).
- Triangle ⚠ à toucher pour revoir les avertissements, seulement quand il y en a : dans chaque place d'AMS ou
  support externe de l'accueil, dans Bobines (à côté du modèle) et dans Références (à droite de la ligne).

- Base de données version 9 (avis et avertissements : trois champs et trois tables ajoutés, migration
  automatique, rien de modifié).

## 0.4.4-beta.20

- « Mettre une bobine » / « Changer de bobine » : pastilles Marque, Matière et Couleur pour réduire la liste
  (plusieurs choix possibles dans chaque rangée) ; liste en deux parties, « Entamées » d'abord puis « Neuves ».
- « Terminée » depuis une place d'AMS : confirmation claire (bobine, numéro, place libérée), mise en garde
  en rouge s'il reste du filament selon l'appli, bouton « Ranger plutôt », et où la retrouver en cas d'erreur.
  Fiche bobine : la confirmation de « Terminer » dit aussi ce qu'il reste.

## 0.4.4-beta.19

Accueil : changer de bobine sans quitter la page
- Place d'AMS ou support externe vide : un toucher ouvre « Mettre une bobine » (recherche ; bobines rangées
  d'abord, entamées avant neuves) ; un toucher sur une bobine la place.
- Place occupée : la carte ouvre toujours la fiche ; le bouton ⇄ ouvre une fenêtre rapide — imprimé −50 /
  −100 / −250 g, « Changer de bobine », « Ranger », « Terminée », « Voir la fiche ».
- « Ranger » et « Changer de bobine » demandent où ranger la bobine qui sort quand il en reste et qu'il y a
  d'autres emplacements que Stock (Paramètres > Mon installation) ; une bobine vide va au Stock sans question.
- Fenêtres : nommées par leur titre (lecteurs d'écran).

## 0.4.4-beta.18

- Référence, code couleur : fini le grand sélecteur du système. Aperçu, code (#D32F2F) modifiable à la main
  et rangée de 5 nuances (plus foncé ↔ plus clair) de la couleur choisie ; le grand sélecteur reste derrière
  « Autre… ».
- Accueil : « Aucune buse montée » n'est plus répété dans chaque place d'AMS (il reste en haut) ; la barre
  de restant laisse la place à l'anneau seul.
- Nouvelle bobine : recherche au-dessus du menu « Référence » (résultats en pastilles à toucher) et couleur
  de la référence choisie à côté du menu.
- Fiche bobine : boutons « −50 g », « −100 g », « −250 g » pour retirer ce qui vient d'être imprimé ;
  Dupliquer et Supprimer à part, plus discrets.
- Bobines : un niveau de moins (marque > couleur > référence), la matière en étiquette sur chaque couleur.
- Paramètres : Modifier, Supprimer et Retirer en icônes sur chaque ligne.
- Paramètres > Accueil : choisir ce que les places d'AMS affichent des réglages d'impression — « Tout »
  (températures buse, plateau, caisson, puis facteur K, débit, débit max, vitesse), « Températures » ou
  « Rien ». Enregistré dans le module, donc le même sur tous vos appareils.

## 0.4.4-beta.17

Filothèque, suite du nouveau look
- Accueil : salutation selon l'heure et raccourcis (Nouvelle bobine, Scanner, Commande, Dépenses).
- Fiche bobine : en-tête teinté de la couleur de la bobine, grand anneau avec le pourcentage restant.
- Commutateurs (%, g net, poids brut ; CHF / kg…) en style segmenté ; périodes de la comptabilité en pastilles.
- Fenêtres : feuille qui monte du bas sur téléphone, fond flouté.
- Pages vides illustrées (commandes, buses, réglages) ; petite animation au changement de page et au chargement.
- Informations de la fiche en lignes séparées, valeurs alignées à droite.
- Paramètres : nouvelle carte « Apparence » (5 couleurs d'accent ; mode automatique, clair ou sombre, gardés
  dans le navigateur) et sommaire en pastilles collé en haut pour aller directement à une section.
- Références : nombre de bobines en stock (neuves et entamées) à droite de chaque référence.
- Bobines : petit anneau du restant autour de la couleur de chaque bobine.
- Accueil : bande des couleurs en stock sous chaque matière.
- Ajout à l'écran d'accueil du téléphone : nom et icône Filothèque.

## 0.4.4-beta.16

Nouveau look « Filothèque »
- Nom, logo (bobine en dégradé) et icône de l'onglet du navigateur ; icône du module dans Home Assistant.
- Navigation avec icônes : barre flottante translucide sur téléphone, barre latérale claire sur PC.
- Cartes aux coins arrondis avec ombres douces, accent violet, mode sombre revu.
- Accueil : anneau du restant autour de la couleur de chaque bobine de l'AMS ; un AMS vide tient sur une
  ligne ; carte « Valeur du stock » en dégradé.
- Bobines : les pastilles des couleurs de chaque marque se voient même quand elle est repliée.
- Noms des références : la matière n'est plus répétée quand le modèle la contient (« Bambu Lab PLA Basic
  Noir » au lieu de « Bambu Lab PLA Basic PLA Noir »).

## 0.4.4-beta.15

- Changer la marque, la matière ou le modèle d'une référence : sa fiche fabricant et ses réglages par
  buse la suivent. Si d'autres couleurs restent dans l'ancienne gamme, elles gardent leurs valeurs ; si
  la nouvelle gamme existe déjà, la référence prend les valeurs de celle-ci.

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
