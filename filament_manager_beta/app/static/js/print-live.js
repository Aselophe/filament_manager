// « En ce moment » (accueil) : impression en cours, bobine insuffisante, place qui ne correspond pas. Relu toutes les trente
// secondes tant que l'accueil est affiché.
import { api } from "./api.js";
import { colorButtons, colorPair } from "./color-doubt.js";
import { grams } from "./format.js";
import { viewerClosed, viewerOpen } from "./fullscreen.js";
import { icon } from "./icons.js";
import { cameraView } from "./print-camera.js";
import { kLink } from "./print-k.js";
import { openPicture } from "./print-picture.js";
import { duration, SPEEDS } from "./print-trace.js";
import { h, swatch, toast, whileBusy } from "./ui.js";

const EVERY_MS = 30_000;

/** Phrase d'un doute : ce que l'imprimante voit, ce qui est noté. */
export function doubtText(d) {
  const noted = `« ${d.label} » y est notée.`;
  if (d.kind === "absente") return `L'imprimante a aussi : ${d.place}.`;
  if (d.kind === "vide") return `${d.place} : l'imprimante voit la place vide, ${noted}`;
  if (d.kind === "puce") return d.recognised ? `${d.place} : l'AMS reconnaît « ${d.recognised} », ${noted}`
    : `${d.place} : l'AMS y voit une autre bobine Bambu Lab, ${noted}`;
  if (d.kind === "matiere") return `${d.place} : l'imprimante y voit du ${d.seen_type}, ${noted}`;
  return `${d.place} : couleur à vérifier`;
}

/** Bouton d'un doute, et ce qui est dit après : une puce est associée à la bobine notée, le reste n'est plus signalé. */
export const doubtAnswer = (d) => (d.kind === "puce" ? { label: "C'est bien elle", done: "Noté : l'AMS la reconnaîtra" }
  : { label: "C'est normal", done: "Noté : plus d'avertissement pour cette place" });

/** Contenu d'une place d'après l'imprimante : « vide », « PLA · 62 % », « PLA · 340 g », « PLA · 62 % · reconnue ». */
export function trayText(t) {
  if (t.empty) return "vide";
  const left = t.grams !== null ? grams(t.grams) : t.percent !== null ? `${t.percent} %` : null;
  return [t.type || "bobine non reconnue", left, t.known ? "reconnue" : null].filter(Boolean).join(" · ");
}

/** Le même avec sa pastille de couleur. */
export const trayLine = (t) => [t.color ? swatch(t.color, "dot") : null, h("span", {}, trayText(t))];

/** Une impression est-elle en cours ? */
export const isPrinting = (l) => l.status === "printing" || l.status === "paused";

const degrees = (t) => `${t} °C`;

const two = (n) => String(n).padStart(2, "0");
const clock = (at) => `${two(at.getHours())}:${two(at.getMinutes())}`;

/** Jour d'une heure : « » aujourd'hui, « hier », « demain », sinon « le 26.12 ». */
function dayText(at, now) {
  const next = (days) => new Date(now.getFullYear(), now.getMonth(), now.getDate() + days).toDateString();
  const near = [[0, ""], [-1, " hier"], [1, " demain"]].find(([days]) => at.toDateString() === next(days));
  return near ? near[1] : ` le ${two(at.getDate())}.${two(at.getMonth() + 1)}`;
}

/** Fin prévue, à l'heure de l'appareil : « Fin vers 18:42 », « Fin demain vers 02:05 », « Fin le 26.12 vers 09:00 ». */
export function endText(end, now = new Date()) {
  return end ? `Fin${dayText(new Date(end), now)} vers ${clock(new Date(end))}` : null;
}

/** Minutes entre deux heures ; null si l'une est inconnue ou si la seconde n'est pas après. */
function minutesBetween(from, to) {
  const n = from && to ? Math.round((new Date(to) - new Date(from)) / 60_000) : 0;
  return n > 0 ? n : null;
}

/** Depuis quand l'impression tourne, pauses comprises : « 3 h 50 ». */
export function elapsedText(l, now = new Date()) {
  const minutes = minutesBetween(l.start, now);
  return minutes && duration(minutes);
}

/** Début, fin et temps restant ; un début à venir est l'heure de fin, seule connue de Home Assistant. */
export function timesLine(l, now = new Date()) {
  const start = l.start && new Date(l.start), left = minutesBetween(now, l.figures?.end);
  return [start && start <= now ? `Début${dayText(start, now)} ${clock(start)}` : null, endText(l.figures?.end, now),
    left && `Reste ≈ ${duration(left)}`].filter(Boolean);
}

