// Affichage : montants en CHF, poids, dates, libellés.

const DASH = "—";

/** Centimes → « 1234.50 CHF ». */
export function chf(cents) {
  if (cents === null || cents === undefined) return DASH;
  const a = Math.abs(cents);
  const s = `${Math.floor(a / 100)}.${String(a % 100).padStart(2, "0")} CHF`;
  return cents < 0 ? `-${s}` : s;
}

/** Centimes → « 1234.50 » (pour pré-remplir un champ de saisie). */
export function amountInput(cents) {
  if (cents === null || cents === undefined) return "";
  return chf(cents).replace(" CHF", "");
}

function groupThousands(n) {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

/** Grammes → « 1 234 g ». */
export function grams(g) {
  if (g === null || g === undefined) return DASH;
  return `${g < 0 ? "-" : ""}${groupThousands(Math.abs(Math.round(g)))} g`;
}

/** Grammes → « 1.23 kg ». */
export function kg(g) {
  if (g === null || g === undefined) return DASH;
  return `${(g / 1000).toFixed(2)} kg`;
}

/** « 2026-03-05 » ou « 2026-03-05T14:30:00 » → « 05.03.2026 ». */
export function dateFr(s) {
  if (!s) return DASH;
  const [y, m, d] = s.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

/** « 2026-03-05T14:30:00 » → « 05.03.2026 14:30 ». */
export function dateTimeFr(s) {
  if (!s) return DASH;
  const time = s.length >= 16 ? ` ${s.slice(11, 16)}` : "";
  return dateFr(s) + time;
}

/** Valeur d'un champ datetime-local (« AAAA-MM-JJTHH:MM ») pour maintenant, heure locale. */
export function nowLocalInput() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** Date du jour « AAAA-MM-JJ », heure locale. */
export function todayInput() {
  return nowLocalInput().slice(0, 10);
}

export const STATUS_LABELS = { neuve: "Neuve", entamee: "Entamée", terminee: "Terminée", sortie: "Sortie du stock" };
/** Conditionnement (champ « support » en base). */
export const SUPPORT_LABELS = { marque: "Livrée avec sa bobine", personnel: "Recharge" };
export const EXIT_LABELS = { vendue: "Vendue", donnee: "Donnée", jetee: "Jetée" };
export const LOCATIONS = ["AMS1-1", "AMS1-2", "AMS1-3", "AMS1-4", "AMS2-1", "AMS2-2", "AMS2-3", "AMS2-4", "EXT", "STOCK"];

/** « AMS1-2 » → « AMS 1 · 2 », « EXT » → « Externe », « STOCK » → « Stock ». */
export function locationLabel(loc) {
  if (loc === "EXT") return "Externe";
  if (loc === "STOCK") return "Stock";
  const m = /^AMS(\d)-(\d)$/.exec(loc || "");
  return m ? `AMS ${m[1]} · ${m[2]}` : loc || DASH;
}

/** Réglages d'impression → « Buse 215 °C · Plateau 60 °C · 250 mm/s · K 0.025 ». */
export function settingsText(s) {
  if (!s) return "";
  const parts = [];
  if (s.nozzle_temp_c !== null && s.nozzle_temp_c !== undefined) parts.push(`Buse ${s.nozzle_temp_c} °C`);
  if (s.bed_temp_c !== null && s.bed_temp_c !== undefined) parts.push(`Plateau ${s.bed_temp_c} °C`);
  if (s.chamber_temp_c !== null && s.chamber_temp_c !== undefined) parts.push(`Caisson ${s.chamber_temp_c} °C`);
  if (s.speed_mm_s !== null && s.speed_mm_s !== undefined) parts.push(`${s.speed_mm_s} mm/s`);
  if (s.k_factor !== null && s.k_factor !== undefined) parts.push(`K ${s.k_factor}`);
  return parts.join(" · ");
}
