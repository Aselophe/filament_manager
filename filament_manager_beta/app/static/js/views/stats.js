// Comptabilité et statistiques : dépenses par mois d'une année, puis, sur une période, résumé,
// répartition par marque / matière / fournisseur, classements, sorties de stock ; exports CSV.
import { api } from "../api.js";
import { chf, dateFr, EXIT_LABELS, grams } from "../format.js";
import { field, h, select } from "../ui.js";

const MONTHS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre",
  "Novembre", "Décembre"];
// [champ de l'API, libellé, classe de la cellule]
const SPENDING_COLS = [
  ["spools_cents", "Bobines", "spools"],
  ["shipping_cents", "Port", "shipping"],
  ["customs_cents", "Douane", "customs"],
  ["taxes_cents", "Taxes", "taxes"],
  ["other_cents", "Autres", "other"],
  ["total_cents", "Total", "total"],
];
const BREAKDOWNS = [["brand", "Marque"], ["material", "Matière"], ["supplier", "Fournisseur"]];
const EXIT_KIND = { vendue: "Vente", donnee: "Don", jetee: "Perte" };

// Choix conservés le temps de la session (retour depuis une fiche).
const thisYear = new Date().getFullYear();
const state = { year: thisYear, from: `${thisYear}-01-01`, to: `${thisYear}-12-31`, by: "brand" };

/** « AAAA-MM-JJ » + n jours (calcul en UTC, sans effet de fuseau). */
function addDays(iso, n) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/** Paramètres de période pour l'API : `end` exclu, donc le lendemain de la date « au » saisie. */
function periodQuery() {
  const p = new URLSearchParams();
  if (state.from) p.set("start", state.from);
  if (state.to) p.set("end", addDays(state.to, 1));
  return p;
}

function money(cents, cls = "") {
  return h("td", { class: `num right ${cls}${cents === 0 ? " muted" : ""}`.trim() }, chf(cents));
}

/** Tableau qui défile horizontalement sur téléphone. */
function scrollTable(table) {
  return h("div", { class: "table-scroll" }, table);
}

// ---------- Dépenses par mois ----------

function spendingTable(d) {
  return scrollTable(h("table", { class: "table spending" },
    h("thead", {}, h("tr", {}, h("th", {}, "Mois"), SPENDING_COLS.map(([, label]) => h("th", { class: "right" }, label)))),
    h("tbody", {},
      d.months.map((m, i) => h("tr", { "data-month": m.month },
        h("td", {}, MONTHS[i]),
        SPENDING_COLS.map(([k, , cls]) => money(m[k], cls)))),
      h("tr", { class: "total" }, h("td", {}, `Total ${d.year}`),
        SPENDING_COLS.map(([k, , cls]) => money(d.totals[k], cls))))));
}

function spendingCard() {
  const body = h("div", {}, h("p", { class: "muted" }, "Chargement…"));
  const csv = h("a", { class: "btn small", download: "" }, "Exporter en CSV");
  const years = [];
  for (let y = thisYear + 1; y >= thisYear - 10; y--) years.push([y, String(y)]);
  if (!years.some(([y]) => y === state.year)) years.push([state.year, String(state.year)]);
  const yearSel = select(years, state.year, { id: "annee-depenses" });
  let token = 0;

  async function load() {
    const t = ++token;
    csv.href = `api/export/spending.csv?year=${state.year}`;
    try {
      const d = await api.get(`api/stats/spending?year=${state.year}`);
      if (t === token) body.replaceChildren(spendingTable(d));
    } catch (e) {
      if (t === token) body.replaceChildren(h("p", { class: "error-box" }, e.message));
    }
  }
  yearSel.addEventListener("change", () => { state.year = Number(yearSel.value); load(); });

  const el = h("section", { class: "card" },
    h("div", { class: "card-head" }, h("h2", {}, "Dépenses par mois"), csv),
    h("div", { class: "inline-field" }, field("Année", yearSel)),
    body,
    h("p", { class: "hint" }, "Prix des bobines au mois de leur date d'achat ; frais au mois de la date de commande."));
  return { el, load };
}

// ---------- Période ----------

