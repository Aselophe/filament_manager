import { settingsParts } from "./specs.js";
// Affichage : montants en CHF, poids, dates, libellés.

const DASH = "—";

// Devise choisie dans Paramètres : [code, nom, symbole affiché après le montant]. Les montants ne sont pas
// convertis, seul le symbole change.
export const CURRENCIES = [
  ["CHF", "Franc suisse", "CHF"], ["EUR", "Euro", "€"], ["USD", "Dollar américain", "$"],
  ["GBP", "Livre sterling", "£"], ["CAD", "Dollar canadien", "$ CA"], ["AUD", "Dollar australien", "$ AU"],
];
let symbol = "CHF";

/** Devise à afficher (code ISO, « CHF » si inconnu). */
export function setCurrency(code) {
  symbol = (CURRENCIES.find((c) => c[0] === code) || CURRENCIES[0])[2];
}

/** Symbole de la devise : « CHF », « € »… (libellés de champs, axes). */
export const currencySymbol = () => symbol;

/** Centimes → « 1 234.50 CHF » (ou « 1 234.50 € »… selon la devise). */
export function chf(cents) {
  if (cents === null || cents === undefined) return DASH;
  const a = Math.abs(cents);
  return `${cents < 0 ? "-" : ""}${groupThousands(Math.floor(a / 100))}.${String(a % 100).padStart(2, "0")} ${symbol}`;
}

/** Centimes → « 1234.50 » (pour pré-remplir un champ de saisie). */
export function amountInput(cents) {
  if (cents === null || cents === undefined) return "";
  return (cents / 100).toFixed(2);
}

function groupThousands(n) {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

/** Grammes → « 1 234 g ». */
export function grams(g) {
  if (g === null || g === undefined) return DASH;
  return `${g < 0 ? "-" : ""}${groupThousands(Math.abs(Math.round(g)))} g`;
}

/** Grammes → « 1.23 kg ». */
export function kg(g) {
  if (g === null || g === undefined) return DASH;
  return `${(g / 1000).toFixed(2)} kg`;
}

/** « 2026-03-05 » ou « 2026-03-05T14:30:00 » → « 05.03.2026 ». */
export function dateFr(s) {
  if (!s) return DASH;
  const [y, m, d] = s.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

/** « 2026-03-05T14:30:00 » → « 05.03.2026 14:30 ». */
export function dateTimeFr(s) {
  if (!s) return DASH;
  const time = s.length >= 16 ? ` ${s.slice(11, 16)}` : "";
  return dateFr(s) + time;
}

/** Valeur d'un champ datetime-local (« AAAA-MM-JJTHH:MM ») pour maintenant, heure locale. */
export function nowLocalInput() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** Date du jour « AAAA-MM-JJ », heure locale. */
export function todayInput() {
  return nowLocalInput().slice(0, 10);
}

/** Nom d'une couleur, suivi de « translucide » s'il ne le dit pas déjà ; même règle que color_text du serveur. */
export function colorText(name, translucent) {
  const text = name || "Sans nom";
  return translucent && !/translucid|translucent|transparent/i.test(text) ? `${text} translucide` : text;
}

export const STATUS_LABELS = { commandee: "Commandée", neuve: "Neuve", entamee: "Entamée", terminee: "Terminée", sortie: "Sortie du stock" };
/** Conditionnement (champ « support » en base). */
export const SUPPORT_LABELS = { marque: "Livrée avec sa bobine", personnel: "Recharge" };
export const EXIT_LABELS = { vendue: "Vendue", donnee: "Donnée", jetee: "Jetée" };

/** Bobine terminée ou sortie : « Terminée le 12.12.2026 », « Vendue le 03.11.2026 » (sans date si inconnue). */
export function outText(s) {
  const exited = s.status === "sortie";
  const label = exited ? EXIT_LABELS[s.exit_type] || STATUS_LABELS.sortie : STATUS_LABELS.terminee;
  const at = exited ? s.exit_at : s.finished_at;
  return at ? `${label} le ${dateFr(at)}` : label;
}

/** Réglages d'impression → « Buse 215 °C · Plateau 60 °C · 250 mm/s · K 0.025 · Débit 0.98 ». */
export function settingsText(s) {
  return settingsParts(s).map((p) => p.text).join(" · ");
}

/** Ce qu'on affiche à la place de l'emplacement : le type de sortie (« Vendue »…) ou « Terminée »
 *  pour une bobine qui n'est plus utilisable, sinon le nom de l'emplacement (label(code)).
 *  out = true : bobine hors service (étiquette grise). */
export function spoolPlace(s, label) {
  if (s.status === "sortie" || s.status === "terminee") return { text: outText(s), out: true };
  return { text: label(s.location), out: false };
}

/** Taille de fichier lisible : « 850 o », « 12.4 Ko », « 3.1 Mo ». */
export function fileSize(bytes) {
  if (bytes < 1024) return `${bytes} o`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} Ko`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
}
