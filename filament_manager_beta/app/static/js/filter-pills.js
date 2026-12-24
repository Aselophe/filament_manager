// Filtres en petits boutons : chacun ouvre ses choix juste en dessous, se colore une fois choisi, et sa croix l'enlève.
import { h } from "./ui.js";

let bars = 0;

/** `filters` : [{ key, label, options() → [{ value, text, dot }], round }] ; `round` : ronds à toucher, nom en dessous. `state` est
 *  l'objet des choix ("" = aucun), modifié sur place ; onChange(clé) après chaque choix, avant que les boutons se mettent à jour.
 *  Rend { el, bar (la ligne de boutons), update(), first() }. */
export function filterPills(filters, state, onChange) {
  const id = `filtres-${++bars}`;
  const panel = h("div", { class: "pill-panel", id, role: "group", hidden: true });
  let opened = null;
  const pills = filters.map((filter, i) => {
    const name = h("span", {}, filter.label), value = h("span", { class: "pill-value" });
    const open = h("button", { type: "button", class: "pill-open", id: `${id}-${i}`, "aria-controls": id, onclick: () => (opened === pill ? close() : show(pill)) }, name, value);
    const drop = h("button", { type: "button", class: "pill-drop", id: `${id}-${i}-x`, "aria-label": "Enlever", title: "Enlever",
      "aria-labelledby": `${id}-${i}-x ${id}-${i}`, onclick: () => choose(pill, "") }, "✕");
    const pill = { filter, open, name, value, drop, el: h("span", { class: "pill" }, open, drop) };
    return pill;
  });

  function close(focus = false) {
    if (focus) opened?.open.focus();
    opened = null;
    panel.hidden = true;
    panel.replaceChildren();
    mark();
  }
  function show(pill) {
    opened = pill;
    const { key, label, round, options } = pill.filter, now = chosen(pill)?.value;
    panel.className = `pill-panel${round ? " round" : ""}`;
    panel.setAttribute("aria-label", label);
    panel.replaceChildren(...options().map((o) => h("button", { type: "button", class: "pill-choice", "aria-pressed": String(o.value === now),
      onclick: () => choose(pill, o.value === now ? "" : o.value) }, o.dot, h("span", {}, o.text))));
    panel.hidden = false;
    mark();
    (panel.querySelector('[aria-pressed="true"]') ?? panel.firstElementChild)?.focus({ preventScroll: true });
  }
  function choose(pill, value) {
    state[pill.filter.key] = value;
    onChange(pill.filter.key);
    close();
    update();
    pill.open.focus({ preventScroll: true });
  }
  /** Le choix en cours ; une couleur gardée peut être écrite autrement (« noir » / « Noir »). */
  function chosen({ filter }) {
    const now = String(state[filter.key]).trim().toLowerCase();
    return now ? filter.options().find((o) => o.value.toLowerCase() === now) : undefined;
  }
  const mark = () => pills.forEach((p) => p.open.setAttribute("aria-expanded", String(p === opened)));
  function update() {
    for (const p of pills) {
      const now = chosen(p);
      p.el.classList.toggle("on", Boolean(now));
      p.name.classList.toggle("visually-hidden", Boolean(now)); // remplacé par le choix, mais toujours lu
      p.value.replaceChildren(...(now ? [now.dot, h("span", {}, now.text)].filter(Boolean) : []));
      p.drop.hidden = !now;
      p.el.hidden = !now && !p.filter.options().length;
    }
  }
  const bar = h("div", { class: "pills" }, pills.map((p) => p.el));
  const el = h("div", { class: "print-filters", onkeydown: (e) => {
    if (e.key !== "Escape" || !opened) return;
    e.stopPropagation();
    close(true);
  } }, bar, panel);
  update();
  mark();
  return { el, bar, update: () => { close(); update(); }, first: () => pills[0].open };
}
