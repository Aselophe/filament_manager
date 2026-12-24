// « Couleur à vérifier » : l'imprimante ne voit pas la couleur notée. Les deux couleurs, puis trois réponses.
import { api } from "./api.js";
import { attempt, h, modal, swatch, toast } from "./ui.js";

const pair = (d, codes) => [[d.noted_color, "Notée"], [d.seen_color, "Imprimante"]].map(([hex, label]) => h("span", { class: "color-side" },
  swatch(hex, codes ? "" : "dot"), h("span", {}, label), codes ? h("span", { class: "muted num", translate: "no" }, hex.toUpperCase()) : null));

/** Les deux couleurs côte à côte, dans le message. */
export const colorPair = (d) => h("span", { class: "color-pair" }, pair(d, false));

/** Montre l'ancienne et la nouvelle couleur avec leurs codes ; résout true si la nouvelle est enregistrée. */
function correct(d) {
  return modal("Corriger la couleur", (close) => {
    const take = h("button", { type: "button", class: "btn primary", onclick: async () => {
      take.disabled = true;
      const done = await attempt(async () => {
        await api.put(`api/filaments/${d.filament_id}/color`, { color_hex: d.seen_color });
        return api.post("api/prints/doubts/ok", { key: d.key }); // réglé : l'impression en cours ne doit plus le retenir à la fin
      });
      take.disabled = false;
      if (!done) return;
      toast("Couleur corrigée", "ok");
      close(true);
    } }, "Prendre la couleur de l'imprimante");
    return h("div", { class: "sheet-body" },
      h("p", { class: "strong", translate: "no" }, d.label),
      h("div", { class: "color-codes" }, pair(d, true)),
      h("p", { class: "hint" }, d.chip ? "Couleur lue sur la puce Bambu Lab : c'est celle du fabricant."
        : "Sans puce Bambu Lab, l'imprimante montre la couleur choisie dans ses réglages : elle est souvent approximative."),
      h("p", { class: "hint" }, "Seule la couleur affichée change, pour toutes les bobines de ce filament. Son nom et le reste ne bougent pas."),
      h("div", { class: "actions wrap" }, h("button", { type: "button", class: "btn", onclick: () => close(false) }, "Annuler"), take));
  });
}

/** Une autre bobine est en place : la choisir, comme avec ⇄ sur l'accueil. */
async function change(d) {
  const { openLoadSheet } = await import("./slot-sheet.js"); // chargé ici : il se sert lui-même de print-live.js
  const spool = await api.get(`api/spools/${d.spool_id}`);
  return openLoadSheet({ location: d.code, label: d.place }, spool, { empty: false, type: d.seen_type, color: d.seen_color });
}

/** Boutons « Corriger la couleur » et « C'est une autre bobine » ; refresh() après un changement. */
export const colorButtons = (d, refresh) => [["Corriger la couleur", correct], ["C'est une autre bobine", change]].map(([label, answer]) =>
  h("button", { type: "button", class: "btn small", onclick: () => attempt(async () => { if (await answer(d)) await refresh(); }) }, label));
