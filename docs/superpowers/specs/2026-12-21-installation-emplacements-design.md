# Mon installation : AMS et emplacements de stock configurables — conception

## Intention

L'application doit convenir à n'importe quel utilisateur de l'add-on, pas seulement à l'installation actuelle de
l'auteur (2 AMS 2 Pro + 1 support externe + un « Stock »). Certains n'ont aucun AMS ; d'autres rangent leurs bobines
à plusieurs endroits (bureau, cave, un autre pays). L'auteur prévoit lui-même d'avoir des bobines à la cave et au
bureau.

## Objectifs

- Déclarer ses AMS (0 à 4 unités à 4 places, 0 à 4 unités à 1 place type AMS HT), chacune avec un nom.
- Déclarer 0, 1 ou 2 supports externes.
- Créer, renommer, supprimer des emplacements de stock (noms libres), chacun pouvant contenir un nombre illimité de
  bobines, en plus de « Stock » qui existe toujours.
- Tableau de bord, formulaires de bobine, changement d'emplacement, filtre « Emplacement » de la liste, export CSV :
  ne proposent que ce qui est déclaré.

## Non-objectifs

- Pas de hiérarchie (meuble > étagère > bac) : un nom libre suffit (« Cave — boîte sèche »).
- Pas de plusieurs imprimantes.
- Pas de déplacement en masse de bobines d'un emplacement à un autre (hors de ce chantier).

## Anti-objectifs

- Aucune bobine ne doit « disparaître » ni changer d'emplacement sans action de l'utilisateur.
- L'installation actuelle de l'auteur ne doit pas changer à la mise à jour.
- Une sauvegarde faite avant la mise à jour doit toujours se restaurer.

## Règles

1. **Valeurs par défaut** (nouvelle installation et mise à jour) : AMS « AMS 1 » et « AMS 2 », 4 places chacun ;
   1 support externe ; aucun emplacement de stock en plus de « Stock ». C'est exactement la configuration actuelle.
2. **« Stock »** : toujours présent, ne peut pas être supprimé, peut être renommé (ex. « Atelier »).
   *(Choix de l'assistant, après relecture.)* Une bobine **sortie du stock** (vendue, donnée, jetée) va toujours dans
   « Stock », comme aujourd'hui : elle n'est plus physiquement chez l'utilisateur, son emplacement n'a plus de sens, et
   elle ne peut pas être déplacée ensuite (inchangé). Une bobine **délogée** d'une place d'AMS par une autre, ou qui
   arrive à 0 g **dans une place d'AMS ou un support externe**, va dans « Stock » (inchangé). Une bobine qui arrive à
   0 g **dans un emplacement de stock** y reste : elle n'occupe pas de place d'imprimante et rien ne bouge sans
   l'utilisateur.
3. **Places d'AMS et supports externes** : une bobine au plus par place (inchangé). Une bobine terminée ne peut pas y
   aller (inchangé).
4. **Emplacements de stock** : nombre illimité de bobines ; une bobine terminée (0 g) peut y être ou y être déplacée ;
   une bobine sortie du stock, jamais (règle 2).
   Nom obligatoire, unique sans tenir compte de la casse (comme les marques), « Stock » compris.
5. **Retirer** un AMS, réduire le nombre de supports externes, ou supprimer un emplacement de stock : refusé si une
   bobine s'y trouve (les bobines sorties du stock sont toujours dans « Stock », elles ne bloquent donc jamais), avec le message « Impossible : N bobine(s) dans … » et les numéros des bobines (au plus 10
   affichés, puis « … »).
6. **Renommer** un AMS ou un emplacement de stock : toutes ses bobines suivent (aucune donnée de bobine ne change).
7. **Ordre d'affichage** : AMS à 4 places (dans l'ordre de création), AMS à 1 place, supports externes, « Stock »,
   puis emplacements de stock par nom.
