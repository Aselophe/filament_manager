// Comptabilité : un seul choix de période en haut, puis résumé (avec comparaison), dépenses et consommation par mois
// (ou par année), impressions réussies et ratées, prix moyen au kg, répartition par marque / matière / fournisseur, plus consommées, sorties de
// stock ; exports CSV de la période.
import { barPct, currentRange, pctChange, periodLabel, presetRange, salesByMonth } from "../accounting.js";
import { api } from "../api.js";
import { chf, dateFr, EXIT_LABELS, grams, kg } from "../format.js";
import { explain } from "../explain.js";
import { foldCard } from "../fold-card.js";
import { field, h, select, svg, swatch, toast } from "../ui.js";
import { labelStep, niceScale, pctText, pieSlices, SERIES, seriesValue, tickText } from "../chart.js";
import { currencySymbol } from "../format.js";
import { currentLang, tr } from "../i18n.js";
import { allPrints, failedCount, otherResults, printCount, resultRows, shareText, weight } from "../print-results.js";

const PRESETS = [["month", "Ce mois"], ["year", "Cette année"], ["lastyear", "Année dernière"], ["all", "Tout"]];
const BREAKDOWNS = [["brand", "Marque"], ["material", "Matière"], ["supplier", "Fournisseur"]];
const BY_WORDS = { brand: "par marque", material: "par matière", supplier: "par fournisseur" };
const FEES = [["shipping_cents", "Port"], ["customs_cents", "Douane"], ["taxes_cents", "Taxes"], ["other_cents", "Autres"]];
const EXIT_KIND = { vendue: "Vente", donnee: "Don", jetee: "Perte" };

// Choix conservés le temps de la session (retour depuis une fiche).
const state = { preset: "year", ...presetRange("year"), by: "brand",
  chart: { series: ["buy", "use", "good", "fail"], unit: "chf", material_id: "", brand_id: "", key: null, filters: false } };
const opened = new Set(); // cartes dépliées
let dateInputs = null; // champs Du / Au de la page affichée

/** Choix rapide : dates recalculées sur la date du jour (page ouverte au passage d'un mois ou d'une année). */
function refreshRange() {
  Object.assign(state, currentRange(state));
  if (dateInputs) {
    dateInputs.from.value = state.from;
    dateInputs.to.value = state.to;
  }
}

