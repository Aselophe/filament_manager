// Bobine à 0 g selon l'appli : est-elle vraiment vide ? Partagé par la fiche d'une bobine et la fenêtre rapide de l'accueil.
import { api } from "./api.js";
import { parseGrams } from "./parse.js";
import { errorLine, h, numberInput, toast, whileBusy } from "./ui.js";

/** Question et ses deux réponses pour la bobine `s` ; `done` est appelé une fois la réponse enregistrée. */
export function emptyCheck(s, done) {
  const err = errorLine();
  const over = h("button", { type: "button", class: "btn", onclick: () => whileBusy([over, ok], async () => {
    await api.post(`api/spools/${s.id}/finish`, {});
    toast("Bobine terminée", "ok");
    await done();
  }) }, "Elle est finie");
  const input = numberInput("", "200");
  input.setAttribute("aria-label", "Restant approximatif (g)");
  const ok = h("button", { type: "submit", class: "btn primary" }, "Noter");
  const form = h("form", { class: "minus-exact", novalidate: true, onsubmit: async (e) => {
    e.preventDefault();
    if (ok.disabled) return; // déjà en route
    err.show("");
    const g = parseGrams(input.value);
    if (!(g > 0)) { err.show("Indiquez un poids en grammes"); return; }
    await whileBusy([over, ok], async () => {
      await api.post(`api/spools/${s.id}/remaining`, { mode: "net", value: g });
      toast("Restant enregistré", "ok");
      await done();
    });
  } }, h("span", {}, "Il en reste environ"), input, h("span", { class: "hint" }, "g"), ok);
  return h("div", { class: "empty-check", role: "group", "aria-label": "À vérifier" },
    h("p", { class: "strong" }, "0 g selon l'appli : est-elle vraiment vide ?"),
    h("p", { class: "hint" }, "Elle garde sa place tant que vous n'avez pas répondu."),
    form, over, err);
}
