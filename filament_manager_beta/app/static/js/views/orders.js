// Commandes : simple liste, regroupée quand elle s'allonge (année, fournisseur, mois ; réglable dans Paramètres), fiche (frais, bobines avec quote-part, coût réel,
// coût au kg ; « Ajouter une bobine à cette commande »), création, modification, suppression.
import { api } from "../api.js";
import { amountInput, chf, dateFr, todayInput } from "../format.js";
import { isPrinterLocation, locationLabel, locationOptions } from "../locations.js";
import { groupOrders, SIMPLE_UP_TO } from "../orders-grouping.js";
import { stateLabel, stateSummary } from "../spool-state.js";
import { toReceive } from "../order-receipt.js";
import { parseAmountToCents } from "../parse.js";
import { attempt, backLink, confirmBox, field, foldGroup, go, h, modal, numberInput, readNumber, select, toast } from "../ui.js";
import { emptyState } from "../icons.js";
import { currencySymbol } from "../format.js";
import { contactLinks } from "../contact.js";
import { selectWithAdd } from "../quick-create.js";

export async function render(root, [id]) {
  if (id === undefined) await renderList(root);
  else if (id === "nouvelle") await renderNew(root);
  else await renderOrder(root, Number(id));
}

const FEES = [
  ["shipping_cents", "Frais de port"],
  ["customs_cents", "Frais de douane"],
  ["taxes_cents", "Taxes"],
  ["other_cents", "Autres frais"],
];

function orderTitle(o) {
  return `Commande du ${dateFr(o.order_date)}`;
}

// ---------- Liste ----------

// Commandes pas (entièrement) livrées : id -> état de réception (voir order-receipt.js).
let receipts = new Map();

function receiptPill(st) {
  return h("span", { class: `receipt-pill ${st.kind}` }, st.text);
}

/** Carte « À recevoir » en haut de la liste : visible même si l'année de la commande est repliée. */
function toReceiveCard(due) {
  return h("section", { class: "card to-receive" },
    h("h2", {}, `À recevoir (${due.length})`),
    h("ul", { class: "list" }, due.map(({ order: o, state: st }) => h("li", {},
      h("a", { class: "row", href: `#/commande/${o.id}` },
        h("span", { class: "row-main" },
          h("span", { class: "row-title" }, `${dateFr(o.order_date)} — ${o.supplier || "Sans fournisseur"}`),
          h("span", { class: "row-sub" }, `${st.received} sur ${st.total} reçue${st.received > 1 ? "s" : ""}`)),
        receiptPill(st))))),
    h("p", { class: "hint" }, "Ouvrez la commande pour ranger ses bobines (« Tout recevoir » ou « Reçue → ranger… »), "
      + "ou passez par l'encadré « En commande » de l'accueil."));
}

// Groupes ouverts ou fermés, conservés le temps de la session : clé -> ouvert.
const openGroups = new Map();
let expandAll = false; // case « Tout déplier », conservée le temps de la session

/** Groupe repliable ; par défaut seule l'année en cours est ouverte. */
function orderGroup(key, level, defaultOpen, node, content) {
  const n = node.count;
  return foldGroup(openGroups, key, level, { expandAll, defaultOpen }, [
    h("span", { class: "group-title" }, node.title),
    h("span", { class: "group-total num" }, `${n} commande${n > 1 ? "s" : ""} · ${chf(node.total_cents)}`)], content);
}

function orderRow(o) {
  const sub = [o.order_number ? `n° ${o.order_number}` : null,
    o.spool_count === 1 ? "1 bobine" : `${o.spool_count} bobines`,
    o.consumed ? "consommée" : null].filter(Boolean).join(" · ");
  const st = receipts.get(o.id);
  return h("li", {}, h("a", { class: `row${o.consumed ? " consumed" : ""}${st ? ` due ${st.kind}` : ""}`,
    href: `#/commande/${o.id}` },
    h("span", { class: "row-main" },
      h("span", { class: "row-title" }, `${dateFr(o.order_date)} — ${o.supplier || "Sans fournisseur"}`),
      h("span", { class: "row-sub" }, sub, st ? receiptPill(st) : null)),
    h("span", { class: "num strong" }, chf(o.total_cents))));
}

