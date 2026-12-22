// Regroupement des bobines : marque > matière > couleur > référence. Pur, sans DOM.
import { chf } from "./format.js";
import { STATE_WORDS, countsText } from "./spool-state.js";

const COUNT_KEYS = STATE_WORDS.map(([k]) => k);

const byName = (a, b) => a.localeCompare(b, "fr", { sensitivity: "base" });
const fold = (s) => (s || "").trim().toLocaleLowerCase("fr");

/** Clé de couleur : nom sans casse ni espaces autour, plus le drapeau translucide. */
export function colorKey(name, translucent) {
  return `${fold(name)}|${translucent ? 1 : 0}`;
}

/** « 2 neuves · 1 entamée » ; zéros omis ; « Aucune bobine » si tout est à zéro. */
export function cumulText(counts) {
  return countsText(counts) || "Aucune bobine";
}

const CUMUL_ROWS = [["commandee", "Commandées"], ["neuve", "Neuves"], ["entamee", "Entamées"], ["terminee", "Terminées"],
  ["vendue", "Vendues"], ["donnee", "Données"], ["jetee", "Jetées"]];

/** Fiche référence, « Mes bobines » : [libellé, nombre] des états présents seulement. */
export function cumulRows(counts) {
  return CUMUL_ROWS.filter(([k]) => counts[k]).map(([k, label]) => [label, counts[k]]);
}

/** « 2 bobines · 17.98 CHF » (+ « , dont 1 sans prix ») pour les bobines affichées d'une référence. */
export function refCostText(ref) {
  const n = ref.spools.length;
  const text = `${n} bobine${n > 1 ? "s" : ""} · ${chf(ref.cost_cents)}`;
  return ref.unpriced ? `${text}, dont ${ref.unpriced} sans prix` : text;
}

function emptyCounts() {
  return Object.fromEntries(COUNT_KEYS.map((k) => [k, 0]));
}

/** Retire la Map de travail d'un niveau et trie ses enfants. */
function sortedValues(map, key) {
  return [...map.values()].sort((a, b) => byName(a[key], b[key]));
}

/**
 * `spools` : bobines affichées (après filtres) ; `summaries` : GET api/filaments/summary.
 * `count` = nombre de bobines affichées ; `counts` / `remaining_g` d'une référence : tous statuts.
 */
export function groupSpools(spools, summaries) {
  const summaryOf = new Map((summaries || []).map((s) => [s.filament_id, s]));
  const brands = new Map();
  for (const s of spools) {
    const brand = brands.get(s.brand) ?? { brand: s.brand, count: 0, materials: new Map() };
    brands.set(s.brand, brand);
    const material = brand.materials.get(s.material) ?? { material: s.material, count: 0, colors: new Map() };
    brand.materials.set(s.material, material);
    const key = colorKey(s.color_name, s.translucent);
    let color = material.colors.get(key);
    if (!color) {
      color = { key, name: (s.color_name || "").trim(), hex: s.color_hex, translucent: Boolean(s.translucent),
        count: 0, references: new Map(), newest: -1 };
      material.colors.set(key, color);
    }
    // nom et teinte de la référence la plus récente, comme la liste des couleurs du serveur
    if (s.filament_id > color.newest) {
      color.newest = s.filament_id;
      color.name = (s.color_name || "").trim();
      color.hex = s.color_hex;
    }
    let ref = color.references.get(s.filament_id);
    if (!ref) {
      const sum = summaryOf.get(s.filament_id);
      ref = { filament_id: s.filament_id, label: sum?.label ?? s.label, model: sum?.model ?? s.model,
        counts: { ...emptyCounts(), ...(sum?.counts ?? {}) }, remaining_g: sum?.remaining_g ?? 0, spools: [],
        cost_cents: 0, unpriced: 0 };
      color.references.set(s.filament_id, ref);
    }
    ref.spools.push(s);
    // coût réel (prix + quote-part des frais) des bobines affichées
    ref.cost_cents += s.real_cost_cents ?? 0;
    if (s.price_cents === null || s.price_cents === undefined) ref.unpriced += 1;
    brand.count += 1;
    material.count += 1;
    color.count += 1;
  }
  return sortedValues(brands, "brand").map((b) => ({
    brand: b.brand,
    count: b.count,
    materials: sortedValues(b.materials, "material").map((m) => ({
      material: m.material,
      count: m.count,
      colors: [...m.colors.values()]
        .sort((x, y) => byName(x.name, y.name) || Number(x.translucent) - Number(y.translucent))
        .map(({ newest, references, ...c }) => ({
          ...c,
          references: [...references.values()].sort((x, y) => byName(x.model || "", y.model || "")),
        })),
    })),
  }));
}
