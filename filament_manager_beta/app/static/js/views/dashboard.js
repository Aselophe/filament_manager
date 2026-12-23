// Tableau de bord : à racheter (alertes de stock déclenchées), places d'AMS et supports externes déclarés, alertes de seuil bas, valeur du stock, stock par matière.
import { api } from "../api.js";
import { restockText } from "../alerts.js";
import { chf, colorText, dateFr, grams, kg } from "../format.js";
import { reserveText, slotLines } from "../specs.js";
import { openReceiveDialog } from "../receive-dialog.js";
import { countKgText, splitCountText } from "../stock-text.js";
import { h, swatch, toast } from "../ui.js";
import { icon, logo } from "../icons.js";
import { scanButton } from "../barcode.js";
import { openLoadSheet, openSlotSheet } from "../slot-sheet.js";
import { warnButton } from "../warnings.js";
import { printsCard } from "../print-card.js";
import { isPrinting, livePart } from "../print-live.js";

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
        href: a.material_id
          ? `#/bobines?material_id=${a.material_id}${a.color_name ? `&color=${encodeURIComponent(a.color_name)}` : ""}`
          : `#/reference/${a.filament_id}` }, main));
    })));
}

/** « Neuves 20.00 CHF · Entamées 5.00 CHF » */
const splitText = (r) => `Neuves ${chf(r.new_cents)} · Entamées ${chf(r.started_cents)}`;

/** Une ligne de la répartition : nom (pastille pour une couleur), total, neuves et entamées ;
 *  un niveau avec `children` s'ouvre d'un clic sur le niveau suivant (matières, puis couleurs). */
function valueNode(r) {
  const head = [
    h("span", { class: "value-name" }, r.hex !== undefined ? swatch(r.hex, "dot", r.translucent) : null,
      colorText(r.name, r.translucent)),
    h("span", { class: "num strong" }, chf(r.cents)),
    h("span", { class: "value-split-line" }, splitText(r)),
    h("span", { class: "value-split-line value-count" }, splitCountText(r)),
  ];
  if (!r.children) return h("div", { class: "value-leaf" }, ...head);
  return h("details", { class: "value-node" }, h("summary", {}, ...head),
    h("div", { class: "value-children" }, ...r.children.map(valueNode)));
}

/** Répartition de la valeur du stock (neuves et entamées), repliée par défaut. */
function valueFold(title, rows) {
  if (!rows.length) return null;
  return h("details", { class: "fold" }, h("summary", {}, title), ...rows.map(valueNode));
}

/** Une matière : lien vers ses bobines (nom, neuves, restant) ; chaque pastille : lien vers cette couleur seule. */
function materialRow(m) {
  const base = `#/bobines?material_id=${m.material_id}`;
  // toutes les couleurs : elles passent à la ligne quand il n'y a plus de place
  const dots = m.colors.map((c) => {
    const name = colorText(c.name, c.translucent);
    return h("a", { class: "dot-link", href: `${base}&color=${encodeURIComponent(c.name)}`,
      title: name, "aria-label": `${m.material} ${name}` }, swatch(c.hex, "dot", c.translucent));
  });
  return h("li", { class: "material-row" },
    h("a", { class: "row", href: base },
      h("span", { class: "row-main" },
        h("span", { class: "row-title" }, m.material),
        h("span", { class: "row-sub" }, m.new_count === 0 ? "aucune neuve"
          : m.new_count === 1 ? "1 neuve" : `${m.new_count} neuves`)),
      h("span", { class: "num strong" }, kg(m.grams))),
    m.colors.length ? h("div", { class: "color-strip", "aria-hidden": "true" },
      m.colors.map((c) => h("span", { style: `background: ${/^#[0-9a-fA-F]{6}$/.test(c.hex || "") ? c.hex : "#888888"}` }))) : null,
    dots.length ? h("div", { class: "color-dots" }, ...dots) : null);
}

const spoolCount = (n) => (n === 1 ? "1 bobine" : `${n} bobines`);

