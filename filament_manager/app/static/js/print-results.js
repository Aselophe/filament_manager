// Résultat des impressions : le choix, la liste pour changer après coup, et les chiffres (Comptabilité, fiche bobine).
import { barPct } from "./accounting.js";
import { api } from "./api.js";
import { pctText } from "./chart.js";
import { chf, grams, kg } from "./format.js";
import { h, select, toast, whileBusy } from "./ui.js";

/** Résultats possibles, dans l'ordre des choix. */
export const RESULTS = [["reussie", "Réussie"], ["defauts", "Avec défauts"], ["ratee", "Ratée"], ["test", "Test"]];

/** Retirée toute seule, sans que la personne ait dit comment est la pièce : ni réussie, ni ratée. */
export const UNANSWERED = "sans_reponse";

export const resultLabel = (result) => RESULTS.find(([k]) => k === result)[1];

export const weight = (g) => (g < 1000 ? grams(g) : kg(g));

export const printCount = (n) => (n === 1 ? "1 impression" : `${n} impressions`);

export const failedCount = (n) => (n === 1 ? "1 ratée" : `${n} ratées`);

const ignoredCount = (n) => (n === 1 ? "1 ignorée" : `${n} ignorées`);

/** Coût du filament, en disant si des prix manquent ; vide si rien n'a été retiré. */
export function costText({ grams: g, cost_cents: cents, unknown_cost: unknown }) {
  if (!g) return "";
  if (!unknown) return chf(cents);
  return cents ? `${chf(cents)} + prix inconnus` : "prix inconnu";
}

/** Part en grammes : « 8 % », « 0 % » ; vide si rien n'a été retiré. */
export function shareText(part, total) {
  if (!total) return "";
  return part ? pctText((part / total) * 100) : "0 %";
}

let groups = 0;

/** Choix du résultat : { el, result() }. */
export function resultChoice(noted = "reussie") {
  const result = noted === UNANSWERED ? "reussie" : noted;
  const name = `resultat-${++groups}`;
  const inputs = RESULTS.map(([value]) => h("input", { type: "radio", name, value, checked: value === result }));
  return { result: () => inputs.find((x) => x.checked).value,
    el: h("fieldset", { class: "radios print-result" }, h("legend", {}, "Résultat"),
      RESULTS.map(([, label], i) => h("label", { class: "radio" }, inputs[i], label)),
      h("p", { class: "hint" }, "Avec défauts : utilisable quand même. Ratée : à jeter. Test : essai ou calibrage.")) };
}

/** Liste pour changer le résultat d'une impression terminée ; null si elle a été arrêtée : toujours ratée. */
export function resultSelect(p, refresh) {
  if (!p.completed) return null;
  const sel = select(p.result === UNANSWERED ? [[UNANSWERED, "Comment est la pièce ?"], ...RESULTS] : RESULTS, p.result);
  sel.classList.add("result-select");
  sel.setAttribute("aria-label", "Résultat");
  sel.addEventListener("change", async () => {
    const result = sel.value;
    let saved = false;
    await whileBusy([sel], async () => {
      await api.post(`api/prints/${p.id}/result`, { result });
      saved = true;
      await refresh(result);
      toast(`Résultat noté : ${resultLabel(result)}`, "ok");
    });
    if (!saved) sel.value = p.result;
  });
  return sel;
}

/** Au pluriel, avec la couleur de leur barre. */
export const RESULT_ROWS = [["reussie", "Réussies", "used"], ["defauts", "Avec défauts", "flawed"], ["ratee", "Ratées", "failed"], ["test", "Tests", "test"], [UNANSWERED, "Sans réponse", "unanswered"]];

/** Impressions et grammes de tous les résultats. */
export const allPrints = (figures) => Object.keys(figures).filter((k) => RESULT_ROWS.some(([r]) => r === k)).reduce((t, k) => ({ count: t.count + figures[k].count, grams: t.grams + figures[k].grams }),
  { count: 0, grams: 0 });

/** Ce qui n'est ni réussi ni raté, s'il y en a : « 20 g sans réponse ». */
export const otherResults = (figures) => [[UNANSWERED, "sans réponse"], ["defauts", "avec défauts"], ["test", "de test"]]
  .filter(([k]) => figures[k].grams).map(([k, label]) => `${weight(figures[k].grams)} ${label}`);

/** « 12 impressions · 340 g · 7.50 CHF » : ensemble, ou un seul résultat (`only`) ; `ignored` : impressions ignorées en plus. */
export function totalText(figures, only = "", ignored = 0) {
  const parts = only ? [figures[only]] : Object.values(figures);
  const sum = (key) => parts.reduce((t, x) => t + x[key], 0);
  const all = { grams: sum("grams"), cost_cents: sum("cost_cents"), unknown_cost: parts.some((x) => x.unknown_cost) };
  return [printCount(sum("count")), weight(all.grams), costText(all), ignored ? ignoredCount(ignored) : ""].filter(Boolean).join(" · ");
}

/** Une ligne par résultat : nombre, coût, grammes et part des grammes ; « Avec défauts », « Tests » et « Sans réponse » seulement s'il y en a.
 *  `only` : ce résultat seul, avec sa part de l'ensemble. */
export function resultRows(figures, only = "") {
  const total = allPrints(figures).grams;
  return h("ul", { class: "list bar-list" }, RESULT_ROWS.filter(([k]) => only ? k === only : k === "reussie" || k === "ratee" || figures[k].count).map(([k, label, kind]) => {
    const x = figures[k];
    return h("li", {}, h("div", { class: "bar-row" },
      h("span", { class: "bar-name" }, label, h("span", { class: "row-sub" }, [printCount(x.count), costText(x)].filter(Boolean).join(" · "))),
      h("span", { class: `hbar ${kind}`, "aria-hidden": "true" }, h("span", { class: "hbar-fill", style: { width: `${barPct(x.grams, total)}%` } })),
      h("span", { class: "print-figures num" }, h("strong", {}, weight(x.grams)), h("span", { class: "muted" }, shareText(x.grams, total)))));
  }));
}
