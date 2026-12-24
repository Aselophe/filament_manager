// Impressions réussies et ratées : le choix, le bouton pour changer après coup, et les chiffres (Comptabilité, fiche bobine).
import { barPct } from "./accounting.js";
import { api } from "./api.js";
import { pctText } from "./chart.js";
import { chf, grams, kg } from "./format.js";
import { h, toast, whileBusy } from "./ui.js";

export const weight = (g) => (g < 1000 ? grams(g) : kg(g));

export const printCount = (n) => (n === 1 ? "1 impression" : `${n} impressions`);

export const failedCount = (n) => (n === 1 ? "1 ratée" : `${n} ratées`);

/** Coût du filament, en disant si des prix manquent ; vide si rien n'a été retiré. */
export function costText({ grams: g, cost_cents: cents, unknown_cost: unknown }) {
  if (!g) return "";
  if (!unknown) return chf(cents);
  return cents ? `${chf(cents)} + prix inconnus` : "prix inconnu";
}

/** Part ratée en grammes : « 8 % », « 0 % » ; vide si rien n'a été retiré. */
export function shareText(part, total) {
  if (!total) return "";
  return part ? pctText((part / total) * 100) : "0 %";
}

let groups = 0;

/** Choix « Réussie / Ratée » : { el, failed() }. */
export function resultChoice(failed = false) {
  const name = `resultat-${++groups}`;
  const [good, bad] = [false, true].map((value) => h("input", { type: "radio", name, checked: value === failed }));
  return { failed: () => bad.checked,
    el: h("fieldset", { class: "radios print-result" }, h("legend", {}, "Résultat"),
      h("label", { class: "radio" }, good, "Réussie"), h("label", { class: "radio" }, bad, "Ratée")) };
}

/** Bouton pour changer le résultat d'une impression terminée ; null si elle a été arrêtée : toujours ratée. */
export function resultButton(p, refresh) {
  if (!p.completed) return null;
  const b = h("button", { type: "button", class: "btn small", onclick: () => whileBusy([b], async () => {
    await api.post(`api/prints/${p.id}/result`, { failed: !p.failed });
    toast(p.failed ? "Impression marquée réussie" : "Impression marquée ratée", "ok");
    await refresh();
  }) }, p.failed ? "Marquer réussie" : "Marquer ratée");
  return b;
}

/** Deux lignes, réussies et ratées : nombre, coût, grammes et part des grammes. */
export function resultRows({ done, failed }) {
  const total = done.grams + failed.grams;
  const row = (label, x, kind) => h("li", {}, h("div", { class: "bar-row" },
    h("span", { class: "bar-name" }, label, h("span", { class: "row-sub" }, [printCount(x.count), costText(x)].filter(Boolean).join(" · "))),
    h("span", { class: `hbar ${kind}`, "aria-hidden": "true" }, h("span", { class: "hbar-fill", style: { width: `${barPct(x.grams, total)}%` } })),
    h("span", { class: "print-figures num" }, h("strong", {}, weight(x.grams)), h("span", { class: "muted" }, shareText(x.grams, total)))));
  return h("ul", { class: "list bar-list" }, row("Réussies", done, "used"), row("Ratées", failed, "failed"));
}