function hasDue(node) {
  return node.children ? node.children.some(hasDue) : node.orders.some((o) => receipts.has(o.id));
}

function renderTree(nodes, parentKey = "", depth = 0) {
  const LEVELS = ["year", "second", "third"];
  const thisYear = String(new Date().getFullYear());
  return nodes.map((node) => {
    if (node.flat) return h("ul", { class: "list spool-list" }, node.orders.map(orderRow));
    const key = `${parentKey}|${node.key}`;
    const content = node.children
      ? h("div", { class: "group-body" }, ...renderTree(node.children, key, depth + 1))
      : h("ul", { class: "list spool-list" }, node.orders.map(orderRow));
    // ouverts par défaut : l'année en cours, et tout groupe qui contient une commande à recevoir
    return orderGroup(key, LEVELS[depth], (depth === 0 && node.key === thisYear) || hasDue(node), node, content);
  });
}

async function renderList(root) {
  // toutes les bobines (terminées et sorties comprises) : total des prix et commandes consommées
  const [orders, spools, settings] = await Promise.all(
    [api.get("api/orders"), api.get("api/spools?status=@all"), api.get("api/settings")]);
  const tree = groupOrders(orders, spools,
    { grouping: settings.orders_grouping, consumed: settings.consumed_orders, simpleUpTo: SIMPLE_UP_TO });
  const due = toReceive(orders, spools);
  receipts = new Map(due.map((x) => [x.order.id, x.state]));
  const groups = h("div", { class: "spool-groups" }, ...renderTree(tree));
  const box = h("input", { type: "checkbox", checked: expandAll, onchange: () => {
    expandAll = box.checked;
    if (!expandAll) openGroups.clear(); // retour à l'affichage habituel : année en cours ouverte
    groups.replaceChildren(...renderTree(tree));
  } });
  const expandBox = h("label", { class: "check" }, box, "Tout déplier");
  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, "Commandes"),
      h("a", { class: "btn primary", href: "#/commande/nouvelle" }, "Nouvelle commande")),
    ...(due.length ? [toReceiveCard(due)] : []),
    ...(tree.length ? [tree[0].flat ? null : expandBox, groups].filter(Boolean) : [h("section", { class: "card" }, emptyState("commandes",
        orders.length ? "Toutes les commandes sont consommées (masquées dans les Paramètres)."
          : "Aucune commande pour l'instant."))]));
}

// ---------- Formulaire (création et édition) ----------

const CARRIERS = ["La Poste", "DHL", "DPD", "UPS", "FedEx", "GLS", "Planzer", "Colissimo", "Chronopost", "Hermes"];

/** Colis de la commande : une ligne par colis (transporteur, numéro de suivi, lien de suivi), à ajouter ou retirer. */
function parcelsEditor(initial) {
  const list = h("div", { class: "parcels" });
  const listId = `transporteurs-${Math.random().toString(36).slice(2, 8)}`;
  const carriers = h("datalist", { id: listId }, CARRIERS.map((c) => h("option", { value: c })));
  const rows = [];
  function addRow(p = {}) {
    const carrier = h("input", { type: "text", value: p.carrier ?? "", list: listId, autocomplete: "off",
      placeholder: "La Poste, DHL…", "aria-label": "Transporteur" });
    const number = h("input", { type: "text", value: p.tracking_number ?? "", autocomplete: "off",
      placeholder: "Numéro de suivi", "aria-label": "Numéro de suivi" });
    const url = h("input", { type: "text", inputmode: "url", spellcheck: false, value: p.tracking_url ?? "", autocomplete: "off",
      placeholder: "Lien de suivi (https://…)", "aria-label": "Lien de suivi" });
    const row = { carrier, number, url };
    const box = h("div", { class: "parcel-row" },
      h("div", { class: "parcel-head" }, h("span", { class: "field-label" }, "Colis"),
        h("button", { type: "button", class: "btn small ghost danger", onclick: () => {
          rows.splice(rows.indexOf(row), 1);
          box.remove();
          renumber();
        } }, "Retirer le colis")),
      h("div", { class: "parcel-fields" }, carrier, number), url);
    row.box = box;
    rows.push(row);
    list.append(box);
    renumber();
  }
  function renumber() {
    rows.forEach((r, i) => { r.box.querySelector(".field-label").textContent = rows.length > 1 ? `Colis ${i + 1}` : "Colis"; });
  }
  initial.forEach(addRow);
  const el = h("div", { class: "field" },
    h("span", { class: "field-label" }, "Suivi des colis"),
    h("span", { class: "hint" }, "Un ou plusieurs colis, chacun avec son transporteur, son numéro et son lien de suivi."),
    carriers, list,
    h("div", {}, h("button", { type: "button", class: "btn small", onclick: () => addRow() }, "Ajouter un colis")));
  return {
    el,
    read: () => rows.map((r) => ({ carrier: r.carrier.value.trim() || null, tracking_number: r.number.value.trim() || null,
      tracking_url: r.url.value.trim() || null })).filter((p) => p.carrier || p.tracking_number || p.tracking_url),
  };
}

