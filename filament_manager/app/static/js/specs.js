// Fiche fabricant et réglages par buse : champs, mise en forme et source (« gamme » / « couleur »).

/** Champs de la fiche fabricant, dans l'ordre du formulaire : [colonne, libellé, type, unité]. */
export const SPEC_FIELDS = [
  ["nozzle_min_c", "Buse min", "int", "°C"], ["nozzle_max_c", "Buse max", "int", "°C"],
  ["bed_min_c", "Plateau min", "int", "°C"], ["bed_max_c", "Plateau max", "int", "°C"],
  ["chamber_min_c", "Caisson min", "int", "°C"], ["chamber_max_c", "Caisson max", "int", "°C"],
  ["speed_max_mm_s", "Vitesse max", "int", "mm/s"], ["softening_c", "Ramollissement", "int", "°C"],
  ["fan_min_pct", "Ventilateur min", "int", "%"], ["fan_max_pct", "Ventilateur max", "int", "%"],
  ["dry_temp_c", "Séchage", "int", "°C"], ["dry_hours", "Durée de séchage", "real", "h"],
  ["density_g_cm3", "Densité", "real", "g/cm³"],
  ["plate", "Plateau conseillé", "text", ""], ["datasheet_url", "Lien de la fiche technique", "url", ""],
  ["note", "Note", "textarea", ""],
];

/** Paires min / max vérifiées avant l'envoi. */
export const SPEC_RANGES = [["nozzle_min_c", "nozzle_max_c", "Buse"], ["bed_min_c", "bed_max_c", "Plateau"],
  ["chamber_min_c", "chamber_max_c", "Caisson"], ["fan_min_pct", "fan_max_pct", "Ventilateur"]];

/** Champs des réglages par buse : [colonne, libellé, type, unité]. */
export const SETTING_FIELDS = [
  ["nozzle_temp_c", "Température buse", "int", "°C"], ["bed_temp_c", "Température plateau", "int", "°C"],
  ["chamber_temp_c", "Température caisson", "int", "°C"], ["speed_mm_s", "Vitesse d'impression", "int", "mm/s"],
  ["k_factor", "Facteur K", "real", ""], ["flow_ratio", "Ratio de débit", "real", ""],
  ["max_volumetric_mm3_s", "Débit volumétrique max", "real", "mm³/s"],
  ["note", "Note", "textarea", ""],
];

const known = (v) => v !== null && v !== undefined && v !== "";
const pick = (...sources) => (sources.includes("couleur") ? "couleur" : sources.find(Boolean) || null);

function range(e, s, lo, hi, unit) {
  const a = e[lo];
  const b = e[hi];
  if (!known(a) && !known(b)) return null;
  const text = known(a) && known(b) ? (a === b ? `${a} ${unit}` : `${a}–${b} ${unit}`)
    : known(a) ? `${a} ${unit} min` : `${b} ${unit} max`;
  return { text, source: pick(known(a) ? s[lo] : null, known(b) ? s[hi] : null) };
}

/** Lignes affichées de la fiche fabricant : [{label, text, source, url?}], sans les valeurs vides. */
export function specItems(effective, sources = {}) {
  const e = effective || {};
  const s = sources || {};
  const one = (col, unit) => (known(e[col]) ? { text: unit ? `${e[col]} ${unit}` : String(e[col]), source: s[col] || null } : null);
  const items = [
    ["Buse", range(e, s, "nozzle_min_c", "nozzle_max_c", "°C")],
    ["Plateau", range(e, s, "bed_min_c", "bed_max_c", "°C")],
    ["Caisson", range(e, s, "chamber_min_c", "chamber_max_c", "°C")],
    ["Vitesse max", one("speed_max_mm_s", "mm/s")],
    ["Ventilateur", range(e, s, "fan_min_pct", "fan_max_pct", "%")],
    ["Séchage", known(e.dry_temp_c) || known(e.dry_hours)
      ? { text: [known(e.dry_temp_c) ? `${e.dry_temp_c} °C` : null, known(e.dry_hours) ? `${e.dry_hours} h` : null]
        .filter(Boolean).join(" · "), source: pick(known(e.dry_temp_c) ? s.dry_temp_c : null, known(e.dry_hours) ? s.dry_hours : null) }
      : null],
    ["Ramollissement", one("softening_c", "°C")],
    ["Densité", one("density_g_cm3", "g/cm³")],
    ["Plateau conseillé", one("plate", "")],
    ["Fiche technique", known(e.datasheet_url) ? { text: "Ouvrir", url: e.datasheet_url, source: s.datasheet_url || null } : null],
    ["Note", one("note", "")],
  ];
  return items.filter(([, v]) => v).map(([label, v]) => ({ label, ...v }));
}

/** Réglages d'une buse en morceaux : [{text, source}] (note à part). */
export function settingsParts(st) {
  if (!st) return [];
  const s = st.sources || {};
  const parts = [
    ["nozzle_temp_c", (v) => `Buse ${v} °C`], ["bed_temp_c", (v) => `Plateau ${v} °C`],
    ["chamber_temp_c", (v) => `Caisson ${v} °C`], ["speed_mm_s", (v) => `${v} mm/s`],
    ["k_factor", (v) => `K ${v}`], ["flow_ratio", (v) => `Débit ${v}`],
    ["max_volumetric_mm3_s", (v) => `Max ${v} mm³/s`],
  ];
  return parts.filter(([c]) => known(st[c])).map(([c, f]) => ({ text: f(st[c]), source: s[c] || null }));
}

/** Réglages d'une buse, une ligne par valeur renseignée : [{label, text}] (fenêtre d'une place d'AMS). */
export function settingItems(st) {
  return SETTING_FIELDS.filter(([c]) => known(st?.[c]))
    .map(([c, label, , unit]) => ({ label, text: unit ? `${st[c]} ${unit}` : String(st[c]) }));
}

/** Carte d'une place d'AMS : températures (réglage de la buse montée, sinon plage de la fiche fabricant),
 *  puis réglages fins (K, débit, débit max, vitesse). */
export function slotLines(settings, spec) {
  const st = settings || {};
  const e = spec || {};
  const temps = [["Buse", "nozzle_temp_c", "nozzle_min_c", "nozzle_max_c"], ["Plateau", "bed_temp_c", "bed_min_c", "bed_max_c"],
    ["Caisson", "chamber_temp_c", "chamber_min_c", "chamber_max_c"]]
    .map(([label, set, lo, hi]) => {
      if (known(st[set])) return `${label} ${st[set]} °C`;
      const r = range(e, {}, lo, hi, "°C");
      return r ? `${label} ${r.text}` : null;
    }).filter(Boolean);
  const tuning = [["k_factor", (v) => `K ${v}`], ["flow_ratio", (v) => `Débit ${v}`],
    ["max_volumetric_mm3_s", (v) => `Max ${v} mm³/s`], ["speed_mm_s", (v) => `${v} mm/s`]]
    .filter(([c]) => known(st[c])).map(([c, f]) => f(st[c]));
  return { temps, tuning };
}

/** Réserve d'une référence : « Réserve : 2 neuves · 1 en commande ». */
export function reserveText(r) {
  const n = r?.new || 0;
  const o = r?.ordered || 0;
  const head = n ? `Réserve : ${n} neuve${n > 1 ? "s" : ""}` : "Pas de neuve en réserve";
  return o ? `${head} · ${o} en commande` : head;
}
