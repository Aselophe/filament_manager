// Saisie numérique à la française : virgule ou point décimal, espaces et apostrophes
// de milliers (« 1'234,50 »). Vide → null ; texte invalide → NaN.

const NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)$/;

/** Chaîne normalisée (« 1234.50 »), null si vide, NaN si invalide. */
function normalize(s) {
  if (s === null || s === undefined) return null;
  const t = String(s).replace(/[\s'’\u00a0\u202f]/g, "").replace(",", ".");
  if (t === "") return null;
  return NUMBER.test(t) ? t : NaN;
}

/** Montant en CHF → centimes entiers (arrondi au centime, calculé depuis la chaîne). */
export function parseAmountToCents(s) {
  const t = normalize(s);
  if (t === null || Number.isNaN(t)) return t;
  const negative = t.startsWith("-");
  const [int, frac = ""] = t.replace(/^[+-]/, "").split(".");
  // décale la virgule de deux rangs dans la chaîne : « 12.345 » → « 1234.5 »
  const shifted = Number(`${int || "0"}${frac.slice(0, 2).padEnd(2, "0")}.${frac.slice(2) || "0"}`);
  const cents = Math.round(shifted);
  return negative && cents !== 0 ? -cents : cents;
}

/** Nombre décimal quelconque. */
export function parseDecimal(s) {
  const t = normalize(s);
  if (t === null || Number.isNaN(t)) return t;
  return Number(t);
}

/** Poids en grammes entiers (arrondi au gramme). */
export function parseGrams(s) {
  const v = parseDecimal(s);
  if (v === null || Number.isNaN(v)) return v;
  return Math.round(v);
}
