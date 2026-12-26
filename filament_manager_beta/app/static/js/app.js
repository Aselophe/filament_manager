// Point d'entrée : routeur par hash, navigation, zone de message.
import { loadLocations } from "./locations.js";
import { h, lastHash, toast } from "./ui.js";
import { icon, logo } from "./icons.js";
import { applyTheme } from "./theme.js";
import { setCurrency } from "./format.js";
import { api } from "./api.js";
import { startTranslation } from "./i18n.js";
import * as dashboard from "./views/dashboard.js";
import * as spools from "./views/spools.js";
import * as spool from "./views/spool.js";
import * as filaments from "./views/filaments.js";
import * as nozzles from "./views/nozzles.js";
import * as lines from "./views/lines.js";
import * as orders from "./views/orders.js";
import * as settings from "./views/settings.js";
import * as stats from "./views/stats.js";
import * as customers from "./views/customers.js";
import * as prints from "./views/prints.js";
import * as labels from "./views/labels.js";

// [motif du hash, vue, rubrique de navigation active]
const ROUTES = [
  [/^\/$/, dashboard, "accueil"],
  [/^\/bobines$/, spools, "bobines"],
  [/^\/etiquettes$/, labels, "bobines"],
  [/^\/bobine\/(nouvelle|\d+)$/, spool, "bobines"],
  [/^\/references$/, filaments, "references"],
  [/^\/reference\/(nouvelle|\d+)$/, filaments, "references"],
  [/^\/buses$/, nozzles, "buses"],
  [/^\/reglages$/, lines, "reglages"],
  [/^\/gamme$/, lines, "reglages"],
  [/^\/commandes$/, orders, "commandes"],
  [/^\/commande\/(nouvelle|\d+)$/, orders, "commandes"],
  [/^\/compta$/, stats, "compta"],
  [/^\/clients$/, customers, "clients"],
  [/^\/client\/(\d+)$/, customers, "clients"],
  [/^\/impressions$/, prints, "impressions"],
  [/^\/parametres$/, settings, "parametres"],
];

// [rubrique, libellé, lien, visible dans la barre du bas sur téléphone]
const NAV = [
  ["accueil", "Accueil", "#/", true],
  ["bobines", "Bobines", "#/bobines", true],
  ["impressions", "Impressions", "#/impressions", true],
  ["references", "Filaments", "#/references", true],
  ["commandes", "Commandes", "#/commandes", false],
  ["clients", "Clients", "#/clients", false],
  ["buses", "Buses", "#/buses", false],
  ["reglages", "Réglages d'impression", "#/reglages", false],
  ["compta", "Comptabilité", "#/compta", false],
  ["parametres", "Paramètres", "#/parametres", false],
];

applyTheme();
startTranslation(); // anglais : traduit l'affichage au fil des pages (rien à faire en français)

const nav = document.getElementById("nav");
const main = document.getElementById("main");
let renderToken = 0;
let currencyLoaded = false; // devise (Paramètres) lue au premier affichage

function buildNav() {
  const more = h("div", { class: "nav-more", hidden: true },
    NAV.filter((n) => !n[3]).map(([key, label, href]) => h("a", { href, "data-key": key }, icon(key), label)));
  const moreBtn = h("button", { type: "button", class: "nav-item nav-more-btn", "aria-expanded": "false",
    onclick: () => {
      more.hidden = !more.hidden;
      moreBtn.setAttribute("aria-expanded", String(!more.hidden));
    } }, icon("plus"), h("span", { class: "nav-label" }, "Plus"));
  nav.replaceChildren(
    h("a", { class: "nav-title", href: "#/" }, logo(), h("span", {}, "Filothèque")),
    h("div", { class: "nav-items" },
      NAV.map(([key, label, href, primary]) =>
        h("a", { href, class: `nav-item${primary ? "" : " secondary"}`, "data-key": key },
          icon(key), h("span", { class: "nav-label" }, label))),
      moreBtn),
    more);
  document.addEventListener("click", (e) => {
    if (!more.hidden && !nav.contains(e.target)) {
      more.hidden = true;
      moreBtn.setAttribute("aria-expanded", "false");
    }
  });
}

function setActive(key) {
  for (const a of nav.querySelectorAll("a[data-key]")) {
    a.classList.toggle("active", a.dataset.key === key);
    if (a.dataset.key === key) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  const secondary = NAV.some((n) => n[0] === key && !n[3]);
  nav.querySelector(".nav-more-btn").classList.toggle("active", secondary);
  nav.querySelector(".nav-more").hidden = true;
}

/** Analyse « #/bobine/12?filament_id=3 » → { path, query }. */
function parseHash() {
  const raw = location.hash.replace(/^#/, "") || "/";
  const [path, qs = ""] = raw.split("?");
  return { path: path || "/", query: Object.fromEntries(new URLSearchParams(qs)) };
}

// Position de défilement de chaque page : retour sur une liste à l'endroit où on l'avait quittée.
const scrollByHash = new Map();
let shownHash = null;

async function route() {
  const token = ++renderToken;
  if (shownHash !== null) scrollByHash.set(shownHash, window.scrollY);
  const hash = location.hash;
  // une fenêtre restée ouverte (retour arrière du navigateur) se ferme comme sur « Annuler »
  for (const dlg of document.querySelectorAll("dialog.modal[open], dialog.viewer[open]")) dlg.dispatchEvent(new Event("cancel"));
  const { path, query } = parseHash();
  const match = ROUTES.map(([re, view, key]) => [re.exec(path), view, key]).find(([m]) => m);
  if (!match) {
    location.replace("#/");
    return;
  }
  const [m, view, key] = match;
  setActive(key);
  const root = h("div", { class: "view" });
  try {
    await loadLocations();
    if (!currencyLoaded) {
      setCurrency((await api.get("api/settings")).currency);
      currencyLoaded = true;
    }
    await view.render(root, m.slice(1), query);
  } catch (e) {
    if (token !== renderToken) return;
    root.replaceChildren(h("p", { class: "error-box" }, e.message || String(e)));
    toast(e.message || String(e));
  }
  if (token !== renderToken) return; // une autre page a été demandée entre-temps
  main.replaceChildren(root);
  shownHash = hash;
  lastHash.set(path, hash || "#/");
  window.scrollTo(0, scrollByHash.get(hash) ?? 0);
}

window.appStarted = true; // index.html : plus de message « n'a pas pu démarrer » après ce point
buildNav();
window.addEventListener("hashchange", route);
route();
