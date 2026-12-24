CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE materials (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE nozzle_types (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE brands (
  id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, default_tare_g INTEGER NULL);
CREATE TABLE suppliers (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);

CREATE TABLE nozzles (
  id INTEGER PRIMARY KEY,
  brand TEXT NOT NULL,
  type_id INTEGER NOT NULL REFERENCES nozzle_types(id),
  diameter_mm REAL NOT NULL,
  mounted INTEGER NOT NULL DEFAULT 0,
  note TEXT);

CREATE TABLE filaments (
  id INTEGER PRIMARY KEY,
  brand_id INTEGER NOT NULL REFERENCES brands(id),
  model TEXT NOT NULL,
  material_id INTEGER NOT NULL REFERENCES materials(id),
  color_name TEXT NOT NULL,
  color_hex TEXT NOT NULL DEFAULT '#888888',
  translucent INTEGER NOT NULL DEFAULT 0 CHECK (translucent IN (0,1)),
  diameter_mm REAL NOT NULL DEFAULT 1.75,
  nominal_net_g INTEGER NOT NULL DEFAULT 1000,
  note TEXT);

CREATE TABLE barcodes (
  code TEXT PRIMARY KEY,
  filament_id INTEGER NOT NULL REFERENCES filaments(id) ON DELETE CASCADE);

CREATE TABLE print_settings (
  filament_id INTEGER NOT NULL REFERENCES filaments(id) ON DELETE CASCADE,
  nozzle_id INTEGER NOT NULL REFERENCES nozzles(id) ON DELETE CASCADE,
  nozzle_temp_c INTEGER NULL,
  bed_temp_c INTEGER NULL,
  chamber_temp_c INTEGER NULL,
  speed_mm_s INTEGER NULL,
  k_factor REAL NULL,
  note TEXT,
  PRIMARY KEY (filament_id, nozzle_id));

CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  supplier_id INTEGER NULL REFERENCES suppliers(id),
  order_date TEXT NOT NULL,
  order_number TEXT,
  shipping_cents INTEGER NOT NULL DEFAULT 0,
  customs_cents INTEGER NOT NULL DEFAULT 0,
  taxes_cents INTEGER NOT NULL DEFAULT 0,
  other_cents INTEGER NOT NULL DEFAULT 0,
  note TEXT);

CREATE TABLE spools (
  id INTEGER PRIMARY KEY,
  filament_id INTEGER NOT NULL REFERENCES filaments(id),
  order_id INTEGER NULL REFERENCES orders(id) ON DELETE SET NULL,
  purchase_date TEXT NOT NULL,
  price_cents INTEGER NULL,
  initial_net_g INTEGER NOT NULL,
  support TEXT NULL CHECK (support IN ('marque','personnel')),
  tare_g INTEGER NULL,
  location TEXT NOT NULL DEFAULT 'STOCK',
  note TEXT,
  created_at TEXT NOT NULL,
  exit_type TEXT NULL CHECK (exit_type IN ('vendue','donnee','jetee')),
  exit_at TEXT NULL,
  sale_price_cents INTEGER NULL);
-- une bobine au plus par place d'AMS ou support externe ; « Stock » et emplacements de stock (STO-<id>) : illimité
CREATE UNIQUE INDEX spools_one_per_location ON spools(location)
  WHERE location <> 'STOCK' AND location NOT LIKE 'STO-%';

CREATE TABLE remaining_events (
  id INTEGER PRIMARY KEY,
  spool_id INTEGER NOT NULL REFERENCES spools(id) ON DELETE CASCADE,
  at TEXT NOT NULL,
  remaining_g INTEGER NOT NULL);

CREATE TABLE photos (
  id INTEGER PRIMARY KEY,
  spool_id INTEGER NOT NULL REFERENCES spools(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  created_at TEXT NOT NULL);

INSERT INTO settings(key, value) VALUES ('low_threshold_g', '100'), ('group_by_color', '1');
INSERT INTO materials(name) VALUES ('PLA'),('PETG'),('ABS'),('ASA'),('TPU'),('PA'),('PC'),('PVA'),('HIPS'),('Autre');
INSERT INTO nozzle_types(name) VALUES ('Laiton'),('Acier trempé'),('Haut débit');

-- Mon installation (version 3)
CREATE TABLE ams_units (
  id INTEGER PRIMARY KEY,
  number INTEGER UNIQUE NOT NULL CHECK (number >= 1),
  name TEXT NOT NULL,
  slots INTEGER NOT NULL CHECK (slots IN (1, 4)));
CREATE TABLE storage_locations (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
INSERT INTO ams_units(number, name, slots) VALUES (1, 'AMS 1', 4), (2, 'AMS 2', 4);
INSERT INTO settings(key, value) VALUES ('external_slots', '1'), ('stock_name', 'Stock');

-- Alertes de stock (version 4)
-- « À racheter » : une matière (toutes marques) ou une référence ; seuil en grammes (restant des bobines
-- neuves et entamées) ou en bobines neuves ; déclenchée quand la valeur actuelle est inférieure au seuil.
CREATE TABLE stock_alerts (
  id INTEGER PRIMARY KEY,
  material_id INTEGER NULL REFERENCES materials(id) ON DELETE CASCADE,
  filament_id INTEGER NULL REFERENCES filaments(id) ON DELETE CASCADE,
  unit TEXT NOT NULL CHECK (unit IN ('g','neuves')),
  threshold INTEGER NOT NULL CHECK (threshold >= 1),
  CHECK ((material_id IS NULL) <> (filament_id IS NULL))
);
CREATE UNIQUE INDEX stock_alerts_one_per_material ON stock_alerts(material_id) WHERE material_id IS NOT NULL;
CREATE UNIQUE INDEX stock_alerts_one_per_filament ON stock_alerts(filament_id) WHERE filament_id IS NOT NULL;

-- Alertes de stock par couleur (version 5)
-- Une alerte de matière peut viser une couleur (toutes marques, sans tenir compte des majuscules) ;
-- sans couleur, toute la matière. Une alerte par (matière, couleur).
ALTER TABLE stock_alerts ADD COLUMN color_name TEXT NULL CHECK (color_name IS NULL OR material_id IS NOT NULL);
DROP INDEX stock_alerts_one_per_material;
CREATE UNIQUE INDEX stock_alerts_one_per_material_color
  ON stock_alerts(material_id, lower(IFNULL(color_name, ''))) WHERE material_id IS NOT NULL;

-- Emplacement Commandé (version 6)
-- Bobines commandées, pas encore arrivées (code COMMANDE) : sans limite, comme « Stock ».
DROP INDEX spools_one_per_location;
CREATE UNIQUE INDEX spools_one_per_location ON spools(location)
  WHERE location <> 'STOCK' AND location NOT LIKE 'STO-%' AND location <> 'COMMANDE';

-- Index (version 7)
-- Rapidité avec beaucoup de bobines : relevés d'une bobine (dans l'ordre), photos d'une bobine, bobines d'une commande.
CREATE INDEX remaining_events_by_spool ON remaining_events(spool_id, at, id);
CREATE INDEX photos_by_spool ON photos(spool_id);
CREATE INDEX spools_by_order ON spools(order_id);
-- Bobines terminées (dernier relevé à 0 g) : plus rangées nulle part, elles repassent en STOCK et libèrent
-- leur étagère ou leur place.
UPDATE spools SET location = 'STOCK' WHERE location <> 'STOCK' AND (
  SELECT e.remaining_g FROM remaining_events e WHERE e.spool_id = spools.id ORDER BY e.at DESC, e.id DESC LIMIT 1) = 0;

-- Réglages par gamme (version 8)
-- Gamme = marque + modèle + matière (modèle sans majuscules ni espaces de bord). Fiche du fabricant et
-- réglages par buse, saisis pour la gamme et repris par chaque couleur, sauf ses propres valeurs
-- (NULL = valeur de la gamme).
CREATE TABLE line_specs (
  brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
  material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
  model TEXT NOT NULL COLLATE NOCASE,
  nozzle_min_c INTEGER NULL, nozzle_max_c INTEGER NULL,
  bed_min_c INTEGER NULL, bed_max_c INTEGER NULL,
  chamber_min_c INTEGER NULL, chamber_max_c INTEGER NULL,
  speed_max_mm_s INTEGER NULL, fan_min_pct INTEGER NULL, fan_max_pct INTEGER NULL,
  dry_temp_c INTEGER NULL, dry_hours REAL NULL, softening_c INTEGER NULL, density_g_cm3 REAL NULL,
  plate TEXT NULL, datasheet_url TEXT NULL, note TEXT NULL,
  PRIMARY KEY (brand_id, material_id, model));
CREATE TABLE filament_specs (
  filament_id INTEGER PRIMARY KEY REFERENCES filaments(id) ON DELETE CASCADE,
  nozzle_min_c INTEGER NULL, nozzle_max_c INTEGER NULL,
  bed_min_c INTEGER NULL, bed_max_c INTEGER NULL,
  chamber_min_c INTEGER NULL, chamber_max_c INTEGER NULL,
  speed_max_mm_s INTEGER NULL, fan_min_pct INTEGER NULL, fan_max_pct INTEGER NULL,
  dry_temp_c INTEGER NULL, dry_hours REAL NULL, softening_c INTEGER NULL, density_g_cm3 REAL NULL,
  plate TEXT NULL, datasheet_url TEXT NULL, note TEXT NULL);
CREATE TABLE line_print_settings (
  brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
  material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
  model TEXT NOT NULL COLLATE NOCASE,
  nozzle_id INTEGER NOT NULL REFERENCES nozzles(id) ON DELETE CASCADE,
  nozzle_temp_c INTEGER NULL, bed_temp_c INTEGER NULL, chamber_temp_c INTEGER NULL, speed_mm_s INTEGER NULL,
  k_factor REAL NULL, flow_ratio REAL NULL, max_volumetric_mm3_s REAL NULL, note TEXT NULL,
  PRIMARY KEY (brand_id, material_id, model, nozzle_id));
ALTER TABLE print_settings ADD COLUMN flow_ratio REAL NULL;
ALTER TABLE print_settings ADD COLUMN max_volumetric_mm3_s REAL NULL;

-- Avis sur les références (version 9)
-- Avis personnel sur une référence : note de 1 à 10 (facultative), commentaire ou recommandation, et statut
-- d'usage : ok, plus livrable (on ne la trouve plus), bloquée (on n'en veut plus), pas compatible.
ALTER TABLE filaments ADD COLUMN rating INTEGER NULL CHECK (rating IS NULL OR rating BETWEEN 1 AND 10);
ALTER TABLE filaments ADD COLUMN review TEXT NULL;
ALTER TABLE filaments ADD COLUMN usage_status TEXT NOT NULL DEFAULT 'ok'
  CHECK (usage_status IN ('ok', 'plus_livrable', 'bloquee', 'incompatible'));
-- Avertissements : liste gérée dans Paramètres (« Appliquer de la colle », « Se coince dans l'AMS »…), cochés
-- pour une gamme (marque + modèle + matière, repris par chaque couleur) ou pour une référence précise ;
-- rappelés chaque fois qu'une de ses bobines est mise sur l'imprimante.
CREATE TABLE warnings (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE);
CREATE TABLE line_warnings (
  brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
  material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
  model TEXT NOT NULL COLLATE NOCASE,
  warning_id INTEGER NOT NULL REFERENCES warnings(id) ON DELETE CASCADE,
  PRIMARY KEY (brand_id, material_id, model, warning_id));
CREATE TABLE filament_warnings (
  filament_id INTEGER NOT NULL REFERENCES filaments(id) ON DELETE CASCADE,
  warning_id INTEGER NOT NULL REFERENCES warnings(id) ON DELETE CASCADE,
  PRIMARY KEY (filament_id, warning_id));

-- Contacts et suivi (version 10)
-- Fournisseur : site internet, téléphone, e-mail. Commande : lien de la commande chez le fournisseur, et ses
-- colis (un ou plusieurs) : transporteur, numéro de suivi, lien de suivi.
ALTER TABLE suppliers ADD COLUMN website TEXT NULL;
ALTER TABLE suppliers ADD COLUMN phone TEXT NULL;
ALTER TABLE suppliers ADD COLUMN email TEXT NULL;
ALTER TABLE orders ADD COLUMN order_url TEXT NULL;
CREATE TABLE order_parcels (
  id INTEGER PRIMARY KEY,
  order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  carrier TEXT NULL,
  tracking_number TEXT NULL,
  tracking_url TEXT NULL);
CREATE INDEX order_parcels_order ON order_parcels(order_id);

-- Clients (version 11)
-- Clients à qui l'on vend des bobines (sortie du stock « vendue ») : nom ou prénom au moins, le reste facultatif.
CREATE TABLE customers (
  id INTEGER PRIMARY KEY,
  first_name TEXT NULL,
  last_name TEXT NULL,
  address TEXT NULL,
  email TEXT NULL,
  phone TEXT NULL,
  note TEXT NULL,
  CHECK (COALESCE(TRIM(first_name), '') <> '' OR COALESCE(TRIM(last_name), '') <> ''));
ALTER TABLE spools ADD COLUMN sale_customer_id INTEGER NULL REFERENCES customers(id) ON DELETE SET NULL;
CREATE INDEX spools_sale_customer ON spools(sale_customer_id);

-- Suivi des impressions (version 12)
-- Imprimantes déclarées, avec ou sans AMS. printer_places : à qui est chaque place d'imprimante, « AMS<numéro> » (l'unité
-- entière) ou « EXT », « EXT2 »… (bobine posée directement sur l'imprimante). ha : appareil Home Assistant suivi et ses
-- capteurs (JSON) ; vide : imprimante non suivie.
CREATE TABLE printers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  ha TEXT NULL);
CREATE TABLE printer_places (
  code TEXT PRIMARY KEY,
  printer_id INTEGER NOT NULL REFERENCES printers(id) ON DELETE CASCADE);
-- Impressions : à valider (attente), retirées du stock, ou ignorées. Numéros jamais réutilisés (AUTOINCREMENT) : une page
-- restée ouverte ne valide pas une autre impression. reason : pourquoi le retrait automatique a préféré demander.
-- grams : poids proposé, vide s'il est à taper ; removed_g : poids retiré, par le relevé event_id.
-- left_g : restant attendu avant ce retrait ; s'il a changé (bobine pesée entre-temps), l'accueil le signale.
-- label, color_hex : la bobine telle qu'elle était, si elle est supprimée ensuite.
CREATE TABLE prints (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NULL,
  printer_id INTEGER NULL REFERENCES printers(id) ON DELETE SET NULL,
  printer TEXT NULL,
  started_at TEXT NULL,
  ended_at TEXT NOT NULL,
  completed INTEGER NOT NULL CHECK (completed IN (0,1)),
  total_g INTEGER NULL,
  status TEXT NOT NULL DEFAULT 'attente' CHECK (status IN ('attente','retiree','ignoree')),
  manual INTEGER NOT NULL DEFAULT 0 CHECK (manual IN (0,1)),
  auto INTEGER NOT NULL DEFAULT 0 CHECK (auto IN (0,1)),
  reason TEXT NULL);
CREATE TABLE print_lines (
  id INTEGER PRIMARY KEY,
  print_id INTEGER NOT NULL REFERENCES prints(id) ON DELETE CASCADE,
  place TEXT NULL,
  spool_id INTEGER NULL REFERENCES spools(id) ON DELETE SET NULL,
  grams INTEGER NULL,
  left_g INTEGER NULL,
  removed_g INTEGER NULL,
  event_id INTEGER NULL REFERENCES remaining_events(id) ON DELETE SET NULL,
  after_g INTEGER NULL,
  added INTEGER NOT NULL DEFAULT 0 CHECK (added IN (0,1)),
  label TEXT NULL,
  color_hex TEXT NULL);
CREATE INDEX prints_status ON prints(status);
CREATE INDEX print_lines_print ON print_lines(print_id);
CREATE INDEX print_lines_spool ON print_lines(spool_id);
CREATE INDEX print_lines_event ON print_lines(event_id);
-- Imprimante de départ : reçoit toutes les places déjà déclarées
INSERT INTO printers(name) VALUES ('Mon imprimante');
INSERT INTO printer_places(code, printer_id) SELECT 'AMS' || number, (SELECT MIN(id) FROM printers) FROM ams_units;
INSERT INTO printer_places(code, printer_id) SELECT codes.code, (SELECT MIN(id) FROM printers)
  FROM (SELECT 'EXT' AS code, 1 AS n UNION SELECT 'EXT2', 2) AS codes
  WHERE codes.n <= COALESCE((SELECT CAST(value AS INTEGER) FROM settings WHERE key = 'external_slots'), 1);

-- Puces des bobines Bambu Lab (version 13)
-- Puce lue par l'AMS (tray_uuid) et sa bobine, retenue à la première utilisation. Table à part : le module normal, qui ne la
-- connaît pas, ouvre quand même une sauvegarde de la bêta.
CREATE TABLE spool_chips (
  chip TEXT PRIMARY KEY,
  spool_id INTEGER NOT NULL REFERENCES spools(id) ON DELETE CASCADE);
CREATE INDEX spool_chips_spool ON spool_chips(spool_id);

-- Bobines à 0 g à confirmer (version 14)
-- unsure_empty : relevés à 0 g calculés ou tapés, que personne n'a confirmés ; un relevé à 0 g qui n'y est pas = bobine
-- terminée. ran_out_lines : lignes d'impression et leur bobine que l'AMS a vue se vider. Tables à part : voir version 13.
CREATE TABLE unsure_empty (event_id INTEGER PRIMARY KEY REFERENCES remaining_events(id) ON DELETE CASCADE);
CREATE TABLE ran_out_lines (
  line_id INTEGER PRIMARY KEY REFERENCES print_lines(id) ON DELETE CASCADE,
  spool_id INTEGER NOT NULL REFERENCES spools(id) ON DELETE CASCADE);
CREATE INDEX ran_out_lines_spool ON ran_out_lines(spool_id);

-- Impressions ratées (version 15)
-- Impressions terminées que la personne a marquées ratées ; une impression arrêtée l'est toujours, sans y être (voir
-- services/print_results). Table à part : voir version 13.
CREATE TABLE failed_prints (print_id INTEGER PRIMARY KEY REFERENCES prints(id) ON DELETE CASCADE);

