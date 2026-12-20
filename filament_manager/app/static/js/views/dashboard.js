// Tableau de bord : emplacements AMS et externe, alertes de seuil bas, valeur du stock, stock par matière.
import { api } from "../api.js";
import { chf, grams, kg, locationLabel, settingsText } from "../format.js";
import { bar, h, swatch } from "../ui.js";

function slotCard(slot, nozzle) {
  const s = slot.spool;
  const title = h("div", { class: "slot-loc" }, locationLabel(slot.location));
  if (!s) {
    return h("div", { class: "slot empty" }, title, h("div", { class: "slot-empty" }, "Vide"));
  }
  let settings;
  if (!nozzle) settings = h("div", { class: "slot-settings muted" }, "Aucune buse montée");
  else if (s.settings && settingsText(s.settings)) settings = h("div", { class: "slot-settings" }, settingsText(s.settings));
  else settings = h("div", { class: "slot-settings muted" }, "Pas de réglage pour la buse montée");
  return h("a", { class: `slot${s.low ? " is-low" : ""}`, href: `#/bobine/${s.id}` },
    title,
    h("div", { class: "slot-main" }, swatch(s.color_hex, "lg", s.translucent), h("div", { class: "slot-label" }, s.label)),
    h("div", { class: "slot-remaining" }, bar(s.percent, s.low),
      h("span", { class: "num" }, `${s.percent} %`), h("span", { class: "num muted" }, grams(s.remaining_g))),
    settings);
}

export async function render(root) {
  const d = await api.get("api/dashboard");
  const bySlot = Object.fromEntries(d.slots.map((s) => [s.location, s]));
  const group = (title, locs) => h("section", { class: "slot-group" },
    h("h2", {}, title), h("div", { class: "slots" }, locs.map((l) => slotCard(bySlot[l], d.mounted_nozzle))));

  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, "Tableau de bord"),
      h("a", { class: "chip", href: "#/buses" },
        d.mounted_nozzle ? `Buse montée : ${d.mounted_nozzle.label}` : "Aucune buse montée")),
    group("AMS 1", ["AMS1-1", "AMS1-2", "AMS1-3", "AMS1-4"]),
    group("AMS 2", ["AMS2-1", "AMS2-2", "AMS2-3", "AMS2-4"]),
    group("Support externe", ["EXT"]),
    h("section", { class: "card" },
      h("h2", {}, "Alertes de seuil bas"),
      d.low.length
        ? h("ul", { class: "list" }, d.low.map((s) => h("li", {},
          h("a", { class: "row", href: `#/bobine/${s.id}` },
            swatch(s.color_hex, "", s.translucent),
            h("span", { class: "row-main" }, h("span", { class: "row-title" }, s.label),
              h("span", { class: "row-sub" }, locationLabel(s.location))),
            h("span", { class: "num strong low-text" }, grams(s.remaining_g))))))
        : h("p", { class: "muted" }, "Aucune bobine sous le seuil.")),
    h("div", { class: "grid-2" },
      h("section", { class: "card" },
        h("h2", {}, "Valeur du stock"),
        h("p", { class: "big num" }, chf(d.stock_value_cents))),
      h("section", { class: "card" },
        h("h2", {}, "Stock par matière"),
        d.stock_by_material.length
          ? h("table", { class: "table" }, h("tbody", {}, d.stock_by_material.map((m) =>
            h("tr", {}, h("td", {}, m.material), h("td", { class: "num right" }, kg(m.grams))))))
          : h("p", { class: "muted" }, "Aucune bobine en stock."))));
}
