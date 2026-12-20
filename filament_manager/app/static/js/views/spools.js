// Liste des bobines : recherche, filtres (matière, couleur, marque, statut, emplacement), terminées masquées.
import { api } from "../api.js";
import { acceptScanner, scanButton } from "../barcode.js";
import { grams, LOCATIONS, locationLabel, STATUS_LABELS } from "../format.js";
import { bar, field, h, select, swatch } from "../ui.js";

// Filtres conservés le temps de la session (retour depuis une fiche).
const filters = { q: "", material_id: "", color: "", brand_id: "", status: "", location: "", include_finished: false };

function spoolRow(s) {
  const sub = [STATUS_LABELS[s.status] || s.status, `n° ${s.id}`].join(" · ");
  return h("li", {}, h("a", { class: "row spool-row", href: `#/bobine/${s.id}` },
    swatch(s.color_hex, "", s.translucent),
    h("span", { class: "row-main" },
      h("span", { class: "row-title" }, s.label),
      h("span", { class: "row-sub" }, sub),
      h("span", { class: "row-remaining" }, bar(s.percent, s.low),
        h("span", { class: "num" }, `${s.percent} %`),
        h("span", { class: `num${s.low ? " low-text" : " muted"}` }, grams(s.remaining_g)))),
    h("span", { class: `loc-badge${s.location === "STOCK" ? " stock" : ""}` }, locationLabel(s.location))));
}

export async function render(root) {
  const [materials, brands, filaments] = await Promise.all(
    [api.get("api/materials"), api.get("api/brands"), api.get("api/filaments")]);
  const colors = [...new Set(filaments.map((f) => f.color_name))].sort((a, b) => a.localeCompare(b, "fr"));
  if (filters.color && !colors.includes(filters.color)) filters.color = "";

  const list = h("ul", { class: "list spool-list" });
  const count = h("p", { class: "muted count" });
  let token = 0;

  async function refresh() {
    const t = ++token;
    const p = new URLSearchParams();
    for (const k of ["q", "material_id", "brand_id", "status", "location"]) if (filters[k]) p.set(k, filters[k]);
    if (filters.include_finished) p.set("include_finished", "1");
    let rows;
    try {
      rows = await api.get(`api/spools?${p}`);
    } catch (e) {
      if (t === token) list.replaceChildren(h("li", { class: "error-box" }, e.message));
      return;
    }
    if (t !== token) return;
    if (filters.color) {
      const ids = new Set(filaments.filter((f) => f.color_name === filters.color).map((f) => f.id));
      rows = rows.filter((s) => ids.has(s.filament_id));
    }
    count.textContent = rows.length === 1 ? "1 bobine" : `${rows.length} bobines`;
    list.replaceChildren(...(rows.length ? rows.map(spoolRow)
      : [h("li", { class: "muted empty-list" }, "Aucune bobine ne correspond.")]));
  }

  const bind = (key, el, prop = "value") => {
    el.addEventListener(el.type === "search" ? "input" : "change", () => {
      filters[key] = el[prop];
      if (key === "status") finished.disabled = Boolean(el.value);
      refresh();
    });
    return el;
  };

  // Entrée sur un code-barres (douchette USB) ouvre la référence correspondante.
  const search = acceptScanner(bind("q", h("input", { type: "search", placeholder: "Rechercher (marque, couleur, note…)",
    value: filters.q, "aria-label": "Rechercher" })));
  const finished = h("input", { type: "checkbox", checked: filters.include_finished, disabled: Boolean(filters.status) });
  bind("include_finished", finished, "checked");
  const activeCount = ["material_id", "color", "brand_id", "status", "location"].filter((k) => filters[k]).length;

  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, "Bobines"),
      h("div", { class: "head-actions" },
        scanButton(),
        h("a", { class: "btn primary", href: "#/bobine/nouvelle" }, "Nouvelle bobine"))),
    h("div", { class: "searchbar" }, search),
    h("details", { class: "filters", open: activeCount > 0 },
      h("summary", {}, activeCount ? `Filtres (${activeCount})` : "Filtres"),
      h("div", { class: "filter-grid" },
        field("Matière", bind("material_id", select([["", "Toutes"], ...materials.map((m) => [m.id, m.name])], filters.material_id))),
        field("Couleur", bind("color", select([["", "Toutes"], ...colors.map((c) => [c, c])], filters.color))),
        field("Marque", bind("brand_id", select([["", "Toutes"], ...brands.map((b) => [b.id, b.name])], filters.brand_id))),
        field("Statut", bind("status", select([["", "Neuves et entamées"],
          ...Object.entries(STATUS_LABELS)], filters.status))),
        field("Emplacement", bind("location", select([["", "Tous"], ...LOCATIONS.map((l) => [l, locationLabel(l)])], filters.location))))),
    h("label", { class: "check" }, finished, "Afficher les bobines terminées et sorties du stock"),
    count,
    list);
  await refresh();
}
