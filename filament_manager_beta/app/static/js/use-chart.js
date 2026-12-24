// Fiche de la bobine : courbe du consommé (grammes à gauche, % du départ à droite), un point par relevé enregistré.
import { niceScale } from "./chart.js";
import { dateTimeFr, grams } from "./format.js";
import { h, setText, svg } from "./ui.js";

const LABEL_W = 48, LABEL_YEAR_W = 60; // place d'une date sous la courbe, sans et avec son année
const HEIGHT = 200;
const PAD = { left: 54, right: 44, top: 12, bottom: 36 };

/** Nombre avec une décimale au plus : 32.5, 40. */
const short = (v) => Number(v.toFixed(1));

// ---------- Calculs purs ----------

/** Consommé total à chaque relevé. Un restant corrigé à la hausse le fait redescendre. */
export function usePoints(events, initialG) {
  return events.map((e) => {
    const used = initialG - e.remaining_g;
    return { at: e.at, grams: used, pct: (used / initialG) * 100 };
  });
}

/** Échelle en % ronds, avec les grammes de chaque ligne ; 5 % au moins, pour ne pas grossir quelques grammes. */
export function useScale(points, initialG) {
  const { max, ticks } = niceScale(Math.max(5, ...points.map((p) => p.pct)));
  return { max, ticks: ticks.map((pct) => ({ pct, grams: (pct * initialG) / 100 })) };
}

/** Abscisses entre x0 et x1, selon la date et l'heure ; au milieu si tous les relevés ont la même. */
export function useXs(points, x0, x1) {
  const times = points.map((p) => Date.parse(`${p.at}Z`)); // heure écrite, sans saut au changement d'heure
  const start = Math.min(...times), span = Math.max(...times) - start;
  return times.map((t) => (span ? x0 + ((t - start) / span) * (x1 - x0) : (x0 + x1) / 2));
}

/** Rangs des points dont la date s'écrit : le dernier, le premier, puis ceux qui gardent `gap` avec les autres. */
export function labelled(xs, gap) {
  const kept = [];
  for (const i of new Set([xs.length - 1, 0, ...xs.keys()])) {
    if (kept.every((k) => Math.abs(xs[k] - xs[i]) >= gap)) kept.push(i);
  }
  return kept.sort((a, b) => a - b);
}

/** Rang du point le plus proche de (x, y) ; la date compte plus que la hauteur : on vise surtout de gauche à droite. */
export function nearest(spots, x, y) {
  const far = spots.map((p) => Math.hypot((p.x - x) * 4, p.y - y));
  return far.indexOf(Math.min(...far));
}

// ---------- Dessin ----------

/** La courbe et le relevé choisi en clair (le dernier d'abord) ; null sans relevé. */
export function useChart(events, initialG) {
  if (!events.length) return null;
  const points = usePoints(events, initialG);
  const scale = useScale(points, initialG);
  const years = new Set(points.map((p) => p.at.slice(0, 4))).size > 1;
  let picked = points.length - 1;
  const box = h("div", { class: "chart-box" });
  const detail = h("p", { class: "chart-detail" });

  function draw() {
    const width = Math.max(240, box.clientWidth);
    const right = width - PAD.right, base = HEIGHT - PAD.bottom;
    const y = (pct) => base - (Math.max(0, pct) / scale.max) * (base - PAD.top);
    const spots = useXs(points, PAD.left + 8, right - 8).map((x, i) => ({ x, y: y(points[i].pct) }));
    const pick = (e) => {
      const r = box.getBoundingClientRect();
      const i = nearest(spots, e.clientX - r.left, e.clientY - r.top);
      if (i !== picked) { picked = i; draw(); }
    };
    const text = (x, ty, anchor, value) => svg("text", { class: "tick", x, y: ty, "text-anchor": anchor }, value);
    const many = (right - PAD.left) / points.length < 14; // points serrés : plus petits, sans contour qui couperait la courbe
    const p = points[picked];
    setText(detail, `${dateTimeFr(p.at)} · ${grams(p.grams)} · ${short(p.pct)} %`);
    box.replaceChildren(svg("svg", { class: "chart", width, height: HEIGHT, viewBox: `0 0 ${width} ${HEIGHT}`, role: "img",
      "aria-label": "Consommé, en grammes et en %", onclick: pick,
      onpointermove: (e) => { if (e.pointerType === "mouse") pick(e); } },
    scale.ticks.map((t) => [
      svg("line", { class: t.pct ? "grid" : "axis", x1: PAD.left, x2: right, y1: y(t.pct), y2: y(t.pct) }),
      text(PAD.left - 6, y(t.pct) + 4, "end", Number.isInteger(short(t.grams)) ? grams(t.grams) : `${short(t.grams)} g`),
      text(right + 6, y(t.pct) + 4, "start", `${short(t.pct)} %`)]).flat(),
    svg("line", { class: "use-guide", x1: spots[picked].x, x2: spots[picked].x, y1: PAD.top, y2: base }),
    svg("polyline", { class: "use-line", points: spots.map((s) => `${s.x},${s.y}`).join(" ") }),
    // le relevé choisi en dernier : jamais caché par ses voisins
    [...spots.filter((_, i) => i !== picked), spots[picked]].map((s) =>
      svg("circle", { class: many && s !== spots[picked] ? "use-dot small" : "use-dot", cx: s.x, cy: s.y,
        r: s === spots[picked] ? 7 : many ? 2.5 : 5 })),
    labelled(spots.map((s) => s.x), years ? LABEL_YEAR_W : LABEL_W).map((i) => {
      const [day, time] = dateTimeFr(points[i].at).split(" ");
      return [text(spots[i].x, base + 16, "middle", years ? day.replace(/\d\d(\d\d)$/, "$1") : day.slice(0, 5)),
        text(spots[i].x, base + 30, "middle", time)];
    }).flat()));
  }

  // dessin une fois la carte dans la page (largeur connue), puis à chaque changement de largeur
  let lastW = 0;
  const observer = new ResizeObserver(() => {
    if (!box.isConnected) { observer.disconnect(); return; }
    if (box.clientWidth && box.clientWidth !== lastW) { lastW = box.clientWidth; draw(); }
  });
  observer.observe(box);
  return h("div", { class: "use-chart" }, h("h3", {}, "Consommé"), box, detail);
}