function periodControls(onChange) {
  const from = h("input", { type: "date", value: state.from });
  const to = h("input", { type: "date", value: state.to });
  const apply = () => {
    state.from = from.value;
    state.to = to.value;
    onChange();
  };
  from.addEventListener("change", apply);
  to.addEventListener("change", apply);
  const preset = (label, a, b) => h("button", { type: "button", class: "btn small", onclick: () => {
    from.value = a;
    to.value = b;
    apply();
  } }, label);
  const now = new Date();
  const p = (n) => String(n).padStart(2, "0");
  const monthStart = `${now.getFullYear()}-${p(now.getMonth() + 1)}-01`;
  const nextMonth = now.getMonth() === 11 ? `${now.getFullYear() + 1}-01-01` : `${now.getFullYear()}-${p(now.getMonth() + 2)}-01`;
  return h("section", { class: "card period" },
    h("h2", {}, "Période"),
    h("div", { class: "grid-2 period-dates" }, field("Du", from), field("Au (inclus)", to)),
    h("div", { class: "actions wrap" },
      preset("Ce mois", monthStart, addDays(nextMonth, -1)),
      preset("Cette année", `${thisYear}-01-01`, `${thisYear}-12-31`),
      preset("Année dernière", `${thisYear - 1}-01-01`, `${thisYear - 1}-12-31`),
      preset("Tout", "", "")),
    h("p", { class: "hint" }, "Date vide = sans limite."));
}

function summaryCard(s) {
  const item = (label, value, cls = "") => h("div", { class: "stat" },
    h("dt", {}, label), h("dd", { class: `num ${cls}`.trim() }, value));
  return h("section", { class: "card" },
    h("h2", {}, "Résumé de la période"),
    h("dl", { class: "stats" },
      item("Dépensé", chf(s.spent_cents)),
      item("Consommé", grams(s.consumed_g)),
      item("Coût consommé", chf(s.consumed_cost_cents)),
      item("Valeur du stock (aujourd'hui)", chf(s.stock_value_cents))),
    h("p", { class: "hint" }, "Dépensé : coût réel (prix et quote-part des frais) des bobines achetées dans la période. "
      + "Coût consommé : au coût réel de chaque bobine utilisée, hors sorties de stock."));
}

function breakdownCard(rows, summary, onBy) {
  const tabs = h("div", { class: "tabs", role: "tablist" }, BREAKDOWNS.map(([key, label]) =>
    h("button", { type: "button", class: "tab", role: "tab", "aria-selected": String(key === state.by),
      onclick: () => { if (key !== state.by) { state.by = key; onBy(); } } }, label)));
  const label = BREAKDOWNS.find(([k]) => k === state.by)[1];
  const content = rows.length
    ? [scrollTable(h("table", { class: "table" },
      h("thead", {}, h("tr", {}, h("th", {}, label), h("th", { class: "right" }, "Dépensé"),
        h("th", { class: "right" }, "Consommé"), h("th", { class: "right" }, "Coût consommé"))),
      h("tbody", {},
        rows.map((r) => h("tr", {}, h("td", {}, r.key), money(r.spent_cents),
          h("td", { class: "num right" }, grams(r.consumed_g)), money(r.consumed_cost_cents))),
        h("tr", { class: "total" }, h("td", {}, "Total"),
          money(rows.reduce((a, r) => a + r.spent_cents, 0)),
          h("td", { class: "num right" }, grams(rows.reduce((a, r) => a + r.consumed_g, 0))),
          money(summary.consumed_cost_cents))))),
    h("p", { class: "hint" }, "Les lignes sont arrondies au centime ; leur somme peut différer du total de quelques centimes.")]
    : [h("p", { class: "muted" }, "Aucun achat ni consommation dans la période.")];
  return h("section", { class: "card" }, h("h2", {}, "Répartition"), tabs, content);
}

function topCard(top) {
  const ranking = (title, items, href) => h("div", {},
    h("h3", {}, title),
    items.length
      ? h("ol", { class: "ranking" }, items.map((x) => h("li", {},
        h("a", { href: href(x) }, x.label), " ", h("span", { class: "num strong" }, grams(x.consumed_g)))))
      : h("p", { class: "muted" }, "Aucune consommation dans la période."));
  return h("section", { class: "card" },
    h("h2", {}, "Les plus consommées"),
    h("div", { class: "grid-2" },
      ranking("Références", top.filaments, (x) => `#/reference/${x.filament_id}`),
      ranking("Bobines", top.spools.map((x) => ({ ...x, label: `${x.label} (n° ${x.spool_id})` })),
        (x) => `#/bobine/${x.spool_id}`)));
}

