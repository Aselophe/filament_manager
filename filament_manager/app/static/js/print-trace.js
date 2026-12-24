// Réglages gardés avec une impression passée : ce que l'imprimante a utilisé, et ceux qui étaient notés pour chaque bobine.
import { dateTimeFr } from "./format.js";
import { settingsParts } from "./specs.js";

export const SPEEDS = { silent: "Silencieux", standard: "Standard", sport: "Sport", ludicrous: "Ludicrous" };

const PRINTER_GIVES = ["nozzle_temp_c", "bed_temp_c", "chamber_temp_c"];

const degrees = (t) => (t ? `${t} °C` : null);
const NOZZLES = { left: "Buse gauche", right: "Buse droite" };

/** « 2 h 05 », « 35 min ». */
export function duration(minutes) {
  const hours = Math.floor(minutes / 60), rest = minutes % 60;
  return hours ? `${hours} h ${String(rest).padStart(2, "0")}` : `${rest} min`;
}

/** Historique, impression dépliée : [[nom, valeur, précision]], sans ce qui n'est pas connu. */
export function usedItems(conditions, start = null, minutes = null) {
  const c = conditions || {};
  return [["Début", start && dateTimeFr(start), null], ["Durée", minutes && duration(minutes), null], ...(c.nozzles || []).map((n) => {
    const mm = n.mm ? `${n.mm} mm` : null;
    return [NOZZLES[n.side] || "Buse", degrees(n.temp) || mm, n.temp ? mm : null];
  }),
  ["Plateau", degrees(c.bed), null], ["Caisson", degrees(c.chamber), c.chamber_set ? null : "mesuré"],
  ["Vitesse max", SPEEDS[c.speed], c.speed_pct ? `${c.speed_pct} %` : null],
  ["Couches", c.layers && String(c.layers), null]].filter(([, value]) => value);
}

/** Réglages notés en morceaux, sans `except` ; [] s'il n'y en a pas. */
function noted(settings, except) {
  const left = Object.fromEntries(Object.entries(settings?.noted || {}).filter(([name]) => !except.includes(name)));
  // la vitesse en dernier : les températures et la valeur K se comparent d'abord
  const { speed_mm_s: speed, ...rest } = left;
  return [...settingsParts(rest), ...settingsParts({ speed_mm_s: speed })].map((p) => p.text);
}

/** Sous une bobine de l'historique ; null s'il n'y a rien. */
export function notedText(settings, conditions) {
  const k = settings?.k ? `K ${settings.k} (imprimante)` : null;
  const parts = noted(settings, [...(conditions ? PRINTER_GIVES : []), ...(k ? ["k_factor"] : [])]);
  return [k, parts.length ? `Réglages notés : ${parts.join(" · ")}` : null].filter(Boolean).join(" · ") || null;
}

/** Fiche de la bobine : une ligne par impression, pour comparer ; null s'il n'y a rien. */
export function shortText({ conditions: c, settings, minutes }) {
  const time = minutes ? duration(minutes) : null;
  if (!c) return [notedText(settings, null), time].filter(Boolean).join(" · ") || null;
  const temps = (c.nozzles || []).map((n) => n.temp).filter(Boolean), k = settings?.k || settings?.noted?.k_factor;
  return [temps.length ? `${temps.length > 1 ? "Buses" : "Buse"} ${degrees(temps.join(" / "))}` : null, c.bed ? `Plateau ${degrees(c.bed)}` : null,
    c.chamber ? `Caisson ${degrees(c.chamber)}` : null, k ? `K ${k}` : null,
    c.speed && c.speed !== "standard" ? SPEEDS[c.speed] : null, time].filter(Boolean).join(" · ") || null;
}

/** La bobine d'une impression qui n'en a utilisé qu'une ; null si une autre a servi, même non notée, ou si elle est supprimée. */
export function onlyLine(lines) {
  const used = lines.filter((l) => l.removed_g || l.grams);
  return used.length === 1 && used[0].spool_id ? used[0] : null;
}

/** Valeurs à reprendre pour le filament : celles de l'imprimante d'abord, puis celles qui étaient notées. Sans la buse quand
 *  deux ont servi (laquelle ?), ni un caisson seulement mesuré. */
export function reusable(conditions, settings) {
  const c = conditions || {}, nozzles = c.nozzles || [];
  const given = { nozzle_temp_c: nozzles.length === 1 ? nozzles[0].temp : null, bed_temp_c: c.bed, chamber_temp_c: c.chamber_set ? c.chamber : null,
    k_factor: settings?.k };
  const out = { ...settings?.noted, ...Object.fromEntries(Object.entries(given).filter(([, v]) => v)) };
  if (nozzles.length > 1) delete out.nozzle_temp_c;
  return out;
}

/** Valeurs propres à la couleur une fois `values` reprises ; `st` : ses réglages d'aujourd'hui pour la buse, s'il y en a. */
export function reused(values, st) {
  const own = Object.fromEntries(Object.entries(values).map(([name, v]) => [name, v === st?.gamme?.[name] ? null : v]));
  return { ...st?.own_values, ...own };
}