/** Lien de la commande, contact du fournisseur et colis ; null s'il n'y a rien de tout cela. */
function deliveryCard(o) {
  const contact = contactLinks(o, "supplier_");
  if (!o.order_url && !contact && !o.parcels?.length) return null;
  return h("section", { class: "card delivery" },
    h("h2", {}, "Livraison et contact"),
    o.order_url ? h("p", {}, h("a", { class: "btn", href: o.order_url, target: "_blank", rel: "noopener" }, "Ouvrir chez le fournisseur")) : null,
    contact ? h("div", { class: "field" }, h("span", { class: "field-label" }, o.supplier || "Fournisseur"), contact) : null,
    o.parcels?.length ? h("ul", { class: "list parcels-list" }, o.parcels.map((p, i) => h("li", { class: "row parcel-line" },
      h("span", { class: "parcel-icon", "aria-hidden": "true" }, "📦"),
      h("span", { class: "row-main" },
        h("span", { class: "row-title" }, o.parcels.length > 1 ? `Colis ${i + 1}` : "Colis",
          p.carrier ? h("span", { class: "muted", translate: "no" }, ` · ${p.carrier}`) : null),
        p.tracking_number ? h("span", { class: "row-sub num", translate: "no" }, p.tracking_number) : null),
      p.tracking_url ? h("a", { class: "btn small primary", href: p.tracking_url, target: "_blank", rel: "noopener" }, "Suivre") : null))) : null);
}

/** Champs de la commande ; read() renvoie le corps complet attendu par POST/PUT api/orders. */
function orderForm(o, suppliers) {
  const supplierSel = select([["", "Sans fournisseur"], ...suppliers.map((s) => [s.id, s.name])], o?.supplier_id);
  const dateIn = h("input", { type: "date", value: o ? o.order_date : todayInput() });
  const numberIn = h("input", { type: "text", value: o?.order_number ?? "", autocomplete: "off" });
  const feeIns = FEES.map(([key, label]) => [key, label, numberInput(o ? amountInput(o[key]) : "", "0.00")]);
  const noteIn = h("textarea", { rows: 2 }, o?.note ?? "");
  const urlIn = h("input", { type: "text", inputmode: "url", spellcheck: false, value: o?.order_url ?? "", autocomplete: "off",
    placeholder: "https://boutique.ch/mon-compte/commandes/…" });
  const parcels = parcelsEditor(o?.parcels ?? []);

  const feeField = ([, label, input]) => field(`${label} (${currencySymbol()})`, input);
  const [shipping, ...otherFees] = feeIns;
  // le reste, plus rare, est replié ; ouvert s'il est déjà rempli
  const more = h("details", { class: "fold span-2 more-details", open: Boolean(o && (o.order_url || o.note || o.parcels?.length || o.customs_cents || o.taxes_cents || o.other_cents)) },
    h("summary", {}, "Colis, douane, lien, note"),
    h("div", { class: "form-grid" },
      h("div", { class: "span-2" }, parcels.el),
      h("div", { class: "span-2" }, field("Lien de la commande", urlIn, "Page de la commande chez le fournisseur (facultatif).")),
      otherFees.map(feeField),
      h("div", { class: "span-2" }, field("Note", noteIn))));

  const el = h("div", { class: "form-grid" },
    selectWithAdd("Fournisseur", supplierSel, "api/suppliers", "Nouveau fournisseur"),
    field("Date de commande", dateIn),
    field("Numéro de commande", numberIn),
    feeField(shipping),
    h("p", { class: "hint span-2" }, "Les frais (port, douane, taxes…) sont partagés entre les bobines selon leur prix."),
    more);

  function read() {
    if (!dateIn.value) throw new Error("Indiquez la date de commande");
    const body = {
      supplier_id: supplierSel.value ? Number(supplierSel.value) : null,
      order_date: dateIn.value,
      order_number: numberIn.value.trim() || null,
      note: noteIn.value.trim() || null,
      order_url: urlIn.value.trim() || null,
      parcels: parcels.read(),
    };
    for (const [key, label, input] of feeIns) {
      const cents = readNumber(input, parseAmountToCents, label);
      if (cents !== null && cents < 0) throw new Error(`${label} : montant positif attendu`);
      body[key] = cents ?? 0;
    }
    return body;
  }
  /** Enregistre avec `send(corps)` ; refusé alors que la partie repliée est remplie : elle s'ouvre, l'erreur y est peut-être. */
  async function submit(send) {
    try {
      return await send(read());
    } catch (e) {
      if ([...more.querySelectorAll("input, textarea")].some((i) => i.value.trim())) more.open = true;
      throw e;
    }
  }
  return { el, submit };
}

