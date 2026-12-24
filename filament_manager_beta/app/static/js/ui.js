// Petits outils d'interface partagés par les vues : création d'éléments, messages, fenêtres.
import { nbsp } from "./typography.js";

// leur texte est une valeur (enregistrée ou relue) : jamais modifié
const RAW_TEXT = new Set(["TEXTAREA", "OPTION", "CODE", "STYLE"]);

/** h("div", {class: "x", onclick: f}, "texte", enfant…) ; null/false ignorés. */
export function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  append(el, children);
  return el;
}

function append(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : RAW_TEXT.has(el.nodeName) || el.translate === false ? String(c) : nbsp(String(c)));
  }
}

const SVG_NS = "http://www.w3.org/2000/svg";

/** Comme h(), pour un élément SVG ; ses textes sont posés tels quels. */
export function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined) el.setAttribute(k, v);
  }
  for (const c of children.flat()) if (c !== null && c !== undefined) el.append(c);
  return el;
}

let toastTimer = null;

/** Message temporaire en bas de l'écran. kind : "error" | "ok". */
export function toast(message, kind = "error") {
  let box = document.getElementById("toast");
  if (!box) {
    box = h("div", { id: "toast", role: "status", "aria-live": "polite" });
    document.body.append(box);
  }
  box.textContent = nbsp(message);
  box.className = `toast show ${kind}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.className = `toast ${kind}`; }, kind === "error" ? 6000 : 3000);
}

/** Exécute une action asynchrone ; affiche l'erreur (detail de l'API) dans un message. */
export async function attempt(fn) {
  try {
    return await fn();
  } catch (e) {
    toast(e.message || String(e));
    return undefined;
  }
}

/**
 * Fenêtre modale. `build(close)` renvoie le contenu ; close(valeur) ferme et résout la promesse.
 * Échap ou « Fermer » résout avec null.
 */
let modalSeq = 0;

export function modal(title, build) {
  return new Promise((resolve) => {
    const titleId = `fenetre-${++modalSeq}`;
    const dlg = h("dialog", { class: "modal", "aria-labelledby": titleId });
    let done = false;
    const close = (value) => {
      if (done) return;
      done = true;
      dlg.close();
      dlg.remove();
      resolve(value === undefined ? null : value);
    };
    dlg.addEventListener("cancel", (e) => { e.preventDefault(); close(null); });
    dlg.append(
      h("div", { class: "modal-head" },
        h("h2", { id: titleId }, title),
        h("button", { type: "button", class: "btn ghost", onclick: () => close(null) }, "Fermer")),
      build(close));
    document.body.append(dlg);
    dlg.showModal();
  });
}

function askOnce(title, message, okLabel, danger) {
  return modal(title, (close) => h("div", {},
    h("p", {}, message),
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn", onclick: () => close(false) }, "Annuler"),
      h("button", { type: "button", class: danger ? "btn danger" : "btn primary", onclick: () => close(true) }, okLabel))))
    .then((v) => v === true);
}

/** Demande de confirmation ; résout true si l'utilisateur confirme. Action dangereuse (suppression,
 *  restauration) : double confirmation, une seconde fenêtre « Dernière vérification » doit aussi être validée. */
export async function confirmBox(message, okLabel = "Confirmer", danger = false,
  finalMessage = "Êtes-vous sûr ? Cette action ne peut pas être annulée.") {
  if (!(await askOnce("Confirmation", message, okLabel, danger))) return false;
  if (!danger) return true;
  return askOnce("Dernière vérification", finalMessage, `Oui, ${okLabel.toLowerCase()}`, true);
}

/**
 * Fenêtre contenant un formulaire. `submit()` (asynchrone) enregistre et renvoie le résultat ;
 * une erreur s'affiche dans la fenêtre sans la fermer. Résout avec le résultat (true si aucun),
 * null si l'utilisateur annule.
 */
export function formModal(title, content, submit, submitLabel = "Enregistrer") {
  return modal(title, (close) => {
    const err = errorLine();
    const save = h("button", { type: "submit", class: "btn primary" }, submitLabel);
    return h("form", {
      onsubmit: async (e) => {
        e.preventDefault();
        save.disabled = true;
        try {
          const result = await submit();
          close(result ?? true);
        } catch (ex) {
          err.show(ex.message || String(ex));
        } finally {
          save.disabled = false;
        }
      },
    },
    content,
    err,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn", onclick: () => close(null) }, "Annuler"), save));
  });
}

let fieldSeq = 0;

/** Champ de formulaire : libellé relié au champ, aide facultative (texte ou élément). */
export function field(label, input, hint) {
  if (!input.id) input.id = `champ-${++fieldSeq}`;
  let hintEl = null;
  if (hint) {
    hintEl = hint instanceof Node ? hint : h("span", { class: "hint" }, hint);
    if (!hintEl.id) hintEl.id = `${input.id}-aide`;
    input.setAttribute("aria-describedby", hintEl.id);
  }
  return h("div", { class: "field" }, h("label", { class: "field-label", for: input.id }, label), input, hintEl);
}

/** Groupe repliable (`level` : classe group-…) ; `memory` (Map clé -> ouvert) retient les choix de la session. */
export function foldGroup(memory, key, level, { expandAll, defaultOpen }, summary, content) {
  const details = h("details", { class: `group group-${level}`,
    open: expandAll || (memory.has(key) ? memory.get(key) : defaultOpen) },
  h("summary", {}, summary), content);
  // « toggle » part aussi, en différé, pour l'ouverture à la création (dont « tout déplié ») : seuls les
  // vrais changements d'état, donc ceux de l'utilisateur, sont mémorisés.
  let state = details.open;
  details.addEventListener("toggle", () => {
    if (details.open === state) return;
    state = details.open;
    memory.set(key, state);
  });
  return details;
}

/** Champ de saisie numérique (clavier décimal sur téléphone ; virgule ou point acceptés). */
export function numberInput(value, placeholder) {
  return h("input", { type: "text", inputmode: "decimal", autocomplete: "off", value: value ?? "", placeholder });
}

/** Lit un champ numérique avec `parser` (parse.js) ; lève une erreur en français si la saisie est invalide. */
export function readNumber(input, parser, label) {
  const v = parser(input.value);
  if (Number.isNaN(v)) throw new Error(`${label} : nombre invalide`);
  return v;
}

/** Zone d'erreur à l'intérieur d'une fenêtre (les messages en bas d'écran seraient masqués). */
export function errorLine() {
  const el = h("p", { class: "error-box", hidden: true });
  el.show = (msg) => { el.textContent = nbsp(msg); el.hidden = !msg; };
  return el;
}

/** Liste déroulante : options = [[valeur, libellé], …]. */
export function select(options, value, attrs = {}) {
  const el = h("select", attrs, options.map(([v, label]) => h("option", { value: String(v) }, label)));
  el.value = value === null || value === undefined ? "" : String(value);
  return el;
}

const CHECKER = "repeating-conic-gradient(#c8c8c8 0 25%, #ffffff 0 50%) 0 0 / 8px 8px";

/** Pastille de couleur ; translucide : couleur à 50 % sur fond quadrillé. */
export function swatch(hex, size = "", translucent = false) {
  const color = /^#[0-9a-fA-F]{6}$/.test(hex || "") ? hex : "#888888";
  if (!translucent) {
    return h("span", { class: `swatch ${size}`, style: { background: color }, "aria-hidden": "true" });
  }
  return h("span", { class: `swatch translucent ${size}`, role: "img", title: "translucide", "aria-label": "translucide",
    style: { background: `linear-gradient(${color}80, ${color}80), ${CHECKER}` } });
}

/** Barre de restant. */
export function bar(percent) {
  const p = Math.max(0, Math.min(100, percent || 0));
  return h("span", { class: "bar", role: "img", "aria-label": `Restant ${p} %` },
    h("span", { class: "bar-fill", style: { width: `${p}%` } }));
}

/** Texte d'un élément existant, avec la typographie de l'affichage. */
export function setText(el, text) {
  el.textContent = nbsp(text);
}

/** Dernière adresse affichée de chaque page (« /bobines » → « #/bobines?material_id=3 »), tenue par app.js. */
export const lastHash = new Map();

/** Lien « ‹ Bobines » en haut d'une fiche : retour à sa liste telle qu'on l'a quittée. */
export const backLink = (href, label) => h("a", { class: "back-link", href: lastHash.get(href.slice(1)) || href }, h("span", { "aria-hidden": "true" }, "‹"), h("span", {}, label));

/** Boutons d'une action rapide : tous bloqués tant qu'elle n'est pas finie (un double toucher ne part qu'une fois). */
export async function whileBusy(buttons, fn) {
  const free = buttons.filter((b) => !b.disabled);
  for (const b of free) b.disabled = true;
  try {
    return await attempt(fn);
  } finally {
    for (const b of free) b.disabled = false;
  }
}

/** Navigation ; recharge la page si le lien est déjà celui affiché. */
export function go(hash) {
  if (location.hash === hash) window.dispatchEvent(new HashChangeEvent("hashchange"));
  else location.hash = hash;
}