/** Grammes déjà imprimés, d'après l'avancement : « ≈ 35 / 90 g ». */
export const printedText = (l) => (l.total_g && l.progress !== null
  ? `≈ ${Math.round((l.total_g * Math.min(100, l.progress)) / 100)} / ${grams(l.total_g)}` : null);

/** Accueil : les températures en une ligne ; avec deux buses, celle qui imprime. */
export function figuresLine(f) {
  const t = f?.temps || {};
  return [["Buse", t.nozzle], ["Plateau", t.bed], ["Caisson", t.chamber]].filter(([, v]) => v).map(([label, [now]]) => `${label} ${degrees(now)}`);
}

/** Page Impressions : [[nom, valeur, ce qui est réglé]], sans ce que Home Assistant ne donne pas. */
export function figureItems(f) {
  const t = f?.temps || {};
  const nozzles = t.left || t.right ? [["Buse gauche", t.left, "réglée"], ["Buse droite", t.right, "réglée"]] : [["Buse", t.nozzle, "réglée"]];
  return [...[...nozzles, ["Plateau", t.bed, "réglé"], ["Caisson", t.chamber, "réglé"]].filter(([, v]) => v)
    .map(([label, [now, target], set]) => [label, degrees(now), target ? `${set} : ${degrees(target)}` : null]),
  f?.layer?.[1] ? ["Couche", f.layer.join(" / "), null] : null, f?.speed ? ["Vitesse", SPEEDS[f.speed], null] : null].filter(Boolean);
}

/** Valeur K d'un filament : celle de l'imprimante, ou celle notée dans ses réglages pour la buse montée. */
export const kText = (u) => (u.k ? `${u.k_noted ? "K noté" : "K"} ${u.k}` : null);

/** [[nom, valeur, précision]] en petite grille ; null si c'est vide. */
export const figureList = (items) => (items.length ? h("dl", { class: "stats live-details" }, items.map(([label, value, more]) => h("div", { class: "stat" },
  h("dt", {}, label), h("dd", {}, value), more ? h("dd", { class: "stat-set" }, more) : null))) : null);

/** Valeurs en ligne, séparées par des points, chacune d'un seul tenant ; null sans valeur. */
export const figuresRow = (parts) => (parts.length ? h("p", { class: "live-figures" }, parts.map((text) => h("span", {}, text))) : null);

function figures(l, detailed) {
  if (!isPrinting(l)) return null;
  const elapsed = elapsedText(l), printed = l.uses.length === 1 ? null : printedText(l); // une seule bobine : à côté de son nom
  return [figuresRow([...timesLine(l), printed && `${printed} imprimés`].filter(Boolean)), detailed
    ? figureList([...(elapsed ? [["Temps d'impression", elapsed, null]] : []), ...figureItems(l.figures)]) : figuresRow(figuresLine(l.figures))];
}

function progressBar(percent) {
  const p = Math.max(0, Math.min(100, Math.round(percent)));
  return h("span", { class: "bar", role: "progressbar", "aria-label": "Avancement", "aria-valuenow": p, "aria-valuemin": 0, "aria-valuemax": 100 },
    h("span", { class: "bar-fill", style: { width: `${p}%` } }));
}

/** Place vue vide : range la bobine qui y est notée, si elle y est encore. Résout true si l'accueil est à relire. */
async function storeNoted(d) {
  const { storeSpool } = await import("./slot-sheet.js"); // chargé ici : il se sert lui-même de print-live.js
  const spool = await api.get(`api/spools/${d.spool_id}`);
  if (spool.location === d.code) return storeSpool({ label: d.place }, spool);
  toast(`${d.label} n'est plus dans ${d.place}`);
  return true;
}

