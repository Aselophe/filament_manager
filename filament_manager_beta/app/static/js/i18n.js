// Langue de l'interface : français (langue de référence, écrite dans le code) ou anglais.
// L'anglais est appliqué à l'affichage : chaque texte de la page (et les attributs placeholder, aria-label,
// title) est cherché dans le dictionnaire EN (clé = texte français exact). Les textes avec des valeurs
// variables ont des clés à trous « {0} bobines » ; les valeurs trouvées sont elles-mêmes traduites si elles
// sont dans le dictionnaire (« Neuve · n° 3 »). Un texte absent du dictionnaire reste en français.
// Le contenu saisi par l'utilisateur (champs, zones de texte, éléments marqués translate="no") n'est jamais touché.
import { EN } from "./i18n-en.js";

const KEY = "filotheque-langue";
export const LANGS = [["auto", "Automatique"], ["fr", "Français"], ["en", "English"]];

/** Choix enregistré dans ce navigateur : « auto », « fr » ou « en ». */
export function storedLang() {
  try {
    const v = localStorage.getItem(KEY);
    return v === "fr" || v === "en" ? v : "auto";
  } catch {
    return "auto";
  }
}

/** Langue effective : celle choisie, sinon celle du navigateur (français s'il le demande, anglais sinon). */
export function currentLang() {
  const v = storedLang();
  if (v !== "auto") return v;
  const prefs = navigator.languages?.length ? navigator.languages : [navigator.language || "fr"];
  return prefs.some((l) => String(l).toLowerCase().startsWith("fr")) ? "fr" : "en";
}

/** Enregistre le choix et recharge la page (le plus simple pour repartir d'un affichage cohérent). */
export function setLang(v) {
  try { localStorage.setItem(KEY, v); } catch { /* choix gardé pour cette visite seulement */ }
  location.reload();
}

// ---------- Dictionnaire : textes exacts, puis modèles à trous ----------

const exact = new Map();
const patterns = [];
const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
// espaces insécables posés à l'affichage (typography.js) : équivalents à une espace ordinaire
const NBSP = /\u00a0/g;
for (const [rawFr, rawEn] of Object.entries(EN)) {
  // espaces de bord ignorés : ceux du texte affiché sont conservés tels quels
  const fr = rawFr.trim();
  const en = rawEn.trim();
  if (!/\{\d\}/.test(fr)) {
    exact.set(fr, en);
    continue;
  }
  const order = [];
  const re = escape(fr).replace(/ /g, "[ \\u00a0]").replace(/\\\{(\d)\\\}/g, (_, n) => {
    order.push(Number(n));
    return "(.*?)";
  });
  // les modèles avec le plus de texte fixe passent d'abord (« {0} bobines neuves » avant « {0} bobines »)
  const weight = fr.replace(/\{\d\}/g, "").trim().length;
  // un modèle presque sans texte fixe (« {0} : {1} ») attraperait n'importe quelle phrase : refusé
  if (weight >= 2) patterns.push({ re: new RegExp(`^${re}$`, "s"), order, en, weight });
}
patterns.sort((a, b) => b.weight - a.weight);

const SEPARATORS = [" · ", " — ", " ; ", "\u00a0; ", " › "];

/** Traduction d'un texte (espaces de bord conservés) ; le texte lui-même s'il est inconnu. */
export function tr(text, depth = 0) {
  if (!text || depth > 3) return text;
  const lead = text.match(/^\s*/)[0];
  const trail = text.slice(lead.length).match(/\s*$/)[0];
  const core = text.slice(lead.length, text.length - trail.length);
  if (!core || !/[A-Za-zÀ-ÿ]/.test(core)) return text;
  const done = translateCore(core, depth);
  return done === null ? text : lead + done + trail;
}

function translateCore(core, depth) {
  const plain = core.replace(NBSP, " ");
  if (exact.has(plain)) return exact.get(plain);
  for (const p of patterns) {
    const m = p.re.exec(core);
    if (!m) continue;
    return p.en.replace(/\{(\d)\}/g, (_, n) => {
      const v = m[p.order.indexOf(Number(n)) + 1] ?? "";
      return tr(v, depth + 1);
    });
  }
  // texte composé : « Neuve · n° 3 · 22.99 CHF » → chaque morceau
  for (const sep of SEPARATORS) {
    if (!core.includes(sep)) continue;
    const parts = core.split(sep);
    const out = parts.map((x) => tr(x, depth + 1));
    if (out.some((x, i) => x !== parts[i])) return out.join(sep);
  }
  return null;
}

// ---------- Application à la page ----------

const ATTRS = ["placeholder", "alt", "aria-label", "title", "data-label"];
const SKIP = new Set(["SCRIPT", "STYLE", "TEXTAREA", "INPUT", "CODE"]);

function skipped(el) {
  return !el || SKIP.has(el.nodeName) || el.closest?.('[translate="no"]');
}

/** Attributs (placeholder, aria-label, title) : traduits aussi sur les champs de saisie. */
function attrsSkipped(el) {
  return !el || el.nodeName === "SCRIPT" || el.closest?.('[translate="no"]');
}

const translated = new WeakMap(); // nœud → texte anglais posé (évite de retraduire une traduction)

function translateText(node) {
  if (skipped(node.parentElement) || translated.get(node) === node.nodeValue) return;
  const t = tr(node.nodeValue);
  if (t !== node.nodeValue) {
    translated.set(node, t);
    node.nodeValue = t;
  }
}

function translateAttrs(el) {
  if (attrsSkipped(el)) return;
  for (const a of ATTRS) {
    const v = el.getAttribute(a);
    if (v) {
      const t = tr(v);
      if (t !== v) el.setAttribute(a, t);
    }
  }
}

function translateTree(root) {
  if (root.nodeType === Node.TEXT_NODE) return translateText(root);
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  translateAttrs(root);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (n.nodeType === Node.TEXT_NODE) translateText(n);
    else translateAttrs(n);
  }
}

/** Démarre la traduction de la page si la langue est l'anglais (rien à faire en français). */
export function startTranslation() {
  const lang = currentLang();
  document.documentElement.lang = lang;
  if (lang === "fr") return;
  document.title = tr(document.title);
  translateTree(document.body);
  new MutationObserver((records) => {
    for (const r of records) {
      if (r.type === "childList") r.addedNodes.forEach(translateTree);
      else if (r.type === "characterData") translateText(r.target);
      else if (r.type === "attributes") translateAttrs(r.target);
    }
  }).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
}