/** Bobines commandées, pas encore arrivées : par commande (fournisseur, date, nombre, coût réel),
 *  puis une ligne par référence (pastille, marque · matière · couleur, nombre, coût réel). */
function orderedCard(ordered, refresh) {
  const count = ordered.reduce((t, o) => t + o.count, 0);
  const cents = ordered.reduce((t, o) => t + o.cents, 0);
  return h("section", { class: "card ordered" },
    h("h2", {}, "En commande"),
    h("p", { class: "muted" }, `${spoolCount(count)} · ${chf(cents)} — pas encore arrivées, hors du stock.`),
    h("p", { class: "hint" }, "Touchez une ligne pour indiquer combien de bobines sont arrivées."),
    ordered.map((o) => {
      const title = [o.supplier || (o.order_id ? "Sans fournisseur" : "Sans commande"),
        o.order_date ? dateFr(o.order_date) : null].filter(Boolean).join(" · ");
      // numéro de commande (la ligne mène à la commande), puis le nombre de bobines
      const head = h("span", { class: "row-main" }, h("span", { class: "row-title" }, title),
        h("span", { class: "row-sub" }, o.order_number ? h("span", { class: "order-no", translate: "no" }, `n° ${o.order_number}`) : null,
          o.order_number ? " · " : null, spoolCount(o.count)));
      // un bouton « Suivre » par colis qui a un lien de suivi
      const tracked = (o.parcels || []).filter((p) => p.tracking_url);
      const tracking = tracked.length ? h("div", { class: "track-buttons" }, tracked.map((p, i) => h("a", {
        class: "btn small primary", href: p.tracking_url, target: "_blank", rel: "noopener",
        "aria-label": `Suivre le colis${tracked.length > 1 ? ` ${i + 1}` : ""}${p.carrier ? ` (${p.carrier})` : ""}` },
      "📦 ", "Suivre", p.carrier ? h("span", { class: "track-carrier", translate: "no" }, `· ${p.carrier}`)
        : tracked.length > 1 ? ` ${i + 1}` : null))) : null;
      return h("div", { class: "ordered-order" },
        o.order_id
          ? h("a", { class: "row", href: `#/commande/${o.order_id}` }, head, h("span", { class: "num strong" }, chf(o.cents)))
          : h("div", { class: "row" }, head, h("span", { class: "num strong" }, chf(o.cents))),
        tracking,
        h("ul", { class: "list ordered-lines" }, o.lines.map((l) => h("li", {},
          h("button", { type: "button", class: "row row-button", "aria-label": `Réception : ${l.label}`,
            onclick: async () => {
              const moved = await openReceiveDialog(l, { order_id: o.order_id, title });
              if (!moved) return;
              toast(moved === 1 ? "1 bobine rangée" : `${moved} bobines rangées`, "ok");
              await refresh();
            } },
            swatch(l.color_hex, "dot", l.translucent),
            h("span", { class: "row-main" }, h("span", { class: "row-title" }, l.label)),
            h("span", { class: "num" }, `× ${l.count}`),
            h("span", { class: "num" }, chf(l.cents)))))));
    }));
}

/** Accueil redessiné après un changement fait dans une fenêtre rapide (défini par render). */
let refreshHome = async () => {};
/** Ce que l'imprimante voit à un emplacement, ou null (défini par render). */
let seenAt = () => null;