// ---------- Création ----------

async function renderNew(root) {
  const suppliers = await api.get("api/suppliers");
  const form = orderForm(null, suppliers);
  const save = h("button", { type: "submit", class: "btn primary" }, "Créer la commande");
  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Nouvelle commande")),
    h("form", {
      class: "card",
      onsubmit: (e) => {
        e.preventDefault();
        attempt(async () => {
          save.disabled = true;
          try {
            const created = await form.submit((body) => api.post("api/orders", body));
            toast("Commande créée", "ok");
            go(`#/commande/${created.id}`);
          } finally {
            save.disabled = false;
          }
        });
      },
    }, form.el, h("div", { class: "actions" }, h("a", { class: "btn", href: "#/commandes" }, "Annuler"), save)));
}

// ---------- Fiche ----------

async function renderOrder(root, id) {
  async function draw() {
    const [o, suppliers] = await Promise.all([api.get(`api/orders/${id}`), api.get("api/suppliers")]);
    root.replaceChildren(
      backLink("#/commandes", "Commandes"),
      h("div", { class: "page-head" },
        h("div", {}, h("h1", {}, orderTitle(o)),
          h("p", { class: "muted" }, [o.supplier || "Sans fournisseur", o.order_number ? `n° ${o.order_number}` : null]
            .filter(Boolean).join(" · ")))),
      ...[deliveryCard(o), // null sans lien, contact ni colis (replaceChildren écrirait « null »)
        summaryCard(o),
        spoolsCard(o, reload),
        editCard(o, suppliers, reload)].filter(Boolean));
  }
  async function reload() {
    const y = window.scrollY;
    await attempt(draw);
    window.scrollTo(0, y);
  }
  await draw();
}

function summaryCard(o) {
  const spoolsTotal = o.spools.reduce((t, s) => t + (s.price_cents || 0), 0);
  const rows = [
    ["Prix des bobines", spoolsTotal],
    ...FEES.filter(([key]) => o[key]).map(([key, label]) => [label, o[key]]), // sans les frais à zéro
  ];
  return h("section", { class: "card" },
    h("h2", {}, "Montants"),
    h("table", { class: "table" }, h("tbody", {},
      rows.map(([label, cents]) => h("tr", {}, h("td", {}, label), h("td", { class: "num right" }, chf(cents)))),
      rows.length > 2 ? h("tr", { class: "subtotal" }, h("td", {}, "Total des frais"), h("td", { class: "num right" }, chf(o.fees_total_cents))) : null,
      h("tr", { class: "total" }, h("td", {}, "Total de la commande"),
        h("td", { class: "num right" }, chf(spoolsTotal + o.fees_total_cents))))),
    o.note ? h("p", { class: "order-note" }, o.note) : null);
}

