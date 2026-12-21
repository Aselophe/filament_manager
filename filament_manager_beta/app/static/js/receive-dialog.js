// Réception d'une partie d'une commande : combien de bobines d'une référence sont arrivées, et où les ranger.
import { api } from "./api.js";
import { locationOptions } from "./locations.js";
import { field, formModal, h, numberInput, select } from "./ui.js";

/** `line` : ligne de l'encadré « En commande » (filament_id, label, count) ; `order` : sa commande
 *  (order_id, null sans commande ; titre affiché). Résout le nombre de bobines rangées, ou null si annulé. */
export function openReceiveDialog(line, order) {
  const countIn = numberInput(String(line.count));
  countIn.setAttribute("aria-label", "Nombre reçu");
  const places = locationOptions({ printer: false }).filter(([code]) => code !== "COMMANDE");
  const placeSel = select(places, "STOCK");
  const content = h("div", {},
    h("p", {}, h("strong", {}, line.label)),
    h("p", { class: "muted" }, `${order.title} · ${line.count} commandée${line.count > 1 ? "s" : ""}`),
    field("Nombre reçu", countIn, line.count > 1 ? `De 1 à ${line.count} ; les autres restent en commande.` : null),
    field("Ranger dans", placeSel));
  return formModal("Réception", content, async () => {
    const count = Number(countIn.value.trim());
    if (!Number.isInteger(count) || count < 1 || count > line.count) {
      throw new Error(`Nombre reçu : de 1 à ${line.count}`);
    }
    const r = await api.post("api/spools/receive", {
      order_id: order.order_id, filament_id: line.filament_id, count, location: placeSel.value });
    return r.moved;
  }, "Reçues");
}
