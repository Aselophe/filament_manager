// « Notes » d'une impression : un texte et une évaluation de 1 à 10, facultatifs. À part de l'avis sur un filament (review.js).
import { api } from "./api.js";
import { icon } from "./icons.js";
import { ratingScale } from "./review.js";
import { field, formModal, h, toast } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";
const STAR = "M16 2l4.2 8.9 9.8 1.3-7.1 6.8 1.7 9.7L16 24l-8.6 4.7 1.7-9.7L2 12.2l9.8-1.3z";

/** Étoile avec l'évaluation inscrite dedans. */
function star(score) {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 32 32");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(NS, "path"), text = document.createElementNS(NS, "text");
  path.setAttribute("d", STAR);
  text.setAttribute("x", "16");
  text.setAttribute("y", "21.5");
  text.setAttribute("text-anchor", "middle");
  text.textContent = score;
  svg.append(path, text);
  return svg;
}

const mark = (cls, label, content) => h("span", { class: cls, role: "img", "aria-label": label, title: label }, content);

/** Notes de l'impression `p` : { marks : icône et étoile, text : le texte écrit, button }, tenus à jour sur place. */
export function printNotes(p) {
  const marks = h("span", { class: "print-marks" }), text = h("p", { class: "print-own-note", translate: "no" });
  const button = h("button", { type: "button", class: "btn small", onclick: async () => { if (await openNotes(p)) draw(); } }, "Notes");
  function draw() {
    marks.replaceChildren(...[p.note ? mark("note-mark", "Note écrite", icon("fiche")) : null,
      p.score ? mark("score-mark", `Évaluation : ${p.score} sur 10`, star(p.score)) : null].filter(Boolean));
    marks.hidden = !p.note && !p.score;
    text.textContent = p.note || "";
    text.hidden = !p.note;
  }
  draw();
  return { marks, text, button };
}

async function openNotes(p) {
  const text = h("textarea", { rows: 4, maxlength: 2000, placeholder: "Ex. : un peu de fils, à refaire plus lentement…" });
  text.value = p.note || "";
  const scale = ratingScale(p.score, "Évaluation sur 10", "sans évaluation");
  const done = await formModal("Notes sur l'impression", [
    field("Votre texte (facultatif)", text),
    h("p", { class: "field-label" }, "Évaluation (facultative) ", scale.text), scale.el,
  ], async () => {
    const saved = { note: text.value.trim() || null, score: scale.value() };
    await api.put(`api/prints/${p.id}/note`, saved);
    Object.assign(p, saved);
  });
  if (done) toast("Notes enregistrées", "ok");
  return Boolean(done);
}
