// Étiquettes à coller sur les bobines : texte du code QR (le même que services/labels.py) et fenêtre d'une étiquette.
import { h, modal } from "./ui.js";

const CODE = /^\s*filotheque\W+bobine\W+(\d{1,9})\s*$/i;

/** Numéro de la bobine d'une étiquette lue, ou null pour tout autre code. */
export function spoolFromCode(raw) {
  const m = CODE.exec(raw);
  return m ? Number(m[1]) : null;
}

const imageUrl = (id) => `api/spools/${id}/label.png`;

/** Une étiquette : aperçu, image à enregistrer, ou planche de plusieurs. */
export function openLabel(id) {
  return modal(`Étiquette de la bobine n° ${id}`, (close) => h("div", {},
    h("img", { class: "label-preview", src: imageUrl(id), alt: `Étiquette de la bobine n° ${id}` }),
    h("p", { class: "hint" }, "Collez-la sur la bobine. Ensuite, « Scanner » (Accueil, Bobines ou Références) ouvre directement sa fiche. "
      + "Image de 50 × 30 mm, pour une imprimante d'étiquettes ou une imprimante ordinaire."),
    h("div", { class: "actions wrap" },
      h("a", { class: "btn", href: `#/etiquettes?ids=${id}`, onclick: () => close() }, "Planche de plusieurs"),
      h("a", { class: "btn primary", href: imageUrl(id), download: "" }, "Enregistrer l'image"))));
}
