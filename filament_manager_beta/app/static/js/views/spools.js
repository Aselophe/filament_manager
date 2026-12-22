// Liste des bobines : recherche, filtres (matière, couleur, marque, statut, emplacement), terminées masquées ;
// regroupée marque > matière > couleur, avec le cumul de chaque référence.
import { api } from "../api.js";
import { acceptScanner, scanButton } from "../barcode.js";
import { facetMenus } from "../facet-menus.js";
import { chf, dateFr, EXIT_LABELS, grams, spoolPlace, STATUS_LABELS } from "../format.js";
import { isPrinterLocation, locationLabel, placeFilterOptions } from "../locations.js";
import { cumulText, groupSpools, refCostText } from "../grouping.js";
import { bar, field, h, select, swatch } from "../ui.js";
import { reviewBadges } from "../review.js";
import { warnButton } from "../warnings.js";

// Filtres conservés le temps de la session (retour depuis une fiche).
const NO_FILTERS = { q: "", material_id: "", color: "", brand_id: "", status: "", location: "" };
const filters = { ...NO_FILTERS };
let fromLink = false; // sélection posée par un lien (tableau de bord, comptabilité)

/** Menu « État » : "" = actives : commandées, neuves et entamées (par défaut), « @all » = toutes ; sorties ensemble ou par type. */
const STATE_OPTIONS = [["", "Actives"], ["@all", "Toutes"],
  ["commandee", STATUS_LABELS.commandee], ["neuve", STATUS_LABELS.neuve], ["entamee", STATUS_LABELS.entamee], ["terminee", STATUS_LABELS.terminee],
  ["sortie", "Vendues, données ou jetées"], ...Object.entries(EXIT_LABELS)];

// Groupes ouverts ou fermés, conservés le temps de la session : clé -> ouvert.
const openGroups = new Map();
let expandAllBox = false; // case « Tout déplier », conservée le temps de la session

/** Groupe repliable ; par défaut, marques repliées et niveaux inférieurs dépliés ; tout déplié si `expandAll`. */
function group(key, level, expandAll, summaryContent, content) {
  const defaultOpen = level !== "brand";
  const details = h("details", { class: `group group-${level}`,
    open: expandAll || (openGroups.has(key) ? openGroups.get(key) : defaultOpen) },
  h("summary", {}, summaryContent), content);
  // « toggle » part aussi, en différé, pour l'ouverture à la création (dont « tout déplié ») : seuls les
  // vrais changements d'état, donc ceux de l'utilisateur, sont mémorisés.
  let state = details.open;
  details.addEventListener("toggle", () => {
    if (details.open === state) return;
    state = details.open;
    openGroups.set(key, state);
  });
  return details;
}

const countBadge = (n) => h("span", { class: "group-count", "aria-label": n === 1 ? "1 bobine" : `${n} bobines` }, String(n));

let warningsById = new Map(); // avertissements par référence (cumul), posés par render

function referenceBlock(ref) {
  const name = ref.model || ref.spools[0]?.material; // filament sans modèle : sa matière
  return h("div", { class: "ref-block" },
    h("div", { class: "ref-head" },
      h("a", { class: "ref-title", href: `#/reference/${ref.filament_id}` }, name),
      reviewBadges(ref.spools[0]?.rating, ref.spools[0]?.usage_status),
      warnButton(ref.spools[0]?.label || name, warningsById.get(ref.filament_id)),
      h("span", { class: "ref-cumul" }, cumulText(ref.counts)),
      h("span", { class: "ref-remaining num" }, `${grams(ref.remaining_g)} restants`),
      h("span", { class: "ref-cost num" }, refCostText(ref))),
    h("ul", { class: "list spool-list" }, ref.spools.map(spoolRow)));
}

/** Pastilles des couleurs d'une marque, visibles même groupe replié (8 au plus, puis « +3 »). */
function brandDots(b) {
  const colors = b.materials.flatMap((m) => m.colors);
  const shown = colors.slice(0, 8).map((c) => swatch(c.hex, "dot", c.translucent));
  return h("span", { class: "group-dots", "aria-hidden": "true" }, shown,
    colors.length > 8 ? h("span", { class: "group-more" }, `+${colors.length - 8}`) : null);
}