function slotCard(slot, nozzle, printInfo = "tout") {
  const s = slot.spool;
  const title = h("div", { class: "slot-loc" }, slot.label);
  if (!s) {
    // place vide : un toucher propose d'y mettre une bobine
    return h("button", { type: "button", class: "slot empty", "data-place": slot.location, "aria-label": `${slot.label} : vide, mettre une bobine`,
      onclick: async () => { if (await openLoadSheet(slot, null, seenAt(slot.location))) await refreshHome(); } },
    h("span", { class: "slot-hole", "aria-hidden": "true" }, icon("ajouter")), title,
    h("div", { class: "slot-empty" }, "Vide"), h("div", { class: "slot-seen", hidden: true }),
    h("div", { class: "slot-choose" }, "Choisir la bobine"));
  }
  // températures : réglage de la buse montée, sinon plage de la fiche fabricant ; puis K, débit, vitesse
  const { temps, tuning } = slotLines(nozzle ? s.settings : null, s.spec);
  // Paramètres > Accueil : tout, températures seulement, ou rien
  const lines = printInfo === "rien" ? [] : [
    temps.length ? h("div", { class: "slot-temps" }, temps.join(" · ")) : null,
    printInfo === "tout" && tuning.length ? h("div", { class: "slot-settings" }, tuning.join(" · ")) : null,
  ].filter(Boolean);
  // sans buse montée : dit une seule fois, en haut de la page
  if (printInfo === "tout" && nozzle && !tuning.length && !s.settings) lines.push(h("div", { class: "slot-settings muted" }, "Pas de réglage pour la buse montée"));
  const reserve = s.reserve || { new: 0, ordered: 0 };
  // la carte ouvre la fiche ; le bouton ⇄ ouvre la fenêtre rapide (changer, remettre au stock, terminée…)
  const quick = h("button", { type: "button", class: "slot-quick", "aria-label": `Changer ou retirer : ${slot.label}`,
    title: "Changer, retirer, réglages, fiche fabricant…",
    onclick: async () => { if (await openSlotSheet(slot, nozzle, seenAt(slot.location))) await refreshHome(); } },
  h("span", { "aria-hidden": "true" }, "⇄"));
  return h("div", { class: "slot-wrap", "data-place": slot.location }, quick, warnButton(s.label, s.warnings, "on-slot"), slotLink(s, title, lines, reserve));
}

function slotLink(s, title, lines, reserve) {
  return h("a", { class: "slot", href: `#/bobine/${s.id}` },
    title,
    h("div", { class: "slot-main" },
      // anneau du restant autour de la pastille de couleur
      h("span", { class: "ring", style: `--p: ${Math.max(0, Math.min(100, s.percent || 0))}%` },
        swatch(s.color_hex, "lg", s.translucent)),
      h("div", { class: "slot-label" }, s.label)),
    h("div", { class: "slot-remaining" },
      h("span", { class: "num strong" }, `${s.percent} %`), h("span", { class: "num muted" }, grams(s.remaining_g))),
    h("div", { class: "slot-seen", hidden: true }),
    h("div", { class: "slot-reserve" }, reserveText(reserve)),
    lines);
}

/** Aucune bobine encore : les trois premières choses à faire, dans l'ordre. */
function firstStepsCard() {
  const step = (href, title, text) => h("li", {}, h("a", { class: "row", href }, h("span", { class: "row-main" },
    h("span", { class: "row-title" }, title), h("span", { class: "row-sub" }, text))));
  return h("section", { class: "card first-steps" },
    h("h2", {}, "Pour commencer"),
    h("ol", { class: "list" },
      step("#/parametres?ouvrir=mon-installation", "1. Votre installation", "Votre imprimante, avec ou sans AMS, et vos lieux de rangement."),
      step("#/reference/nouvelle", "2. Votre première référence", "La marque, la matière et la couleur d'un filament."),
      step("#/bobine/nouvelle", "3. Votre première bobine", "Son prix, son poids et où elle est rangée.")));
}

/** « Bonjour », « Bon après-midi » ou « Bonsoir » selon l'heure. */
function greeting() {
  const hour = new Date().getHours();
  return hour < 5 || hour >= 18 ? "Bonsoir" : hour < 12 ? "Bonjour" : "Bon après-midi";
}

/** Bouton « Scanner » de la barre de raccourcis : même action que celui des listes. */
function quickScan() {
  const b = scanButton();
  b.className = "quick";
  b.replaceChildren(icon("scanner"), "Scanner");
  return b;
}

