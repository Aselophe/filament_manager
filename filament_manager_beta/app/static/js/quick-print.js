// « −50 g » de la fiche d'une bobine : l'impression qui vient d'être notée, à changer de résultat ou à annuler aussitôt.
import { api } from "./api.js";
import { grams } from "./format.js";
import { resultSelect } from "./print-results.js";
import { h, toast, whileBusy } from "./ui.js";

/** Encadré de l'impression `p` d'une bobine (voir api/prints/by-spool) ; `refresh` redessine la fiche. */
export function quickPrint(p, refresh) {
  const cancel = h("button", { type: "button", class: "btn small", onclick: () => whileBusy([cancel], async () => {
    await api.del(`api/prints/${p.id}`);
    toast(`${grams(p.grams)} remis`, "ok");
    await refresh();
  }) }, "Annuler");
  return h("div", { class: "quick-print", role: "status" },
    h("p", { class: "strong" }, `${grams(p.grams)} retirés, notés dans vos impressions`),
    h("div", { class: "actions wrap" }, resultSelect(p, refresh), cancel));
}