function groupedList(rows, summaries, expandAll) {
  return groupSpools(rows, summaries).map((b) => {
    const bk = `b:${b.brand}`;
    return group(bk, "brand", expandAll,
      [h("span", { class: "group-title" }, b.brand), brandDots(b), countBadge(b.count)],
      // un niveau de moins : la matière s'affiche en étiquette sur chaque couleur (marque > couleur > référence)
      b.materials.flatMap((m) => {
        const mk = `${bk}|m:${m.material}`;
        return m.colors.map((c) => group(`${mk}|c:${c.key}`, "color", expandAll,
          [swatch(c.hex, "", c.translucent),
            h("span", { class: "group-title" }, c.name || "Sans nom", c.translucent ? " translucide" : ""),
            h("span", { class: "material-tag" }, m.material),
            countBadge(c.count)],
          c.references.map(referenceBlock)));
      }));
  });
}

function spoolRow(s) {
  // coût réel = prix + quote-part des frais de la commande
  const cost = s.price_cents === null ? "sans prix" : chf(s.real_cost_cents);
  const sub = [s.support === "personnel" ? "Recharge" : null, cost]
    .filter(Boolean).join(" · ");
  return h("li", {}, h("a", { class: "row spool-row", href: `#/bobine/${s.id}` },
    h("span", { class: "ring sm", style: `--p: ${Math.max(0, Math.min(100, s.percent || 0))}%` },
      swatch(s.color_hex, "", s.translucent)),
    h("span", { class: "row-main" },
      // marque, modèle, matière et couleur sont déjà dans les titres au-dessus : dits seulement aux lecteurs d'écran
      h("span", { class: "visually-hidden" }, s.label),
      h("span", { class: "row-title" }, `n° ${s.id} · ${STATUS_LABELS[s.status] || s.status}`),
      h("span", { class: "row-sub" }, sub),
      h("span", { class: "row-remaining" }, bar(s.percent),
        h("span", { class: "num" }, `${s.percent} %`),
        h("span", { class: "num muted" }, grams(s.remaining_g)))),
    placeBadge(s)));
}

function placeBadge(s) {
  const place = spoolPlace(s, locationLabel);
  const cls = place.out ? " out" : isPrinterLocation(s.location) ? "" : " stock";
  // vendue : bulle étroite sur trois lignes, « Vendue », la date, puis le nom du client
  if (s.status === "sortie" && s.exit_type === "vendue") {
    return h("span", { class: "loc-badge out sold" }, EXIT_LABELS.vendue,
      s.exit_at ? h("span", { class: "sold-at" }, dateFr(s.exit_at)) : null,
      s.sale_customer_name ? h("span", { class: "buyer", translate: "no" }, s.sale_customer_name) : null);
  }
  return h("span", { class: `loc-badge${cls}` }, place.text);
}

