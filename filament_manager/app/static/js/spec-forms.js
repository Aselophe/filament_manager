// Fenêtres de saisie de la fiche fabricant et des réglages par buse, pour une gamme ou une couleur.
import { parseDecimal } from "./parse.js";
import { SPEC_RANGES, settingItems, specItems, settingsParts } from "./specs.js";
import { field, formModal, h, numberInput, readNumber } from "./ui.js";

const MAX = { fan_min_pct: 100, fan_max_pct: 100, flow_ratio: 2, k_factor: 2 };
const text = (v) => (v === null || v === undefined ? "" : String(v));

export const fieldLabel = ([, label, , unit]) => (unit ? `${label} (${unit})` : label);

function inputFor([, , kind], value, placeholder) {
  if (kind === "textarea") return h("textarea", { rows: 2, placeholder: text(placeholder) }, text(value));
  if (kind === "text" || kind === "url") {
    return h("input", { type: "text", inputmode: kind === "url" ? "url" : "text", autocomplete: "off",
      value: text(value), placeholder: text(placeholder) });
  }
  return numberInput(text(value), text(placeholder));
}

/** Lit les champs ; lève une erreur en français (nombre invalide, plage inversée, lien…). */
function readFields(fields, inputs) {
  const body = {};
  for (const f of fields) {
    const [col, , kind] = f;
    const label = fieldLabel(f);
    if (kind === "int" || kind === "real") {
      const v = readNumber(inputs[col], parseDecimal, label);
      if (v !== null) {
        if (v < 0) throw new Error(`${label} : nombre positif attendu`);
        if (kind === "int" && !Number.isInteger(v)) throw new Error(`${label} : nombre entier attendu`);
        if (MAX[col] !== undefined && v > MAX[col]) throw new Error(`${label} : ${MAX[col]} au plus`);
        if (col === "flow_ratio" && v === 0) throw new Error(`${label} : plus que 0 attendu`);
      }
      body[col] = v;
    } else {
      const t = inputs[col].value.trim();
      if (kind === "url" && t && !/^https?:\/\/\S+$/i.test(t)) {
        throw new Error(`${label} : adresse commençant par http:// ou https:// attendue`);
      }
      body[col] = t || null;
    }
  }
  for (const [lo, hi, label] of SPEC_RANGES) {
    if (body[lo] !== null && body[lo] !== undefined && body[hi] !== null && body[hi] !== undefined && body[lo] > body[hi]) {
      throw new Error(`${label} : le minimum dépasse le maximum`);
    }
  }
  return body;
}

/** Fenêtre de saisie. `placeholders` : valeurs de la gamme montrées en gris (saisie pour une couleur). */
export function editValues({ title, fields, values, placeholders = null, hint, save }) {
  const inputs = {};
  const numbers = [];
  const texts = [];
  for (const f of fields) {
    inputs[f[0]] = inputFor(f, values?.[f[0]], placeholders?.[f[0]]);
    (f[2] === "int" || f[2] === "real" ? numbers : texts).push(field(fieldLabel(f), inputs[f[0]]));
  }
  return formModal(title, [h("div", { class: "grid-2" }, numbers), texts,
    hint ? h("p", { class: "hint" }, hint) : null], () => save(readFields(fields, inputs)));
}

const SOURCES = { gamme: "toutes les couleurs", couleur: "cette couleur" };

/** Étiquette de source : valeur commune à toutes les couleurs (gris), ou propre à celle-ci. */
export function sourceTag(source) {
  return source ? h("span", { class: `source ${source}` }, SOURCES[source]) : null;
}

/** Fiche fabricant affichée : une ligne par valeur, avec sa source si `withSource`. */
export function specList(effective, sources, withSource) {
  return itemList(specItems(effective, sources), withSource);
}

/** Réglages d'une buse affichés comme la fiche fabricant, une ligne par valeur. */
export const settingList = (st) => itemList(settingItems(st), false);

function itemList(items, withSource) {
  if (!items.length) return null;
  return h("dl", { class: "spec-list" }, items.map((x) => h("div", { class: "spec-item" },
    h("dt", {}, x.label),
    h("dd", {}, x.url ? h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, "Ouvrir la fiche technique") : x.text,
      withSource ? sourceTag(x.source) : null))));
}

/** Réglages d'une buse affichés en morceaux, avec leur source si `withSource`. */
export function settingsLine(st, withSource) {
  const parts = settingsParts(st);
  if (!parts.length) return null;
  return h("span", { class: "setting-text" }, parts.map((p) => h("span", { class: "setting-part" },
    p.text, withSource ? sourceTag(p.source) : null)));
}