/** Sous le nom : étiquette d'état (couleur selon l'état) et emplacement tant que la bobine est rangée chez soi. */
function spoolStateLine(s, reload) {
  const st = stateLabel(s);
  return h("div", { class: "state-line" },
    h("span", { class: `state-pill ${st.cls}` }, st.text),
    ["sortie", "terminee", "commandee"].includes(s.status) ? null // plus (ou pas encore) chez soi : l'étiquette suffit
      : h("span", { class: `loc-badge${isPrinterLocation(s.location) ? "" : " stock"}` }, locationLabel(s.location)),
    // bobine encore en commande : la recevoir seule, en choisissant où la ranger
    s.status === "commandee" && reload ? h("button", { type: "button", class: "btn small receive-one",
      "aria-label": `Bobine n° ${s.id} reçue : choisir où la ranger`, onclick: async () => {
        const place = await choosePlace(`Bobine n° ${s.id} reçue`, s.label, "Où la ranger ?");
        if (!place) return;
        await attempt(async () => {
          await api.put(`api/spools/${s.id}/location`, { location: place });
          toast(`Bobine n° ${s.id} reçue, rangée : ${locationLabel(place)}`, "ok");
          await reload();
        });
      } }, "Reçue → ranger…") : null);
}

/** Choix d'un emplacement de stock (Stock et emplacements de Paramètres > Mon installation) en gros boutons.
 *  Résout son code, ou null si la fenêtre est fermée. */
function choosePlace(title, what, question) {
  const places = locationOptions({ printer: false }).filter(([code]) => code !== "COMMANDE");
  return modal(title, (close) => h("div", { class: "sheet-body" },
    what ? h("p", { class: "strong" }, what) : null,
    h("p", { class: "muted" }, question),
    h("div", { class: "store-choices" }, places.map(([code, label]) => h("button", {
      type: "button", class: "sheet-action store-choice", onclick: () => close(code) },
    h("span", {}, label))))));
}

function spoolsCard(o, reload) {
  const add = h("a", { class: "btn primary", href: `#/bobine/nouvelle?order_id=${o.id}` },
    "Ajouter une bobine à cette commande");
  if (!o.spools.length) {
    return h("section", { class: "card" },
      h("h2", {}, "Bobines"),
      h("p", { class: "muted" }, "Aucune bobine dans cette commande."),
      add);
  }
  const sum = (k) => o.spools.reduce((t, s) => t + (s[k] || 0), 0);
  return h("section", { class: "card" },
    h("h2", {}, "Bobines"),
    h("p", { class: "state-summary" }, stateSummary(o.spools)),
    receiveBox(o, reload),
    h("p", { class: "hint" }, o.spools.every((s) => !s.price_cents)
      ? "Bobines sans prix : les frais sont partagés à parts égales."
      : "Les frais sont partagés entre les bobines selon leur prix. Coût réel = prix + part des frais."),
    h("div", { class: "table-wrap" }, h("table", { class: "table order-spools" },
      h("thead", {}, h("tr", {},
        h("th", {}, "Bobine"), h("th", { class: "right" }, "Prix"), h("th", { class: "right" }, "Part des frais"),
        h("th", { class: "right" }, "Coût réel"), h("th", { class: "right" }, "Coût au kg"))),
      h("tbody", {}, o.spools.map((s) => h("tr", {},
        h("td", { "data-label": "Bobine" }, h("div", { class: "spool-cell" },
          h("a", { href: `#/bobine/${s.id}` }, `n° ${s.id} — ${s.label}`), spoolStateLine(s, reload))),
        h("td", { class: "num right", "data-label": "Prix" }, chf(s.price_cents)),
        h("td", { class: "num right fee-share", "data-label": "Part des frais" }, chf(s.fee_share_cents)),
        h("td", { class: "num right", "data-label": "Coût réel" }, chf(s.real_cost_cents)),
        h("td", { class: "num right", "data-label": "Coût au kg" }, chf(s.cost_per_kg_cents))))),
      h("tfoot", {}, h("tr", { class: "total" },
        h("td", {}, "Total"),
        h("td", { class: "num right", "data-label": "Prix" }, chf(sum("price_cents"))),
        h("td", { class: "num right", "data-label": "Part des frais" }, chf(sum("fee_share_cents"))),
        h("td", { class: "num right", "data-label": "Coût réel" }, chf(sum("real_cost_cents"))),
        h("td", {}))))),
    h("div", { class: "actions wrap" }, add));
}

