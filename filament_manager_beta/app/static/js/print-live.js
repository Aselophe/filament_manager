// « En ce moment » (accueil) : impression en cours, bobine insuffisante, place qui ne correspond pas. Relu toutes les trente
// secondes tant que l'accueil est affiché.
import { api } from "./api.js";
import { grams } from "./format.js";
import { h, swatch, toast, whileBusy } from "./ui.js";

const EVERY_MS = 30_000;

/** Phrase d'un doute : ce que l'imprimante voit, ce qui est noté. */
export function doubtText(d) {
  const noted = `« ${d.label} » y est notée.`;
  if (d.kind === "vide") return `${d.place} : l'imprimante voit la place vide, ${noted}`;
  if (d.kind === "inconnue") return `${d.place} : l'imprimante y voit une bobine${d.seen_type ? ` (${d.seen_type})` : ""}, aucune n'est notée.`;
  if (d.kind === "matiere") return `${d.place} : l'imprimante y voit du ${d.seen_type}, ${noted}`;
  return `${d.place} : l'imprimante y voit une autre couleur, ${noted}`;
}

const isPrinting = (l) => l.status === "printing" || l.status === "paused";

function progressBar(percent) {
  const p = Math.max(0, Math.min(100, Math.round(percent)));
  return h("span", { class: "bar", role: "progressbar", "aria-label": "Avancement", "aria-valuenow": p, "aria-valuemin": 0, "aria-valuemax": 100 },
    h("span", { class: "bar-fill", style: { width: `${p}%` } }));
}

function printerBlock(l, refresh) {
  const doubt = (d) => {
    const ok = h("button", { type: "button", class: "btn small", onclick: () => whileBusy([ok], async () => {
      await api.post("api/prints/doubts/ok", { key: d.key });
      toast("Noté : plus d'avertissement pour cette place", "ok");
      await refresh();
    }) }, "C'est normal");
    return h("li", { class: "live-warning" },
      d.kind === "couleur" && d.seen_color ? swatch(d.seen_color, "dot") : null,
      h("span", {}, doubtText(d)), ok);
  };
  const warnings = [...l.short.map((s) => h("li", { class: "live-warning strong" },
    h("span", {}, `Bobine insuffisante : il faut ${grams(s.grams)} de « ${s.label} », il en reste ${grams(s.remaining_g)}.`))),
  ...l.doubts.map(doubt)];
  return h("div", { class: "live-block" },
    h("p", { class: "live-head" }, h("strong", { translate: "no" }, isPrinting(l) ? l.name || l.printer : l.printer),
      isPrinting(l) ? h("span", { class: "muted" }, l.status === "paused" ? "en pause" : null,
        l.name ? [l.status === "paused" ? " · " : null, h("span", { translate: "no" }, l.printer)] : null) : null,
      isPrinting(l) && l.progress !== null ? h("span", { class: "num strong live-percent" }, `${Math.round(l.progress)} %`) : null),
    isPrinting(l) && l.progress !== null ? progressBar(l.progress) : null,
    warnings.length ? h("ul", { class: "live-warnings" }, warnings) : null);
}

/** Carte, ou null si aucune imprimante n'imprime et que tout correspond. */
function liveCard(live, refresh) {
  const shown = live.filter((l) => isPrinting(l) || l.doubts.length);
  if (!shown.length) return null;
  return h("section", { class: "card live" }, h("h2", {}, shown.some(isPrinting) ? "En ce moment" : "À vérifier"),
    shown.map((l) => printerBlock(l, refresh)));
}

/** Quelqu'un est en train de taper ou une fenêtre est ouverte : redessiner l'accueil effacerait son travail. */
function busy(root) {
  if (document.querySelector("dialog[open]")) return true;
  if (root.contains(document.activeElement) && /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) return true;
  return root.dataset.touched === "1";
}

/** Emplacement de la carte, tenu à jour ; `prints` : réponse d'api/prints affichée, `refresh` redessine l'accueil. */
export function livePart(root, live, prints, refresh) {
  const holder = h("div", { class: "live-holder" });
  const mark = () => {
    const active = new Set(live.map((l) => l.active).filter(Boolean));
    for (const el of root.querySelectorAll("[data-place]")) el.classList.toggle("feeding", active.has(el.dataset.place));
  };
  const reload = async () => { live = await api.get("api/prints/live"); draw(); };
  const draw = () => {
    const card = liveCard(live, reload);
    holder.replaceChildren(...(card ? [card] : []));
    mark();
  };
  draw();
  if (prints.watching) {
    root.addEventListener("input", (e) => { if (e.target.closest(".print-block")) root.dataset.touched = "1"; });
    const ids = (p) => [...p.pending, ...p.recent].map((x) => `${x.id}${x.status}`).join();
    let seen = false;
    const timer = setInterval(async () => {
      if (holder.isConnected) seen = true;
      else if (seen) { clearInterval(timer); return; } // autre page
      if (document.hidden) return;
      try {
        const before = JSON.stringify(live);
        const [next, now] = await Promise.all([api.get("api/prints/live"), api.get("api/prints")]);
        if (!holder.isConnected) return;
        live = next;
        if (ids(now) !== ids(prints) && !busy(root)) { clearInterval(timer); await refresh(); return; }
        if (JSON.stringify(live) !== before) draw();
      } catch { /* module qui redémarre : on réessaie au tour suivant */ }
    }, EVERY_MS);
  }
  return { el: holder, mark };
}
