// Tableau de bord : à racheter (alertes de stock déclenchées), places d'AMS et supports externes déclarés, alertes de seuil bas, valeur du stock, stock par matière.
import { api } from "../api.js";
import { restockText } from "../alerts.js";
import { chf, grams, kg, settingsText } from "../format.js";
import { locationLabel } from "../locations.js";
import { bar, h, swatch } from "../ui.js";

/** « À racheter » : seulement s'il y a au moins une alerte déclenchée (Paramètres > Alertes de stock). */
function restockCard(restock) {
  if (!restock.length) return null;
  return h("section", { class: "card restock" },
    h("h2", {}, "À racheter"),
    h("ul", { class: "list" }, restock.map((a) => {
      const main = h("span", { class: "row-main" },
        h("span", { class: "row-title" }, a.target_label),
        h("span", { class: "row-sub" }, restockText(a)));
      // matière jamais achetée : pas de lien (la liste filtrée serait vide)
      if (a.material_id && !a.has_spools) return h("li", {}, h("div", { class: "row" }, main));
      return h("li", {}, h("a", { class: "row",
        href: a.material_id ? `#/bobines?material_id=${a.material_id}` : `#/reference/${a.filament_id}` }, main));
    })));
}

const MAX_COLORS = 10;

/** Une matière : lien vers ses bobines, nombre de neuves, pastilles des couleurs en stock, restant. */
function materialRow(m) {
  const shown = m.colors.slice(0, MAX_COLORS).map((c) => {
    const dot = swatch(c.hex, "dot", c.translucent);
    dot.title = c.translucent ? `${c.name} translucide` : c.name;
    return dot;
  });
  const more = m.colors.length > MAX_COLORS ? h("span", { class: "muted" }, ` +${m.colors.length - MAX_COLORS}`) : null;
  return h("li", {}, h("a", { class: "row", href: `#/bobines?material_id=${m.material_id}` },
    h("span", { class: "row-main" },
      h("span", { class: "row-title" }, m.material),
      h("span", { class: "row-sub" }, m.new_count === 0 ? "aucune neuve"
        : m.new_count === 1 ? "1 neuve" : `${m.new_count} neuves`),
      h("span", { class: "color-dots", "aria-label": `Couleurs : ${m.colors.map((c) => c.name).join(", ")}` },
        ...shown, more)),
    h("span", { class: "num strong" }, kg(m.grams))));
}

function slotCard(slot, nozzle) {
  const s = slot.spool;
  const title = h("div", { class: "slot-loc" }, slot.label);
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
  // une section par AMS déclaré, puis les supports externes (Paramètres > Mon installation)
  const group = (g) => h("section", { class: "slot-group" },
    h("h2", {}, g.title), h("div", { class: "slots" }, g.slots.map((slot) => slotCard(slot, d.mounted_nozzle))));

  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, "Tableau de bord"),
      h("a", { class: "chip", href: "#/buses" },
        d.mounted_nozzle ? `Buse montée : ${d.mounted_nozzle.label}` : "Aucune buse montée")),
    restockCard(d.restock),
    ...d.groups.map(group),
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
        h("p", { class: "big num" }, chf(d.stock_value_cents)),
        h("dl", { class: "stats value-split" },
          h("div", { class: "stat" }, h("dt", {}, "Neuves"), h("dd", { class: "num" }, chf(d.stock_value_new_cents))),
          h("div", { class: "stat" }, h("dt", {}, "Entamées"),
            h("dd", { class: "num" }, chf(d.stock_value_started_cents))))),
      h("section", { class: "card" },
        h("h2", {}, "Stock par matière"),
        d.stock_by_material.length
          ? h("ul", { class: "list" }, d.stock_by_material.map(materialRow))
          : h("p", { class: "muted" }, "Aucune bobine en stock."))));
}