function exitsCard(exits, s) {
  const td = (label, value, cls = "") => h("td", { class: cls, "data-label": label }, value);
  const moneyTd = (label, cents) => td(label, cents === null ? "" : chf(cents), "num right");
  return h("section", { class: "card" },
    h("h2", {}, "Sorties de stock"),
    h("dl", { class: "stats" },
      h("div", { class: "stat" }, h("dt", {}, "Ventes"), h("dd", { class: "num" }, chf(s.sales_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Coût des ventes"), h("dd", { class: "num" }, chf(s.sold_cost_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Résultat des ventes"),
        h("dd", { class: `num${s.sales_result_cents < 0 ? " low-text" : ""}` }, chf(s.sales_result_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Dons"), h("dd", { class: "num" }, chf(s.given_cost_cents))),
      h("div", { class: "stat" }, h("dt", {}, "Pertes"), h("dd", { class: "num" }, chf(s.discarded_cost_cents)))),
    exits.length
      ? h("details", { class: "fold" },
        h("summary", {}, `Voir le détail (${exits.length} bobine${exits.length > 1 ? "s" : ""})`),
        h("table", { class: "table stack-table" },
        h("thead", {}, h("tr", {}, h("th", {}, "Bobine"), h("th", {}, "Date"), h("th", {}, "Sortie"),
          h("th", { class: "right" }, "Poids"), h("th", { class: "right" }, "Coût de sortie"),
          h("th", { class: "right" }, "Prix de vente"), h("th", { class: "right" }, "Résultat"))),
        h("tbody", {}, exits.map((x) => h("tr", {},
          td("Bobine", h("a", { href: `#/bobine/${x.spool_id}` }, `${x.label} (n° ${x.spool_id})`)),
          td("Date", dateFr(x.at)),
          td("Sortie", EXIT_KIND[x.type] || EXIT_LABELS[x.type] || x.type),
          td("Poids", grams(x.grams), "num right"),
          moneyTd("Coût de sortie", x.exit_cost_cents),
          moneyTd("Prix de vente", x.sale_price_cents),
          moneyTd("Résultat", x.result_cents))))))
      : h("p", { class: "muted" }, "Aucune sortie de stock dans la période."),
    h("p", { class: "hint" }, "Coût de sortie : restant de la bobine, au coût réel de chaque bobine. Dons et pertes sont comptés à ce coût."));
}

// ---------- Page ----------

export async function render(root) {
  const spending = spendingCard();
  const periodBody = h("div", {});
  let token = 0;

  async function loadPeriod() {
    const t = ++token;
    const q = periodQuery();
    let data;
    try {
      data = await Promise.all([
        api.get(`api/stats/summary?${q}`),
        api.get(`api/stats/breakdown?by=${state.by}&${q}`),
        api.get(`api/stats/top?${q}&limit=10`),
        api.get(`api/stats/exits?${q}`),
      ]);
    } catch (e) {
      if (t === token) periodBody.replaceChildren(h("p", { class: "error-box" }, e.message));
      return;
    }
    if (t !== token) return;
    const [summary, breakdown, top, exits] = data;
    periodBody.replaceChildren(
      summaryCard(summary),
      breakdownCard(breakdown, summary, loadPeriod),
      topCard(top),
      exitsCard(exits, summary));
  }

  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Comptabilité et statistiques")),
    spending.el,
    periodControls(loadPeriod),
    periodBody,
    h("section", { class: "card" },
      h("h2", {}, "Exports"),
      h("div", { class: "actions wrap" },
        h("a", { class: "btn", href: "api/export/spools.csv", download: "" }, "Bobines (CSV)")),
      h("p", { class: "hint" }, "Fichiers CSV (séparateur point-virgule) pour un tableur. "
        + "Les dépenses par mois s'exportent depuis leur tableau.")));
  await Promise.all([spending.load(), loadPeriod()]);
}
