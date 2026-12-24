// Reste lu par l'AMS (puce Bambu Lab), sur la fiche d'une bobine : une estimation, à reprendre ou non.
import { api } from "./api.js";
import { grams } from "./format.js";
import { h, toast, whileBusy } from "./ui.js";

export const estimateText = (e) => `L'AMS estime environ ${grams(e.grams)}`;

/** Quel chiffre croire, ou pourquoi attendre. */
export function estimateNote(e) {
  if (e.wait) return "Pour corriger, attendez que l'impression soit finie, et validée si l'accueil le demande.";
  return e.never_noted ? "Jamais notée : l'application la compte pleine." : "Le calcul de l'application est en général plus juste.";
}

/** Ligne de la bobine `s` ; null si l'AMS n'en dit rien (`e` null). `done` est appelé une fois corrigé. */
export function estimateLine(s, e, done) {
  if (!e) return null;
  const fix = e.can_correct ? h("button", { type: "button", class: "btn small", "aria-label": `Corriger : ${grams(e.grams)}`,
    onclick: () => whileBusy([fix], async () => {
      await api.post(`api/prints/estimate/${s.id}`, { grams: e.grams });
      toast("Restant enregistré", "ok");
      await done();
    }) }, "Corriger") : null;
  return h("div", { class: "ams-estimate", role: "group", "aria-label": "Estimation de l'AMS" },
    h("div", {}, h("p", {}, estimateText(e)), h("p", { class: "hint" }, estimateNote(e))), fix);
}
