// Valeur K que l'imprimante ne donne pas à Home Assistant (X1, H2, P2S, X2D…) : la noter depuis l'impression.
import { api } from "./api.js";
import { parseDecimal } from "./parse.js";
import { field, formModal, h, numberInput, readNumber, toast } from "./ui.js";

/** Lien discret sous un filament ; `url` et `body` : où l'enregistrer, `done` redessine. */
export function kLink(label, url, body, done) {
  return h("button", { type: "button", class: "text-link k-link", "aria-label": `Noter la valeur K : ${label}`, onclick: async () => {
    const input = numberInput("", "0.02");
    const saved = await formModal("Valeur K", [h("p", { class: "strong", translate: "no" }, label), field("Valeur K", input),
      h("p", { class: "hint" }, "Votre imprimante ne la donne pas à Home Assistant. Elle est gardée avec cette impression, et pour ce filament.")],
    async () => {
      const k = readNumber(input, parseDecimal, "Valeur K");
      if (!(k > 0 && k <= 2)) throw new Error("Valeur K : un nombre entre 0 et 2 attendu");
      await api.post(url, { ...body, k });
    });
    if (!saved) return;
    toast("Valeur K notée", "ok");
    await done();
  } }, "Noter la valeur K");
}