function printerBlock(l, refresh, camera, detailed, redraw) {
  const doubt = (d) => {
    const answer = doubtAnswer(d);
    const ok = h("button", { type: "button", class: "btn small", onclick: () => whileBusy([ok], async () => {
      await api.post("api/prints/doubts/ok", { key: d.key });
      toast(answer.done, "ok");
      await refresh();
    }) }, answer.label);
    if (d.kind === "couleur") return h("li", { class: "live-warning color-doubt" }, h("span", {}, doubtText(d)), colorPair(d),
      h("span", { class: "doubt-answers" }, d.chip ? [colorButtons(d, redraw), ok] : [ok, colorButtons(d, redraw)]));
    if (d.kind === "vide") {
      const store = h("button", { type: "button", class: "btn small",
        onclick: async () => {
          await whileBusy([store, ok], async () => { if (await storeNoted(d)) await redraw(); });
          if (store.isConnected) store.focus({ preventScroll: true }); // fenêtre fermée sans répondre : on reste au même endroit
        } }, "Ranger la bobine");
      return h("li", { class: "live-warning empty-doubt" }, h("span", {}, doubtText(d)), h("span", { class: "doubt-answers" }, store, ok));
    }
    return h("li", { class: "live-warning" },
      h("span", {}, doubtText(d),
        d.kind === "absente" ? [" ", h("a", { href: "#/parametres?ouvrir=mon-installation" }, "L'ajouter à mon installation")] : null), ok);
  };
  const warnings = [...l.short.map((s) => h("li", { class: "live-warning strong" },
    h("span", {}, `Bobine insuffisante : il faut ${grams(s.grams)} de « ${s.label} », il en reste ${grams(s.remaining_g)}.`))),
  ...l.doubts.map(doubt)];
  const head = [h("p", { class: "live-head" }, h("strong", { translate: "no" }, isPrinting(l) ? l.name || l.printer : l.printer),
    isPrinting(l) ? h("span", { class: "muted" }, l.status === "paused" ? "en pause" : null,
      l.name ? [l.status === "paused" ? " · " : null, h("span", { translate: "no" }, l.printer)] : null) : null,
    isPrinting(l) && l.progress !== null ? h("span", { class: "num strong live-percent" }, `${Math.round(l.progress)} %`) : null),
  isPrinting(l) && l.progress !== null ? progressBar(l.progress) : null];
  return h("div", { class: "live-block" },
    h("div", { class: "print-top" }, openPicture(l.picture, l.name || l.printer), h("div", { class: "print-top-text" }, head)),
    figures(l, detailed),
    camera ? camera.el : null,
    l.uses.length ? h("ul", { class: "live-uses" }, l.uses.map((u) => h("li", { class: u.label ? "linked" : null },
      u.color_hex ? swatch(u.color_hex, "dot", u.translucent) : null,
      h("span", { class: "row-main" }, u.label ? h("a", { href: `#/bobine/${u.spool_id}` }, u.label) : h("span", {}, "Bobine non notée"),
        h("span", { class: "row-sub" }, [u.place, kText(u)].filter(Boolean).map((text) => h("span", {}, text))),
        detailed && l.figures && u.spool_id && !u.k ? kLink(u.label, "api/prints/k", { spool_id: u.spool_id }, refresh) : null),
      u.grams ? h("span", { class: "num" }, (l.uses.length === 1 && l.total_g && printedText({ ...l, total_g: u.grams })) || `${grams(u.grams)} prévus`) : null))) : null,
    warnings.length ? h("ul", { class: "live-warnings" }, warnings) : null);
}

/** Carte, ou null si aucune imprimante n'imprime et que tout correspond. `link` : pendant une impression, elle ouvre la page
 *  Impressions, où qu'on la touche sauf sur un filament ou un bouton. */
function liveCard(live, refresh, hint, cameraOf, link, redraw) {
  const shown = live.filter((l) => isPrinting(l) || l.doubts.length);
  if (!shown.length) return null;
  const printing = shown.some(isPrinting);
  return h("section", { class: "card live" },
    h("h2", {}, !printing ? "À vérifier" : link ? h("a", { class: "live-link", href: "#/impressions" }, "En ce moment") : "En ce moment"),
    shown.map((l) => printerBlock(l, refresh, cameraOf(l), !link, redraw)),
    hint && printing ? h("p", { class: "hint" }, hint) : null);
}

/** Quelqu'un est en train de taper ou une fenêtre est ouverte : redessiner l'accueil effacerait son travail. */
function busy(root) {
  if (document.querySelector("dialog[open]")) return true;
  if (root.contains(document.activeElement) && /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) return true;
  return root.dataset.touched === "1";
}

/** Une impression à valider est en train d'être corrigée. */
const touch = (e) => { if (e.target.closest(".print-block")) e.currentTarget.dataset.touched = "1"; };

/** Bouton « Impression » de l'accueil : l'impression suivie en cours, plutôt qu'une fenêtre vide où la noter une deuxième fois. */
function showShortcut(root, printing) {
  const link = root.querySelector(".quick-print");
  if (!link) return;
  link.href = printing ? "#/impressions" : "#/impressions?noter=1";
  link.setAttribute("aria-label", printing ? "Impression en cours" : "Noter une impression");
}