export async function render(root) {
  refreshHome = async () => {
    const y = window.scrollY;
    root.replaceChildren();
    await render(root);
    window.scrollTo(0, y);
  };
  delete root.dataset.touched; // plus rien de tapé dans une impression à valider
  const [d, app, prints, now] = await Promise.all([api.get("api/dashboard"), api.get("api/settings"), api.get("api/prints"),
    api.get("api/prints/live")]);
  const printed = await printsCard(prints, () => refreshHome());
  const live = livePart(root, now, prints, () => refreshHome());
  seenAt = live.seen;
  // une section par AMS, puis les bobines posées sur les imprimantes (Paramètres > Mon installation)
  // un AMS sans bobine se résume à une ligne de places vides, compacte
  const group = (g) => {
    const used = g.slots.filter((slot) => slot.spool).length;
    return h("section", { class: `slot-group${used ? "" : " all-empty"}`, "data-empty": used ? null : "" },
      h("h2", {}, g.title, h("span", { class: "slot-count" }, used ? `${used}/${g.slots.length}` : "vide")),
      h("div", { class: "slots" }, g.slots.map((slot) => slotCard(slot, d.mounted_nozzle, app.home_print_info))));
  };

  root.append(
    h("div", { class: "mobile-brand" }, logo(), "Filothèque"),
    h("p", { class: "greeting muted" }, greeting()),
    h("div", { class: "page-head" },
      h("h1", {}, "Accueil"),
      h("a", { class: "chip", href: "#/buses" },
        d.mounted_nozzle ? `Buse montée : ${d.mounted_nozzle.label}` : "Aucune buse montée")),
    h("nav", { class: "quick-actions", "aria-label": "Raccourcis" },
      quickScan(),
      // impression suivie en cours : la montrer, plutôt que d'ouvrir une fenêtre vide où la noter une deuxième fois
      now.some(isPrinting) ? h("a", { class: "quick", href: "#/impressions", "aria-label": "Impression en cours" }, icon("impressions"), "Impression")
        : h("a", { class: "quick", href: "#/impressions?noter=1", "aria-label": "Noter une impression" }, icon("impressions"), "Impression"),
      h("a", { class: "quick", href: "#/commande/nouvelle" }, icon("commandes"), "Commande"),
      h("a", { class: "quick", href: "#/compta" }, icon("compta"), "Compta")),
    ...(d.has_spools ? [] : [firstStepsCard()]),
    live.el,
    ...(printed ? [printed] : []),
    ...(d.restock.length ? [restockCard(d.restock)] : []), // root.append écrirait « null »
    ...d.groups.map(group),
    h("div", { class: "grid-2" },
      h("section", { class: "card hero" },
        h("h2", {}, "Valeur du stock"),
        h("p", { class: "big num" }, chf(d.stock_value_cents)),
        h("p", { class: "value-count" }, countKgText(d.stock_count_new + d.stock_count_started,
          d.stock_grams_new + d.stock_grams_started)),
        h("dl", { class: "stats value-split" },
          h("div", { class: "stat" }, h("dt", {}, "Neuves"), h("dd", { class: "num" }, chf(d.stock_value_new_cents)),
            h("dd", { class: "value-count" }, countKgText(d.stock_count_new, d.stock_grams_new))),
          h("div", { class: "stat" }, h("dt", {}, "Entamées"),
            h("dd", { class: "num" }, chf(d.stock_value_started_cents)),
            h("dd", { class: "value-count" }, countKgText(d.stock_count_started, d.stock_grams_started)))),
        valueFold("Par marque", d.stock_value_by_brand),
        valueFold("Par matière", d.stock_value_by_material)),
      h("section", { class: "card" },
        h("h2", {}, "Stock par matière"),
        d.stock_by_material.length
          ? h("ul", { class: "list" }, d.stock_by_material.map(materialRow))
          : h("p", { class: "muted" }, "Aucune bobine en stock."))),
    ...(d.ordered.length ? [orderedCard(d.ordered, async () => {
      const y = window.scrollY;
      root.replaceChildren();
      await render(root);
      window.scrollTo(0, y);
    })] : []));
  live.mark();
}
