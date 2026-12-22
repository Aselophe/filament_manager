// Étiquettes : choix des bobines, puis planche A4 (PDF) à imprimer et découper.
import { api } from "../api.js";
import { locationLabel } from "../locations.js";
import { STATUS_LABELS } from "../format.js";
import { backLink, h, setText, swatch } from "../ui.js";

const PER_PAGE = 24; // comme services/labels.py
const MAX = 240; // comme routers/labels.py

export async function render(root, _params, query = {}) {
  const spools = (await api.get("api/spools")).sort((a, b) => b.id - a.id); // récentes d'abord
  const chosen = new Set((query.ids || "").split(",").map(Number).filter((id) => spools.some((s) => s.id === id)));
  const boxes = new Map();
  const summary = h("p", { class: "muted", role: "status" });
  const link = h("a", { class: "btn primary", download: "" }, "Enregistrer la planche (PDF)");

  function refresh() {
    const n = chosen.size;
    const pages = Math.ceil(n / PER_PAGE);
    setText(summary, !n ? "Cochez les bobines à étiqueter."
      : n > MAX ? `${MAX} étiquettes au maximum à la fois`
        : `${n === 1 ? "1 étiquette" : `${n} étiquettes`} · ${pages === 1 ? "1 page A4" : `${pages} pages A4`}`);
    const ok = n > 0 && n <= MAX;
    link.classList.toggle("disabled", !ok);
    link.setAttribute("aria-disabled", String(!ok));
    if (ok) link.href = `api/labels.pdf?ids=${spools.filter((s) => chosen.has(s.id)).map((s) => s.id).join(",")}`;
    else link.removeAttribute("href");
  }
  function setAll(on) {
    for (const [id, box] of boxes) {
      box.checked = on;
      if (on) chosen.add(id); else chosen.delete(id);
    }
    refresh();
  }
  const row = (s) => {
    const box = h("input", { type: "checkbox", checked: chosen.has(s.id), onchange: () => {
      if (box.checked) chosen.add(s.id); else chosen.delete(s.id);
      refresh();
    } });
    boxes.set(s.id, box);
    return h("li", {}, h("label", { class: "row label-row" }, box, swatch(s.color_hex, "", s.translucent),
      h("span", { class: "row-main" },
        h("span", { class: "row-title" }, s.label),
        h("span", { class: "row-sub" }, [`n° ${s.id}`, STATUS_LABELS[s.status] || s.status, s.status === "commandee" ? null : locationLabel(s.location)].filter(Boolean).join(" · ")))));
  };

  root.append(
    backLink("#/bobines", "Bobines"),
    h("div", { class: "page-head" }, h("h1", {}, "Étiquettes")));
  if (!spools.length) {
    root.append(h("section", { class: "card" }, h("p", { class: "muted" }, "Aucune bobine pour l'instant.")));
    return;
  }
  root.append(
    h("section", { class: "card" },
      h("p", { class: "hint" }, "Chaque étiquette porte un code QR : « Scanner » ouvre directement la fiche de la bobine. "
        + "Imprimez la planche en taille réelle (100 %), puis découpez : 24 étiquettes de 50 × 30 mm par page A4."),
      summary,
      h("div", { class: "actions wrap" }, link)),
    h("section", { class: "card" },
      h("div", { class: "actions wrap" },
        h("button", { type: "button", class: "btn small", onclick: () => setAll(true) }, "Tout cocher"),
        h("button", { type: "button", class: "btn small", onclick: () => setAll(false) }, "Tout décocher")),
      h("ul", { class: "list label-list" }, spools.map(row))));
  refresh();
}
