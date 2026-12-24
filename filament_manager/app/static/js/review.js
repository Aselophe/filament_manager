// Avis sur une référence : note de 1 à 10, commentaire, statut d'usage (ok, plus livrable, bloquée, pas
// compatible). Pastilles affichées dans les listes ; carte « Mon avis » sur la page de la référence.
import { api } from "./api.js";
import { attempt, h, toast } from "./ui.js";

// [clé, libellé, symbole, aide]
export const USAGE = [
  ["ok", "OK", "✓", "Rien à signaler."],
  ["plus_livrable", "Plus livrable", "⊘", "On ne le trouve plus : à remplacer par un autre au prochain achat."],
  ["bloquee", "Bloqué", "⛔", "Je n'en veux plus : signalé partout où on le choisit."],
  ["incompatible", "Pas compatible", "⚠", "Ne convient pas à l'imprimante ou à la buse."],
];
const USAGE_BY_KEY = Object.fromEntries(USAGE.map((u) => [u[0], u]));

/** Référence à éviter (bloquée ou pas compatible) : en fin de liste et signalée quand on la choisit. */
export const avoid = (status) => status === "bloquee" || status === "incompatible";

/** Pastilles d'avis : « ★ 8 » et le statut s'il n'est pas « ok » ; null s'il n'y a rien à montrer. */
export function reviewBadges(rating, status) {
  const u = status && status !== "ok" ? USAGE_BY_KEY[status] : null;
  if (!rating && !u) return null;
  return h("span", { class: "review-badges" },
    rating ? h("span", { class: "rating-pill", title: `Ma note : ${rating}/10`, "aria-label": `Note ${rating} sur 10` }, `★ ${rating}`) : null,
    u ? h("span", { class: `usage-pill ${u[0]}`, title: u[3] }, `${u[2]} ${u[1]}`) : null);
}

/** Texte court pour une option de menu déroulant : « — ⛔ Bloqué », « — ★ 8 ». */
export function reviewSuffix(rating, status) {
  const u = status && status !== "ok" ? USAGE_BY_KEY[status] : null;
  const parts = [u ? `${u[2]} ${u[1]}` : null, rating ? `★ ${rating}` : null].filter(Boolean);
  return parts.length ? ` — ${parts.join(" · ")}` : "";
}

/** Évaluation de 1 à 10, un toucher sur le même chiffre l'efface : { el, text : « 8/10 », value() }. */
export function ratingScale(start, label, none) {
  let rating = start || null;
  const el = h("div", { class: "rating-scale", role: "radiogroup", "aria-label": label });
  const text = h("span", { class: "rating-value" });
  const dots = Array.from({ length: 10 }, (_, i) => i + 1).map((n) => h("button", { type: "button", role: "radio", "aria-label": `${n} sur 10`,
    onclick: () => { rating = rating === n ? null : n; draw(); } }, String(n)));
  el.append(...dots);
  function draw() {
    dots.forEach((dot, i) => {
      dot.className = `rating-dot${rating && i < rating ? " on" : ""}`;
      dot.setAttribute("aria-checked", String(rating === i + 1));
    });
    text.textContent = rating ? `${rating}/10` : none;
  }
  draw();
  return { el, text, value: () => rating };
}

/** Carte « Mon avis » : statut, note (un toucher sur la même note l'efface), commentaire ; Enregistrer. */
export function reviewCard(f, reload) {
  let status = f.usage_status || "ok";
  const statusRow = h("div", { class: "usage-choices", role: "radiogroup", "aria-label": "Statut" });
  const statusHint = h("p", { class: "hint" });
  const scale = ratingScale(f.rating, "Note sur 10", "sans note");
  const text = h("textarea", { rows: 3, placeholder: "Ex. : très propre en 0.4, un peu de fils à 220 °C…",
    "aria-label": "Commentaire ou recommandation" }, f.review ?? "");

  function draw() {
    statusRow.replaceChildren(...USAGE.map(([key, label, sym]) => h("button", {
      type: "button", class: `usage-choice ${key}`, role: "radio", "aria-checked": String(status === key),
      onclick: () => { status = key; draw(); } }, h("span", { class: "usage-sym", "aria-hidden": "true" }, sym), label)));
    statusHint.textContent = USAGE_BY_KEY[status][3];
  }
  draw();

  return h("section", { class: "card review-card" },
    h("h2", {}, "Mon avis"),
    h("p", { class: "field-label" }, "Statut"), statusRow, statusHint,
    h("p", { class: "field-label" }, "Ma note ", scale.text), scale.el,
    h("label", { class: "field-label", for: "avis-texte" }, "Commentaire ou recommandation"),
    Object.assign(text, { id: "avis-texte" }),
    h("div", { class: "actions" }, h("button", { type: "button", class: "btn primary", onclick: () => attempt(async () => {
      await api.put(`api/filaments/${f.id}/review`, { rating: scale.value(), review: text.value, usage_status: status });
      toast("Avis enregistré", "ok");
      await reload();
    }) }, "Enregistrer l'avis")));
}