/** Écrit sur chaque place de l'accueil ce que l'imprimante y voit. */
function showTrays(root, seen) {
  for (const place of root.querySelectorAll("[data-place]")) {
    const t = seen(place.dataset.place), line = place.querySelector(".slot-seen");
    line.hidden = !t;
    if (t) line.replaceChildren(...[h("span", { class: "slot-seen-by" }, "Imprimante : "), ...trayLine(t)].filter(Boolean));
    if (place.matches(".slot.empty")) {
      const there = t && !t.empty;
      place.classList.toggle("occupied", Boolean(there));
      const name = place.querySelector(".slot-loc").textContent;
      place.setAttribute("aria-label", there ? `${name} : ${trayText(t)}, choisir la bobine` : `${name} : vide, mettre une bobine`);
    }
  }
  // des places vides en une ligne compacte : seulement si l'imprimante n'y voit rien non plus
  for (const group of root.querySelectorAll(".slot-group[data-empty]")) {
    const there = group.querySelector(".occupied"), count = group.querySelector(".slot-count");
    group.classList.toggle("all-empty", !there);
    count.textContent = there ? `0/${group.querySelectorAll("[data-place]").length}` : "vide";
  }
}

/** Humidité de chaque AMS, à côté de son titre. */
function showHumidity(root, live) {
  for (const old of root.querySelectorAll(".slot-humidity")) old.remove();
  for (const [code, percent] of live.flatMap((l) => Object.entries(l.humidity || {}))) {
    const title = root.querySelector(`[data-place="${code}"]`)?.closest(".slot-group")?.querySelector("h2");
    title?.append(h("span", { class: "slot-humidity", role: "img", title: "Humidité de l'AMS", "aria-label": `Humidité de l'AMS : ${percent} %` },
      icon("humidite"), `${percent} %`));
  }
}

/** Emplacement de la carte, tenu à jour ; `prints` : réponse d'api/prints affichée, `refresh` redessine la page,
 *  `hint` : phrase montrée sous une impression en cours ; `withCamera` : page Impressions, avec la caméra. */
export function livePart(root, live, prints, refresh, { hint = null, withCamera = false } = {}) {
  const holder = h("div", { class: "live-holder" });
  const seen = (code) => live.map((l) => l.trays[code]).find(Boolean) || null;
  const cameras = new Map(); // gardées d'un dessin à l'autre : l'image ne clignote pas
  const cameraOf = (l) => {
    if (!withCamera || !l.camera) return null;
    if (!cameras.has(l.camera)) cameras.set(l.camera, cameraView(l.camera));
    return cameras.get(l.camera);
  };
  const mark = () => {
    showTrays(root, seen);
    showHumidity(root, live);
    showShortcut(root, live.some(isPrinting));
    const active = new Set(live.map((l) => l.active).filter(Boolean));
    for (const el of root.querySelectorAll("[data-place]")) el.classList.toggle("feeding", active.has(el.dataset.place));
  };
  const reload = async () => { live = await api.get("api/prints/live"); draw(); };
  let waiting = false;
  const draw = () => {
    if (viewerOpen()) { // redessiner reprendrait la caméra : à la fermeture
      if (!waiting) viewerClosed().then(() => { waiting = false; draw(); });
      waiting = true;
      return;
    }
    const card = liveCard(live, reload, hint, cameraOf, !withCamera, refresh);
    const focused = holder.contains(document.activeElement) ? document.activeElement : null;
    holder.replaceChildren(...(card ? [card] : []));
    if (focused?.isConnected) focused.focus({ preventScroll: true }); // la caméra, gardée d'un dessin à l'autre
    for (const l of live) cameraOf(l)?.start();
    mark();
  };
  draw();
  if (prints.watching) {
    root.addEventListener("input", touch); // la même fonction : ajoutée une seule fois, même si la page est redessinée
    const placed = (list) => JSON.stringify(list.map((l) => l.spools)), shown = placed(live); // bobines notées toutes seules
    const ids = (p) => [...p.pending, ...p.recent].map((x) => `${x.id}${x.status}`).join();
    const timer = setInterval(async () => {
      if (!holder.isConnected) { clearInterval(timer); return; } // autre page, ou page redessinée
      if (document.hidden || viewerOpen()) return;
      try {
        const before = JSON.stringify(live);
        const [next, now] = await Promise.all([api.get("api/prints/live"), api.get("api/prints")]);
        if (!holder.isConnected || viewerOpen()) return;
        live = next;
        if ((ids(now) !== ids(prints) || placed(live) !== shown) && !busy(root)) { clearInterval(timer); await refresh(); return; }
        if (JSON.stringify(live) !== before || live.some(isPrinting)) draw(); // le temps restant avance aussi
      } catch { /* module qui redémarre : on réessaie au tour suivant */ }
    }, EVERY_MS);
  }
  return { el: holder, mark, seen };
}
