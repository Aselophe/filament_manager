// Apparence : couleur d'accent et mode clair / sombre, choisis dans Paramètres et gardés dans ce navigateur.
import { h } from "./ui.js";

// [clé, libellé, couleur de la pastille]
export const ACCENTS = [
  ["violet", "Violet", "#5b4ff5"],
  ["bleu", "Bleu", "#1f6feb"],
  ["vert", "Vert", "#14866d"],
  ["orange", "Orange", "#d9480f"],
  ["rose", "Rose", "#d6336c"],
];
export const MODES = [["auto", "Automatique"], ["light", "Clair"], ["dark", "Sombre"]];

const KEY = "filotheque-apparence";

/** Choix enregistrés ; le stockage du navigateur peut être absent ou refusé (navigation privée). */
function load() {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || "{}");
    return { accent: v.accent || "violet", mode: v.mode || "auto" };
  } catch {
    return { accent: "violet", mode: "auto" };
  }
}

function save(v) {
  try { localStorage.setItem(KEY, JSON.stringify(v)); } catch { /* choix gardé pour cette visite seulement */ }
}

/** Applique l'apparence à la page (au démarrage et après chaque choix). */
export function applyTheme(v = load()) {
  const root = document.documentElement;
  root.dataset.accent = v.accent;
  if (v.mode === "auto") delete root.dataset.theme; else root.dataset.theme = v.mode;
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) meta.content = v.mode === "auto" ? "light dark" : v.mode;
}

/** Carte « Apparence » des Paramètres : pastilles de couleur et commutateur de mode. */
export function appearanceCard() {
  const v = load();
  const set = (patch) => {
    Object.assign(v, patch);
    save(v);
    applyTheme(v);
    draw();
  };
  const accents = h("div", { class: "accent-picker", role: "radiogroup", "aria-label": "Couleur d'accent" });
  const modes = h("div", { class: "tabs", role: "radiogroup", "aria-label": "Mode" });
  function draw() {
    accents.replaceChildren(...ACCENTS.map(([key, label, hex]) => h("button", {
      type: "button", class: "accent-dot", role: "radio", "aria-checked": String(v.accent === key),
      "aria-label": label, title: label, style: `--dot: ${hex}`, onclick: () => set({ accent: key }) })));
    modes.replaceChildren(...MODES.map(([key, label]) => h("button", {
      type: "button", class: "tab", role: "radio", "aria-checked": String(v.mode === key),
      "aria-pressed": String(v.mode === key), onclick: () => set({ mode: key }) }, label)));
  }
  draw();
  return h("section", { class: "card", id: "apparence" },
    h("h2", {}, "Apparence"),
    h("p", { class: "field-label" }, "Couleur d'accent"), accents,
    h("p", { class: "field-label" }, "Mode"), modes,
    h("p", { class: "hint" }, "Gardé dans ce navigateur seulement."));
}