export async function render(root, _params, query = {}) {
  // liens du tableau de bord (#/bobines?material_id=…[&color=…]) et de la comptabilité (?brand_id=… ou
  // ?material_id=…&status=@all) : cette sélection seule, autres choix effacés ; elle s'efface en revenant
  // ensuite sur #/bobines sans lien (menu Bobines)
  if (query.material_id || query.brand_id) {
    Object.assign(filters, NO_FILTERS, { brand_id: query.brand_id || "",
      material_id: query.material_id || "", color: query.color || "", status: query.status || "" });
    fromLink = true;
  } else if (fromLink) {
    Object.assign(filters, NO_FILTERS);
    fromLink = false;
  }
  const [materials, brands, summaries] = await Promise.all(
    [api.get("api/materials"), api.get("api/brands"), api.get("api/filaments/summary")]);
  // menus Marque / Matière / Couleur : seulement les références dont on a (ou a eu) des bobines
  warningsById = new Map(summaries.map((r) => [r.filament_id, r.warnings]));
  const owned = summaries.filter((r) => Object.values(r.counts).some((n) => n > 0));

  const list = h("div", { class: "spool-groups" });
  const count = h("p", { class: "muted count" });
  let token = 0;

  async function refresh() {
    const t = ++token;
    const p = new URLSearchParams();
    for (const k of ["q", "material_id", "brand_id", "status", "location"]) if (filters[k]) p.set(k, filters[k]);
    // recherche dans « Actives » : les terminées et sorties trouvées sont signalées sous la liste
    const alsoOut = Boolean(filters.q.trim()) && !filters.status && !filters.location;
    if (alsoOut) p.set("status", "@all");
    let rows;
    try {
      rows = await api.get(`api/spools?${p}`);
    } catch (e) {
      if (t === token) list.replaceChildren(h("p", { class: "error-box" }, e.message));
      return;
    }
    if (t !== token) return;
    if (filters.color) {
      const ids = new Set(summaries.filter((f) => f.color_name === filters.color).map((f) => f.filament_id));
      rows = rows.filter((s) => ids.has(s.filament_id));
    }
    const isOut = (s) => s.status === "terminee" || s.status === "sortie";
    const hidden = alsoOut ? rows.filter(isOut).length : 0;
    if (hidden) rows = rows.filter((s) => !isOut(s));
    count.textContent = rows.length === 1 ? "1 bobine" : `${rows.length} bobines`;
    const expandAll = expandAllBox || Boolean(filters.q.trim()) || ["material_id", "color", "brand_id", "status", "location"]
      .some((k) => filters[k]);
    list.replaceChildren(...(rows.length ? groupedList(rows, summaries, expandAll)
      : [h("p", { class: "muted empty-list" }, owned.length ? "Aucune bobine ne correspond." : "Aucune bobine pour l'instant."),
        // un lieu ne contient que des bobines présentes : terminées et sorties n'y sont plus
        filters.location && filters.status && !["", "neuve", "entamee", "commandee"].includes(filters.status)
          ? h("p", { class: "hint" }, "Les bobines terminées ou sorties du stock ne sont plus dans un lieu : choisissez « Tous » dans Lieu.")
          : null].filter(Boolean)));
    if (hidden) list.append(h("button", { type: "button", class: "btn", onclick: () => {
      stateSel.value = "@all";
      stateSel.dispatchEvent(new Event("change"));
    } }, hidden === 1 ? "Afficher 1 bobine terminée ou sortie du stock"
      : `Afficher ${hidden} bobines terminées ou sorties du stock`));
  }

  // recherche : la liste est recalculée 250 ms après la dernière touche, pas à chaque lettre
  let typing = null;
  const bind = (key, el, prop = "value") => {
    el.addEventListener(el.type === "search" ? "input" : "change", () => {
      filters[key] = el[prop];
      if (el.type !== "search") markFilters();
      clearTimeout(typing);
      if (el.type === "search") typing = setTimeout(refresh, 250);
      else refresh();
    });
    return el;
  };

  // Entrée sur un code-barres (douchette USB) ouvre la référence correspondante.
  const search = acceptScanner(bind("q", h("input", { type: "search", placeholder: "Rechercher (marque, couleur, note…)",
    value: filters.q, "aria-label": "Rechercher" })));
  const expandBox = h("input", { type: "checkbox", checked: expandAllBox, onchange: () => {
    expandAllBox = expandBox.checked;
    if (!expandAllBox) openGroups.clear(); // retour à l'affichage habituel
    refresh();
  } });
  // Filtres toujours visibles (choix du projet : pas de menu « Filtres » à ouvrir).
  const markFilters = () => {};
  const filtersFold = (content) => h("div", { class: "filters-body" }, content);
  const stateSel = bind("status", select(STATE_OPTIONS, filters.status));
  const places = placeFilterOptions();
  if (!places.some(([v]) => v === filters.location)) filters.location = ""; // emplacement retiré depuis

  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, "Bobines"),
      h("div", { class: "head-actions" },
        scanButton(),
        h("a", { class: "btn primary", href: "#/bobine/nouvelle" }, "Nouvelle bobine"))),
    h("div", { class: "searchbar" }, search),
    filtersFold([
      facetMenus(owned, filters, { brands, materials }, () => { markFilters(); refresh(); }),
      h("div", { class: "facet-grid two" },
        field("État", stateSel),
        field("Lieu", bind("location", select(places, filters.location)))),
      h("div", { class: "list-tools" },
        h("label", { class: "check" }, expandBox, "Tout déplier"),
        h("a", { class: "btn small", href: "#/etiquettes" }, "Étiquettes"))]),
    count,
    list);
  await refresh();
}