8. **Liste des bobines** : le badge d'emplacement affiche le nom (« AMS 1 · 2 », « Cave »). Le filtre
   « Emplacement » propose aussi, *(choix de l'assistant)* : « Sur l'imprimante » (toutes les places d'AMS, AMS HT
   compris, et les supports externes) et « Tout le stock » (« Stock » + emplacements de stock). Ces deux valeurs se
   combinent avec les autres filtres (statut, matière…) comme un emplacement ordinaire.
9. **Lot de plusieurs bobines** *(choix de l'assistant, après relecture)* : peut être créé directement dans « Stock »
   ou dans n'importe quel emplacement de stock ; refusé seulement pour une place d'AMS ou un support externe
   (« Plusieurs bobines : choisissez Stock ou un emplacement de stock »). Le formulaire montre alors la liste des
   emplacements de stock au lieu de masquer le champ.

## Approches envisagées

1. *Retenue* — **codes d'emplacement stables + tables de configuration.** `spools.location` reste un texte.
   Les codes existants ne changent pas (`AMS1-1`…`AMS2-4`, `EXT`, `STOCK`) ; nouveaux codes : `AMS<n>-<k>` pour
   toute unité (n = numéro d'unité, k = place, k = 1 seul pour une unité à 1 place), `EXT2`, `STO-<id>` pour un
   emplacement de stock. Le nom affiché vit dans les tables ; renommer ne touche pas aux bobines.
   Pas de réécriture des bobines à la migration, et une sauvegarde ancienne contient des codes encore valides.
2. Table unique `locations` avec clé numérique et `spools.location_id` — plus « propre », mais il faut réécrire
   toutes les bobines à la migration et convertir chaque ancienne sauvegarde à l'import.
3. Garder les codes figés et seulement masquer les AMS non déclarés — ne permet pas les emplacements de stock.

## Décisions de construction (prises par l'assistant, l'utilisateur ayant parlé du résultat)

- **Schéma (migration `user_version` 2 → 3, ajout seulement)** :
  - `ams_units(id INTEGER PRIMARY KEY, number INTEGER UNIQUE NOT NULL, name TEXT NOT NULL, slots INTEGER NOT NULL
    CHECK (slots IN (1,4)))` — `number` donne le code `AMS<number>-k` ; un numéro libéré peut être réutilisé.
  - `storage_locations(id INTEGER PRIMARY KEY, name TEXT NOT NULL)` — code `STO-<id>`.
  - Réglages : clés `external_slots` (« 0 », « 1 », « 2 », défaut « 1 ») et `stock_name` (défaut « Stock »).
  - Migration : création des tables, insertion de AMS 1 et AMS 2 (4 places), réglages par défaut.
  - L'index unique `spools_one_per_location` devient `WHERE location <> 'STOCK' AND location NOT LIKE 'STO-%'`.
- **Règles de placement** : partout où le code compare aujourd'hui à `"STOCK"`, la question devient « place
  d'imprimante (AMS ou externe) » ou « emplacement de stock (« Stock » ou `STO-*`) » ; une fonction
  `location_kind(code)` côté serveur fournit cette distinction. Filtre de liste : valeurs spéciales `@printer` et
  `@stock` en plus des codes.
- **Validation d'un emplacement** côté serveur : le code doit appartenir à la configuration courante, sinon
  « Emplacement inconnu ». Les numéros d'unité ne sont jamais déduits du texte saisi par l'utilisateur.
- **API** :
  - `GET /api/locations` → liste ordonnée (règle 7) de `{code, label, kind: "ams"|"external"|"stock"|"storage",
    unit_name?, occupied_by?}` ; c'est la seule source des emplacements pour l'interface.
  - `GET|POST|PUT|DELETE /api/ams-units` (`{name, slots}`), `GET|POST|PUT|DELETE /api/storage-locations`
    (`{name}`), `external_slots` et `stock_name` dans `GET|PUT /api/settings`.
- **Sauvegarde** : l'export inclut les nouvelles tables (automatique). Import d'une archive sans `ams_units` /
  `storage_locations` (ancienne version) : les tables manquantes reçoivent les valeurs par défaut de la règle 1, et
  les réglages manquants aussi. Une archive dont une bobine est à un emplacement absent de sa propre configuration
  est refusée (« Archive non reconnue »), comme les autres incohérences.
- **Interface** : nouvelle carte « Mon installation » dans Paramètres (AMS : liste avec nom, type « 4 places » /
  « 1 place (AMS HT) », Ajouter / Renommer / Retirer ; supports externes 0/1/2 ; nom de « Stock » ; emplacements de
  stock : Ajouter / Renommer / Supprimer). Toutes les listes d'emplacement de l'interface viennent de
  `GET /api/locations`. Tableau de bord : une section par unité d'AMS déclarée et une pour les supports externes ;
  rien si aucun.

## Laissé au constructeur

Présentation exacte de la carte « Mon installation », messages de confirmation, styles.