/** « AAAA-MM-JJ » + n jours (calcul en UTC, sans effet de fuseau). */
function addDays(isoDate, n) {
  const d = new Date(`${isoDate}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/** Paramètres de période pour l'API : `end` exclu, donc le lendemain de la date « Au » saisie. */
function periodQuery() {
  const p = new URLSearchParams();
  if (state.from) p.set("start", state.from);
  if (state.to) p.set("end", addDays(state.to, 1));
  return p;
}

/** Barre horizontale (largeur en %) ; `kind` : spent (dépenses) ou used (consommation). */
function hbar(pct, kind = "spent") {
  return h("span", { class: `hbar ${kind}`, "aria-hidden": "true" },
    h("span", { class: "hbar-fill", style: { width: `${pct}%` } }));
}

/** Carte secondaire : repliée, sauf si elle a été ouverte pendant la visite. */
function folded(key, card) {
  foldCard(card, opened.has(key), (open) => { if (open) opened.add(key); else opened.delete(key); });
  return card;
}

// ---------- Période ----------

function periodCard(onChange) {
  const from = h("input", { type: "date", value: state.from });
  const to = h("input", { type: "date", value: state.to });
  dateInputs = { from, to };
  const buttons = PRESETS.map(([key, label]) => h("button", {
    type: "button", class: "btn small", "aria-pressed": String(state.preset === key),
    onclick: () => {
      Object.assign(state, { preset: key, ...presetRange(key) });
      from.value = state.from;
      to.value = state.to;
      buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(PRESETS[i][0] === key)));
      onChange();
    },
  }, label));
  const typed = () => {
    Object.assign(state, { preset: "custom", from: from.value, to: to.value });
    buttons.forEach((b) => b.setAttribute("aria-pressed", "false"));
    onChange();
  };
  from.addEventListener("change", typed);
  to.addEventListener("change", typed);
  return h("section", { class: "card period" },
    h("div", { class: "actions wrap preset-row", role: "group", "aria-label": "Période" }, buttons),
    h("details", { class: "fold", open: state.preset === "custom" }, h("summary", {}, "Choisir les dates"),
      h("div", { class: "grid-2 period-dates" }, field("Du", from), field("Au (inclus)", to)),
      h("p", { class: "hint" }, "Toute la page suit cette période. Date vide = sans limite.")));
}

// ---------- Résumé ----------

function summaryCard(s) {
  const prev = s.previous;
  const compare = (now, before, fmt) => {
    const pct = pctChange(now, before);
    return pct ? `${fmt(before)} (${pct === "=" ? "identique" : pct})` : fmt(before);
  };
  const stat = (label, value, cls = "") => h("div", { class: "stat" },
    h("dt", {}, label), h("dd", { class: `num ${cls}`.trim() }, value));
  return h("section", { class: "card" },
    h("h2", {}, "Résumé"),
    h("p", { class: "summary-line" }, h("strong", { class: "big num" }, chf(s.spent_cents)), " dépensés"),
    h("p", { class: "summary-line" }, h("strong", { class: "big num" }, chf(s.consumed_cost_cents)), " utilisés",
      h("span", { class: "muted" }, ` (${kg(s.consumed_g)})`)),
    prev ? h("p", { class: "muted compare" }, "Période précédente : ",
      compare(s.spent_cents, prev.spent_cents, chf), " dépensés · ",
      compare(s.consumed_cost_cents, prev.consumed_cost_cents, chf), ` utilisés (${kg(prev.consumed_g)})`) : null,
    h("dl", { class: "stats" },
      stat("Valeur du stock aujourd'hui", chf(s.stock_value_cents)),
      stat("En commande", chf(s.ordered_cents))),
    explain("D'où viennent ces chiffres ?", "Dépensés : prix des bobines achetées et frais des commandes passées dans la période (commandées comprises). "
      + "Utilisés : coût réel du filament consommé pour imprimer ; les bobines vendues, données ou jetées "
      + "n'y sont pas (voir Ventes, dons et pertes)."));
}

// ---------- Graphique ----------

/** Barre au sommet arrondi (4 px), posée sur la ligne de base. */
function barPath(x, w, yTop, yBase) {
  const r = Math.min(4, w / 2, (yBase - yTop));
  return `M${x},${yBase}V${yTop + r}Q${x},${yTop} ${x + r},${yTop}H${x + w - r}Q${x + w},${yTop} ${x + w},${yTop + r}V${yBase}Z`;
}

/** Montant d'une série, avec son unité. */
function valueText(v, unit) {
  return unit === "kg" ? `${Number(v.toFixed(2))} kg` : chf(Math.round(v * 100));
}

/** Mot traduit à l'avance, pour une phrase composée de plusieurs. */
const say = (text) => (currentLang() === "en" ? tr(text) : text);

/** Graphique en barres groupées, dessiné à la largeur réelle de la carte (redessiné si elle change). */
function drawChart(box, d, onPick) {
  const c = state.chart;
  const shown = SERIES.filter((x) => c.series.includes(x.key));
  const width = Math.max(260, box.clientWidth || 340);
  const height = 220;
  const pad = { left: 40, right: 4, top: 10, bottom: 26 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  const n = d.rows.length;
  const values = d.rows.map((r) => shown.map((x) => seriesValue(r, x.key, c.unit)));
  const scale = niceScale(Math.max(0, ...values.flat()));
  const y = (v) => pad.top + plotH - (v / scale.max) * plotH;
  const groupW = plotW / n;
  const gap = groupW < 16 ? 0.5 : 2; // deux ans sur téléphone : les barres restent dans leur mois
  const barW = Math.max(1.5, Math.min(18, (groupW * 0.8 - gap * (shown.length - 1)) / Math.max(1, shown.length)));
  const step = labelStep(n, plotW);
  // mois sur plusieurs années : année courte gardée (« Déc. 25 », « Janv. 26 »)
  const multiYear = d.unit === "month" && d.rows[0].key.slice(0, 4) !== d.rows[n - 1].key.slice(0, 4);
  const parts = [];
  for (const t of scale.ticks) {
    parts.push(svg("line", { class: "grid", x1: pad.left, x2: width - pad.right, y1: y(t), y2: y(t) }),
      svg("text", { class: "tick", x: pad.left - 6, y: y(t) + 4, "text-anchor": "end" }, tickText(t)));
  }
  d.rows.forEach((r, i) => {
    const x0 = pad.left + i * groupW;
    if (r.key === c.key) parts.push(svg("rect", { class: "picked", x: x0, y: pad.top, width: groupW, height: plotH }));
    const inner = shown.length * barW + gap * (shown.length - 1);
    shown.forEach((x, k) => {
      const v = values[i][k];
      if (v <= 0) return;
      const bx = x0 + (groupW - inner) / 2 + k * (barW + gap);
      parts.push(svg("path", { class: `bar s${x.slot}`, d: barPath(bx, barW, y(v), y(0)) }));
    });
    if ((n - 1 - i) % step === 0) { // étiquettes comptées depuis la dernière période (la plus récente)
      parts.push(svg("text", { class: "tick", x: x0 + groupW / 2, y: height - 8, "text-anchor": "middle" },
        periodLabel(r.key, d.unit).replace(/ \d{4}$/, multiYear ? ` ${r.key.slice(2, 4)}` : "")));
    }
    // zone de toucher : toute la colonne, plus large que les barres
    parts.push(svg("rect", { class: "hit", x: x0, y: pad.top, width: groupW, height: plotH + pad.bottom,
      onclick: () => onPick(r.key), onpointerenter: (e) => { if (e.pointerType === "mouse") onPick(r.key); } },
    svg("title", {}, periodLabel(r.key, d.unit))));
  });
  parts.push(svg("line", { class: "axis", x1: pad.left, x2: width - pad.right, y1: y(0), y2: y(0) }));
  box.replaceChildren(svg("svg", { class: "chart", width, height, viewBox: `0 0 ${width} ${height}`,
    role: "img", "aria-label": `${say("Graphique")} ${shown.map((x) => say(x.label)).join(", ")} (${c.unit === "kg" ? "kg" : currencySymbol()})` }, parts));
}

function chartDetail(d) {
  const c = state.chart;
  const r = d.rows.find((x) => x.key === c.key);
  if (!r) return h("p", { class: "muted chart-detail" }, "Touchez une période pour ses chiffres.");
  const shown = SERIES.filter((x) => c.series.includes(x.key));
  const fees = FEES.filter(([k]) => r[k]).map(([k, label]) => [label.toLowerCase(), r[k]]);
  if (!fees.length && r.fees_cents) fees.push(["frais", r.fees_cents]);
  // un morceau de texte par mot : chacun est traduit seul
  const buyParts = c.unit === "chf" && r.total_cents
    ? [" (", ...[["bobines", r.spools_cents], ...fees].flatMap(([word, cents], i) => [i ? ", " : "", word, ` ${chf(cents)}`]), ")"]
    : "";
  return h("div", { class: "chart-detail" },
    h("strong", {}, periodLabel(r.key, d.unit)),
    h("ul", { class: "chart-values" }, shown.map((x) => h("li", {},
      h("span", { class: `key s${x.slot}`, "aria-hidden": "true" }),
      x.label, " : ", h("span", { class: "num strong" }, valueText(seriesValue(r, x.key, c.unit), c.unit)),
      x.key === "buy" ? buyParts : "",
      x.key === "use" && c.unit === "chf" ? ` · ${kg(r.consumed_g)}` : "",
      x.key === "good" && c.unit === "chf" ? ` · ${weight(r.success_g)}` : "",
      x.key === "fail" && c.unit === "chf" ? ` · ${weight(r.failed_g)}` : ""))));
}

function chartTable(d) {
  const c = state.chart;
  return h("details", { class: "fold" }, h("summary", {}, "Voir les chiffres"),
    h("div", { class: "table-scroll", tabindex: "0", role: "group", "aria-label": "Chiffres du graphique" }, h("table", { class: "table" },
      h("thead", {}, h("tr", {}, h("th", {}, d.unit === "year" ? "Année" : "Mois"),
        SERIES.map((x) => h("th", { class: "right" }, x.label)))),
      h("tbody", {}, d.rows.map((r) => h("tr", {}, h("td", {}, periodLabel(r.key, d.unit)),
        SERIES.map((x) => h("td", { class: "num right" }, valueText(seriesValue(r, x.key, c.unit), c.unit)))))),
      h("tfoot", {}, h("tr", {}, h("th", {}, "Total"),
        SERIES.map((x) => h("th", { class: "num right" }, valueText(seriesValue(d.totals, x.key, c.unit), c.unit))))))));
}

/** Carte « Graphique » : séries, unité et filtres règlent l'affichage ; seul un filtre redemande les données. */
function chartCard(d, lists, reload) {
  const card = h("section", { class: "card chart-card" });
  let observer = null;
  const fill = () => {
    observer?.disconnect();
    observer = fillChart(card, d, lists, reload, fill);
  };
  fill();
  card.stop = () => observer?.disconnect(); // carte remplacée : plus de redessin
  return card;
}

/** (Re)remplit la carte du graphique ; renvoie l'observateur de largeur (ou null). */
function fillChart(card, d, lists, reload, redraw) {
  const c = state.chart;
  if (!d.rows.some((r) => r.key === c.key)) {
    const filled = d.rows.filter((r) => SERIES.some((x) => seriesValue(r, x.key, "chf") || seriesValue(r, x.key, "kg")));
    c.key = (filled.at(-1) || d.rows.at(-1) || {}).key ?? null;
  }
  const box = h("div", { class: "chart-box" });
  let detail = chartDetail(d);
  // autre période : seuls le détail et la colonne mise en avant changent (le tableau reste ouvert)
  const pick = (key) => {
    if (key === c.key) return;
    c.key = key;
    const next = chartDetail(d);
    detail.replaceWith(next);
    detail = next;
    drawChart(box, d, pick);
  };
  const toggle = (key) => {
    const on = c.series.includes(key);
    if (on && c.series.length === 1) return; // au moins une série
    c.series = on ? c.series.filter((k) => k !== key) : SERIES.map((x) => x.key).filter((k) => k === key || c.series.includes(k));
    redraw();
  };
  const seriesButtons = h("div", { class: "actions wrap chart-series", role: "group", "aria-label": "Séries" },
    SERIES.map((x) => h("button", { type: "button", class: "btn small", "aria-pressed": String(c.series.includes(x.key)),
      onclick: () => toggle(x.key) }, h("span", { class: `key s${x.slot}`, "aria-hidden": "true" }), x.label)));
  const unitButtons = h("div", { class: "tabs unit-tabs", role: "group", "aria-label": "Unité" },
    [["chf", currencySymbol()], ["kg", "kg"]].map(([u, label]) => h("button", { type: "button", class: "tab",
      "aria-pressed": String(c.unit === u), onclick: () => { if (c.unit !== u) { c.unit = u; redraw(); } } }, label)));
  const filter = (name, list, prop) => {
    const sel = select([["", "Toutes"], ...list.map((x) => [x.id, x.name])], c[prop]);
    sel.addEventListener("change", () => { c[prop] = sel.value; reload(); });
    return field(name, sel);
  };
  const chosen = [lists.materials.find((x) => String(x.id) === c.material_id)?.name,
    lists.brands.find((x) => String(x.id) === c.brand_id)?.name].filter(Boolean);
  card.replaceChildren(
    h("h2", {}, "Graphique"),
    seriesButtons,
    unitButtons,
    h("details", { class: "fold chart-filters", open: c.filters || chosen.length > 0, ontoggle: (e) => { c.filters = e.target.open; } },
      h("summary", {}, "Filtrer (matière, marque)"),
      h("div", { class: "grid-2" }, filter("Matière", lists.materials, "material_id"), filter("Marque", lists.brands, "brand_id"))),
    ...[chosen.length ? h("p", { class: "chart-filter-note muted" }, `Seulement : ${chosen.join(" · ")}`) : null,
      ...(d.rows.length ? [box, detail, chartTable(d)] : [h("p", { class: "muted" }, "Aucune donnée dans la période.")]),
      explain("Que montre ce graphique ?", `${d.unit === "year" ? "Par année" : "Par mois"}. Achats : prix et frais `
        + "(en kg : poids des bobines achetées). Consommation : filament utilisé pour imprimer. "
        + "Réussies et Ratées : filament de ces impressions, au mois de l'impression ; celles avec défauts, "
        + "les tests et celles sans réponse sont seulement dans Consommation. Dons et pertes : au coût de sortie.")].filter(Boolean));
  if (!d.rows.length) return null;
  // dessin une fois la carte dans la page (largeur connue), puis à chaque changement de largeur
  let lastW = 0;
  const observer = new ResizeObserver(() => {
    if (!box.isConnected) { observer.disconnect(); return; }
    if (box.clientWidth && box.clientWidth !== lastW) { lastW = box.clientWidth; drawChart(box, d, pick); }
  });
  observer.observe(box);
  return observer;
}

/** Paramètres de période et filtres du graphique pour /api/stats/periods. */
function chartQuery() {
  const p = periodQuery();
  if (state.chart.material_id) p.set("material_id", state.chart.material_id);
  if (state.chart.brand_id) p.set("brand_id", state.chart.brand_id);
  return p;
}

// ---------- Prix au kg et répartition ----------

/** Choix unique pour « Prix moyen au kg » et « Répartition » (boutons à bascule). */
function byChoice(onBy) {
  return h("div", { class: "tabs", role: "group", "aria-label": "Regrouper par" }, BREAKDOWNS.map(([key, label]) =>
    h("button", { type: "button", class: "tab", "aria-pressed": String(key === state.by),
      onclick: () => { if (key !== state.by) { state.by = key; onBy(); } } }, label)));
}

/** Lien vers les bobines d'une marque ou d'une matière (pas de filtre par fournisseur dans la liste). */
function rowName(r) {
  if (r.id === null || r.id === undefined || state.by === "supplier") return h("span", {}, r.key);
  const q = state.by === "brand" ? `brand_id=${r.id}` : `material_id=${r.id}`;
  return h("a", { href: `#/bobines?${q}&status=@all` }, r.key);
}

function priceCard(rows, onBy) {
  const bought = rows.filter((r) => r.price_per_kg_cents !== null)
    .sort((a, b) => a.price_per_kg_cents - b.price_per_kg_cents);
  const max = Math.max(0, ...bought.map((r) => r.price_per_kg_cents));
  return h("section", { class: "card" },
    h("h2", {}, "Prix moyen au kg"),
    byChoice(onBy),
    bought.length
      ? h("ul", { class: "list bar-list" }, bought.map((r) => h("li", {},
        h("div", { class: "bar-row" },
          h("span", { class: "bar-name" }, rowName(r),
            h("span", { class: "row-sub" }, `${r.spool_count} bobine${r.spool_count > 1 ? "s" : ""} · ${kg(r.bought_g)}`)),
          hbar(barPct(r.price_per_kg_cents, max), "spent"),
          h("span", { class: "num strong" }, `${chf(r.price_per_kg_cents)}/kg`)))))
      : h("p", { class: "muted" }, "Aucun achat dans la période."),
    h("p", { class: "hint" }, "Bobines achetées dans la période : coût réel (prix et frais) divisé par leur poids. "
      + "Du moins cher au plus cher."));
}

function breakdownCard(rows, onBy) {
  const shown = rows.filter((r) => r.spent_cents || r.consumed_g).sort((a, b) => b.spent_cents - a.spent_cents);
  const max = Math.max(0, ...shown.map((r) => r.spent_cents));
  return h("section", { class: "card" },
    h("h2", {}, `Dépenses ${BY_WORDS[state.by]}`),
    byChoice(onBy),
    shown.length
      ? h("ul", { class: "list bar-list" }, shown.map((r) => h("li", {},
        h("div", { class: "bar-row" },
          h("span", { class: "bar-name" }, rowName(r),
            h("span", { class: "row-sub" }, `${chf(r.consumed_cost_cents)} utilisés · ${kg(r.consumed_g)}`)),
          hbar(barPct(r.spent_cents, max), "spent"),
          h("span", { class: "num strong" }, chf(r.spent_cents))))))
      : h("p", { class: "muted" }, "Aucun achat ni consommation dans la période."),
    h("p", { class: "hint" }, "Montant : dépensé dans la période. Touchez une marque ou une matière pour ses bobines."));
}

// ---------- Plus consommées ----------

/** Part du fromage (angles en radians depuis midi, sens horaire). */
function slicePath(cx, cy, r, a0, a1) {
  const p = (a) => [cx + r * Math.sin(a), cy - r * Math.cos(a)];
  const [x0, y0] = p(a0);
  const [x1, y1] = p(a1);
  return `M${cx},${cy}L${x0},${y0}A${r},${r} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${x1},${y1}Z`;
}

function pieSvg(slices) {
  const size = 150;
  const c = size / 2;
  const r = c - 2;
  let a = 0;
  const parts = slices.map((x) => {
    const a1 = a + (x.pct / 100) * 2 * Math.PI;
    const title = svg("title", {}, `${x.label} : ${grams(x.grams)} (${pctText(x.pct)})`);
    const shape = slices.length === 1
      ? svg("circle", { class: `slice s${x.slot}`, cx: c, cy: c, r }, title)
      : svg("path", { class: `slice s${x.slot}`, d: slicePath(c, c, r, a, a1) }, title);
    a = a1;
    return x.id ? svg("a", { href: `#/reference/${x.id}` }, shape) : shape;
  });
  return svg("svg", { class: "pie", width: size, height: size, viewBox: `0 0 ${size} ${size}`, "aria-hidden": "true" }, parts);
}

/** Fromage des références les plus consommées, légende à droite (couleur, nom, grammes, part). */
function topCard(top) {
  const slices = pieSlices(top.filaments);
  return h("section", { class: "card" },
    h("h2", {}, "Les plus utilisés"),
    slices.length
      ? h("div", { class: "pie-wrap" }, pieSvg(slices),
        h("ol", { class: "pie-legend" }, slices.map((x) => h("li", {},
          h("span", { class: `key s${x.slot}`, "aria-hidden": "true" }),
          h("span", { class: "pie-name" },
            x.id ? h("a", { href: `#/reference/${x.id}` }, x.label) : x.label,
            h("span", { class: "row-sub num" }, `${grams(x.grams)} · ${pctText(x.pct)}`))))))
      : h("p", { class: "muted" }, "Aucune consommation dans la période."),
    h("p", { class: "hint" }, "Part de chaque filament dans ce que vous avez utilisé sur la période. "
      + "Touchez un filament pour sa fiche."));
}

// ---------- Résultat des impressions ----------

/** Grammes et part d'un résultat, sous son titre ; un tiret si la bobine n'en a pas. */
const resultCell = (title, x, total) => h("span", { class: "print-figures spool-result num" }, h("span", { class: "visually-hidden" }, title),
  x.count ? [h("strong", {}, weight(x.grams)), h("span", { class: "muted" }, shareText(x.grams, total))] : h("span", { class: "muted" }, "–"));

function printSpoolRow(s) {
  const all = allPrints(s), total = all.grams, count = printCount(all.count);
  return h("li", { class: "row" }, s.color_hex ? swatch(s.color_hex, "dot", s.translucent) : null,
    h("span", { class: "row-main" },
      s.spool_id ? h("a", { class: "row-title", href: `#/bobine/${s.spool_id}` }, `${s.label} (n° ${s.spool_id})`) : h("span", { class: "row-title" }, `${s.label} (supprimée)`),
      h("span", { class: "row-sub" }, s.ratee.count ? `${failedCount(s.ratee.count)} sur ${count}` : s.sans_reponse.count ? count : `${count}, aucune ratée`, ` · ${weight(total)}`,
        otherResults(s).flatMap((text) => [" · ", text]))),
    resultCell("Réussi", s.reussie, total), resultCell("Raté", s.ratee, total));
}

function printsCard(p) {
  const any = allPrints(p).count > 0;
  return h("section", { class: "card print-results" },
    h("h2", {}, "Résultat des impressions"),
    any ? resultRows(p) : h("p", { class: "muted" }, "Aucune impression dans la période."),
    any ? h("details", { class: "fold" }, h("summary", {}, `Détail par bobine (${p.spools.length})`),
      h("div", { class: "row spool-results-head", "aria-hidden": "true" }, h("span", { class: "row-main" }),
        h("span", { class: "spool-result good" }, "Réussi"), h("span", { class: "spool-result bad" }, "Raté")),
      h("ul", { class: "list" }, p.spools.map(printSpoolRow))) : null,
    explain("D'où viennent ces chiffres ?", "Part des grammes retirés pour des impressions. Une impression arrêtée est toujours ratée ; "
      + "choisissez le résultat des autres dans Impressions ou sur la fiche de la bobine."),
    h("a", { class: "text-link", href: "#/impressions" }, "Toutes les impressions"));
}

// ---------- Sorties de stock ----------

function exitsCard(exits, s) {
  const td = (label, value, cls = "") => h("td", { class: cls, "data-label": label }, value);
  const moneyTd = (label, cents) => td(label, cents === null ? "" : chf(cents), "num right");
  return h("section", { class: "card" },
    h("h2", {}, "Ventes, dons et pertes"),
    h("dl", { class: "stats" },
      h("div", { class: "stat" }, h("dt", {}, "Ventes"), h("dd", { class: "num" }, chf(s.sales_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Coût des ventes"), h("dd", { class: "num" }, chf(s.sold_cost_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Bénéfice des ventes"),
        h("dd", { class: `num${s.sales_result_cents < 0 ? " low-text" : ""}` }, chf(s.sales_result_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Dons"), h("dd", { class: "num" }, chf(s.given_cost_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Pertes"), h("dd", { class: "num" }, chf(s.discarded_cost_cents)))),
    s.sales_unknown_count ? h("p", { class: "hint" }, s.sales_unknown_count === 1
      ? "1 vente sans prix d'achat n'est pas comptée dans le bénéfice."
      : `${s.sales_unknown_count} ventes sans prix d'achat ne sont pas comptées dans le bénéfice.`) : null,
    exits.length
      ? h("details", { class: "fold" },
        h("summary", {}, `Voir le détail (${exits.length} bobine${exits.length > 1 ? "s" : ""})`),
        h("table", { class: "table stack-table" },
          h("thead", {}, h("tr", {}, h("th", {}, "Bobine"), h("th", {}, "Date"), h("th", {}, "Sortie"), h("th", {}, "Client"),
            h("th", { class: "right" }, "Poids"), h("th", { class: "right" }, "Coût de sortie"),
            h("th", { class: "right" }, "Prix de vente"), h("th", { class: "right" }, "Bénéfice"))),
          h("tbody", {}, exits.map((x) => h("tr", {},
            td("Bobine", h("a", { href: `#/bobine/${x.spool_id}` }, `${x.label} (n° ${x.spool_id})`)),
            td("Date", dateFr(x.at)),
            td("Sortie", EXIT_KIND[x.type] || EXIT_LABELS[x.type] || x.type),
            td("Client", x.type !== "vendue" ? "—" : x.customer_id
              ? h("a", { href: `#/client/${x.customer_id}`, translate: "no" }, x.customer) : "inconnu"),
            td("Poids", grams(x.grams), "num right"),
            moneyTd("Coût de sortie", x.exit_cost_cents),
            moneyTd("Prix de vente", x.sale_price_cents),
            x.type === "vendue" ? td("Bénéfice", chf(x.result_cents), "num right") : td("Bénéfice", ""))))))
      : h("p", { class: "muted" }, "Aucune sortie de stock dans la période."),
    h("p", { class: "hint" }, "Coût de sortie : restant de la bobine, au coût réel de chaque bobine. "
      + "Dons et pertes sont comptés à ce coût."));
}

/** Ventes par mois de la période choisie (« Tout » : depuis le début) ; rien tant qu'il n'y a pas de vente. */
function salesCard(exits) {
  const rows = salesByMonth(exits);
  if (!rows.length) return null;
  const known = rows.filter((r) => r.result_cents !== null);
  const total = {
    count: rows.reduce((t, r) => t + r.count, 0),
    sales_cents: rows.reduce((t, r) => t + r.sales_cents, 0),
    result_cents: known.length ? known.reduce((t, r) => t + r.result_cents, 0) : null,
  };
  const max = Math.max(...rows.map((r) => r.sales_cents));
  const cells = (r) => [
    h("td", { class: "num right" }, String(r.count)),
    h("td", { class: "num right" }, chf(r.sales_cents)),
    h("td", { class: `num right${r.result_cents < 0 ? " low-text" : ""}` }, r.result_cents === null ? "inconnu" : chf(r.result_cents))];
  return h("section", { class: "card" },
    h("h2", {}, "Ventes par mois"),
    h("table", { class: "table sales-months" },
      h("thead", {}, h("tr", {}, h("th", {}, "Mois"), h("th", { class: "right" }, "Bobines"),
        h("th", { class: "right" }, "Ventes"), h("th", { class: "right" }, "Bénéfice"))),
      h("tbody", {},
        rows.map((r) => h("tr", {},
          h("td", {}, periodLabel(r.key, "month"),
            h("span", { class: "mini-bar", "aria-hidden": "true" }, h("span", { style: `width: ${barPct(r.sales_cents, max)}%` }))),
          cells(r))),
        rows.length > 1 ? h("tr", { class: "total" }, h("td", {}, "Total"), cells(total)) : null)),
    h("p", { class: "hint" }, state.preset === "all" ? "Toutes vos ventes, mois par mois."
      : "Ventes de la période choisie en haut. Touchez « Tout » pour revoir toutes vos ventes."));
}

// ---------- Exports ----------

function exportsCard() {
  const q = periodQuery().toString();
  // interface en anglais : exports en anglais aussi
  const withLang = (href) => (currentLang() === "en" ? `${href}${href.includes("?") ? "&" : "?"}lang=en` : href);
  const link = (href, label) => h("a", { class: "btn", href: withLang(href), download: "" }, label);
  return h("section", { class: "card" },
    h("h2", {}, "Fichiers pour un tableur"),
    h("div", { class: "actions wrap" },
      link("api/export/spools.csv", "Bobines"),
      link("api/export/orders.csv", "Commandes"),
      link(`api/export/exits.csv?${q}`, "Sorties de la période"),
      link(`api/export/periods.csv?${q}`, "Dépenses de la période")),
    h("p", { class: "hint" }, "Fichiers CSV (séparateur point-virgule) pour un tableur. "
      + "Bobines et commandes : tout l'historique."));
}

// ---------- Page ----------

export async function render(root) {
  const body = h("div", {});
  let token = 0;
  let byToken = 0;
  let chartToken = 0;
  const [materials, brands] = await Promise.all([api.get("api/materials"), api.get("api/brands")]);
  const lists = { materials, brands };
  // filtre gardé en session sur une matière ou une marque supprimée depuis : retiré
  if (!materials.some((x) => String(x.id) === state.chart.material_id)) state.chart.material_id = "";
  if (!brands.some((x) => String(x.id) === state.chart.brand_id)) state.chart.brand_id = "";
  // cartes rechargées seules (graphique, prix au kg + répartition) : au niveau de la page, pour qu'un choix
  // fait pendant le rechargement de toute la page ne se perde pas
  let chart = null;
  let price = null;
  let split = null;

  function setChart(next) {
    chart?.stop();
    if (chart?.isConnected) chart.replaceWith(next);
    chart = next;
  }

  async function loadChart() {
    const ct = ++chartToken;
    let d;
    try {
      d = await api.get(`api/stats/periods?${chartQuery()}`);
    } catch (e) {
      if (ct === chartToken) toast(e.message);
      return;
    }
    if (ct === chartToken && chart) setChart(chartCard(d, lists, loadChart));
  }

  function setBreakdown(rows) {
    const p = folded("price", priceCard(rows, loadBreakdown));
    const b = folded("split", breakdownCard(rows, loadBreakdown));
    if (price?.isConnected) price.replaceWith(p);
    if (split?.isConnected) split.replaceWith(b);
    price = p;
    split = b;
  }

  async function loadBreakdown() {
    const bt = ++byToken;
    let rows;
    try {
      rows = await api.get(`api/stats/breakdown?by=${state.by}&${periodQuery()}`);
    } catch (e) {
      if (bt === byToken) toast(e.message);
      return;
    }
    if (bt === byToken && split) setBreakdown(rows);
  }

  async function load() {
    const t = ++token;
    refreshRange();
    const q = periodQuery();
    const chartQ = chartQuery().toString();
    const by = state.by;
    ++chartToken; // les rechargements partiels en cours sont remplacés par celui-ci
    ++byToken;
    let data;
    try {
      data = await Promise.all([
        api.get(`api/stats/summary?${q}`),
        api.get(`api/stats/periods?${chartQ}`),
        api.get(`api/stats/breakdown?by=${by}&${q}`),
        api.get(`api/stats/top?${q}&limit=1000`),
        api.get(`api/stats/exits?${q}`),
        api.get(`api/stats/prints?${q}`),
      ]);
    } catch (e) {
      if (t === token) body.replaceChildren(h("p", { class: "error-box" }, e.message));
      return;
    }
    if (t !== token) return;
    const [summary, periods, breakdown, top, exits, prints] = data;
    chart?.stop();
    chart = chartCard(periods, lists, loadChart);
    price = null;
    split = null;
    setBreakdown(breakdown);
    const sales = salesCard(exits);
    body.replaceChildren(...[
      summaryCard(summary),
      printsCard(prints),
      chart,
      price,
      split,
      folded("top", topCard(top)),
      folded("exits", exitsCard(exits, summary)),
      sales && folded("sales", sales),
      folded("exports", exportsCard())].filter(Boolean));
    // filtre ou regroupement changé pendant le chargement : cette carte seule est redemandée
    if (chartQuery().toString() !== chartQ) loadChart();
    if (state.by !== by) loadBreakdown();
  }
  refreshRange();
  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Comptabilité")),
    periodCard(load),
    body);
  await load();
}