/** Bobines encore « Commandé » : chacune a son bouton « Reçue → ranger… » (dans la liste) ; ici, « Tout recevoir »
 *  en deux étapes : où les ranger, puis un récapitulatif à confirmer. */
function receiveBox(o, reload) {
  const waiting = o.spools.filter((s) => s.status === "commandee").length;
  if (!waiting) return null;
  const received = o.spools.length - waiting;
  const receive = h("button", { type: "button", class: "btn primary", onclick: async () => {
    const place = await choosePlace("Tout recevoir", null,
      waiting === 1 ? "Où ranger la bobine encore en commande ?" : `Où ranger les ${waiting} bobines encore en commande ?`);
    if (!place) return;
    const ok = await modal("Vérifiez avant de ranger", (close) => h("div", { class: "sheet-body" },
      h("p", { class: "receive-recap" }, waiting === 1
        ? `La bobine encore en commande passe de « Commandé » à « ${locationLabel(place)} ».`
        : `Les ${waiting} bobines encore en commande passent de « Commandé » à « ${locationLabel(place)} ».`),
      h("p", { class: "hint" }, "Si une seule est arrivée, annulez et utilisez « Reçue → ranger… » sur sa ligne."),
      h("div", { class: "actions wrap" },
        h("button", { type: "button", class: "btn", onclick: () => close(false) }, "Annuler"),
        h("button", { type: "button", class: "btn primary", onclick: () => close(true) },
          waiting === 1 ? "Oui, ranger la bobine" : `Oui, ranger les ${waiting} bobines`))));
    if (!ok) return;
    await attempt(async () => {
      const r = await api.post(`api/orders/${o.id}/receive`, { location: place });
      toast(`${r.moved === 1 ? "1 bobine rangée" : `${r.moved} bobines rangées`} : ${locationLabel(place)}`, "ok");
      await reload();
    });
  } }, waiting === 1 ? "Tout recevoir (1 bobine)" : `Tout recevoir (${waiting} bobines)`);
  return h("div", { class: "receive-box" },
    h("p", { class: "strong" }, `${received} sur ${o.spools.length} reçue${received > 1 ? "s" : ""}`,
      ` · ${waiting} en commande`),
    h("p", { class: "hint" }, "Pas encore dans votre stock. Si une seule est arrivée, touchez « Reçue → ranger… » sur sa ligne."),
    h("div", { class: "actions wrap" }, receive));
}

function editCard(o, suppliers, reload) {
  const form = orderForm(o, suppliers);
  return h("details", { class: "card edit-card" },
    h("summary", {}, h("h2", {}, "Modifier la commande")),
    h("form", {
      onsubmit: (e) => {
        e.preventDefault();
        attempt(async () => {
          await form.submit((body) => api.put(`api/orders/${o.id}`, body));
          toast("Commande enregistrée", "ok");
          await reload();
        });
      },
    },
    form.el,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn danger", onclick: async () => {
        const n = o.spools.length;
        // les frais répartis sur les bobines disparaissent : leur coût (et la valeur du stock) baisse d'autant
        const fees = o.fees_total_cents ? ` Les frais (${chf(o.fees_total_cents)}) ne seront plus comptés dans leur coût.` : "";
        let detail = "";
        if (n === 1) detail = ` Sa bobine est conservée, détachée de la commande.${fees}`;
        else if (n > 1) detail = ` Ses ${n} bobines sont conservées, détachées de la commande.${fees}`;
        if (!(await confirmBox(`Supprimer cette commande ?${detail}`, "Supprimer", true))) return;
        await attempt(async () => {
          await api.del(`api/orders/${o.id}`);
          toast("Commande supprimée", "ok");
          go("#/commandes");
        });
      } }, "Supprimer la commande"),
      h("button", { type: "submit", class: "btn primary" }, "Enregistrer"))));
}