-- Résultat des impressions (version 16)
-- Impressions terminées dont le résultat n'est pas « réussie » : remplace failed_prints, dont les lignes sont reprises.
CREATE TABLE print_results (
  print_id INTEGER PRIMARY KEY REFERENCES prints(id) ON DELETE CASCADE,
  result TEXT NOT NULL CHECK (result IN ('defauts', 'ratee', 'test')));
INSERT INTO print_results SELECT print_id, 'ratee' FROM failed_prints;
DROP TABLE failed_prints;

-- Réglages de chaque impression (version 17)
-- Ce que l'imprimante a utilisé, et par bobine les réglages notés à ce moment-là ; data : JSON, voir services/print_trace.
-- Tables à part : voir version 13.
CREATE TABLE print_conditions (
  print_id INTEGER PRIMARY KEY REFERENCES prints(id) ON DELETE CASCADE,
  data TEXT NOT NULL);
CREATE TABLE print_line_settings (
  line_id INTEGER PRIMARY KEY REFERENCES print_lines(id) ON DELETE CASCADE,
  data TEXT NOT NULL);

-- Message de fin rangé (version 18)
-- Impressions retirées toutes seules dont la personne a rangé le message de fin : l'accueil ne les montre plus.
-- Table à part : voir version 13.
CREATE TABLE seen_prints (print_id INTEGER PRIMARY KEY REFERENCES prints(id) ON DELETE CASCADE);

-- Notes sur les impressions et questions sans réponse (version 19)
-- Tables à part : voir version 13.
CREATE TABLE print_notes (
  print_id INTEGER PRIMARY KEY REFERENCES prints(id) ON DELETE CASCADE,
  note TEXT NULL,
  score INTEGER NULL CHECK (score BETWEEN 1 AND 10));
-- Impressions terminées et retirées toutes seules dont la personne n'a pas donné le résultat : ni réussies ni ratées.
CREATE TABLE unanswered_prints (print_id INTEGER PRIMARY KEY REFERENCES prints(id) ON DELETE CASCADE);
