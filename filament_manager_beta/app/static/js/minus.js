// Retirer ce qui vient d'être imprimé : −50, −100, −250 g en un toucher, ou le poids exact donné par le logiciel
// d'impression. C'est une impression réussie, notée comme les autres (page Impressions, Comptabilité). Partagé par la fiche
// d'une bobine et la fenêtre rapide de l'accueil.
import { api } from "./api.js";
import { grams } from "./format.js";
import { parseGrams } from "./parse.js";
import { errorLine, h, numberInput, toast, whileBusy } from "./ui.js";

/** Grammes tapés dans `text`, pour une bobine où il en reste `remaining` ; erreur en clair sinon. */
export function exactGrams(text, remaining) {
  const g = parseGrams(text);
  if (!(g > 0)) throw new Error("Indiquez un poids en grammes");
  if (g > remaining) throw new Error(`Il ne reste que ${grams(remaining)}`);
  return g;
}

/** Boutons et champ de la bobine `s` ; `done` reçoit le numéro de l'impression une fois notée. */
export function minusControls(s, done) {
  const empty = s.remaining_g <= 0;
  const err = errorLine();
  const remove = (g) => whileBusy(controls, async () => {
    const { id } = await api.post("api/prints", { lines: [{ spool_id: s.id, grams: g }] });
    toast(`−${g} g`, "ok");
    await done(id);
  });
  const quick = [50, 100, 250].map((g) => h("button", { type: "button", class: "chip-btn", disabled: empty,
    "aria-label": `Retirer ${g} g`, onclick: () => remove(Math.min(g, s.remaining_g)) }, `−${g} g`));
  const input = numberInput("", "Autre");
  input.setAttribute("aria-label", "Autre poids (g)");
  input.disabled = empty;
  const ok = h("button", { type: "submit", class: "chip-btn", disabled: empty }, "Retirer");
  const controls = [...quick, ok];
  const form = h("form", { class: "minus-exact", novalidate: true, onsubmit: async (e) => {
    e.preventDefault();
    if (ok.disabled) return; // déjà en route
    err.show("");
    let g;
    try { g = exactGrams(input.value, s.remaining_g); } catch (ex) { err.show(ex.message); return; }
    await remove(g);
  } }, input, h("span", { class: "hint" }, "g"), ok);
  return h("div", { class: "quick-minus", role: "group", "aria-label": "Retirer rapidement" },
    h("span", { class: "hint" }, "Imprimé :"), quick, form, err);
}
