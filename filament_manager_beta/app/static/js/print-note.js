// « Noter une impression » : à la main, ou d'après le fichier du logiciel d'impression, lu ici sans être envoyé.
import { api } from "./api.js";
import { isPrinting } from "./print-live.js";
import { linesEditor, usableSpools } from "./print-lines.js";
import { resultChoice } from "./print-results.js";
import { readPrintFile } from "./slicer-file.js";
import { errorLine, field, formModal, h, select, toast } from "./ui.js";

const base = (material) => (material || "").trim().toUpperCase().split(/[\s-]/)[0];
const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const gap = (a, b) => (a && /^#[0-9a-f]{6}$/i.test(b || "") ? Math.hypot(...rgb(a).map((v, i) => v - rgb(b)[i])) : 0);
const FAR = 120; // couleurs trop différentes pour proposer la bobine

/** Bobine probable d'un filament du fichier : en place sur une imprimante, même matière, couleur la plus proche ; ou null. */
export function suggestSpool(filament, spools, taken = new Set()) {
  if (!filament.type) return null;
  const close = spools.filter((s) => /^(AMS|EXT)/.test(s.location) && !taken.has(s.id) && base(s.material) === base(filament.type))
    .map((s) => ({ s, d: gap(filament.color, s.color_hex) })).sort((a, b) => a.d - b.d);
  return close.length && close[0].d <= FAR ? close[0].s : null;
}

/** Ouvre la fenêtre ; vrai si une impression a été enregistrée. */
export async function openNoteDialog() {
  const [spools, printers, live] = await Promise.all([usableSpools(), api.get("api/printers"), api.get("api/prints/live")]);
  const followed = live.filter(isPrinting);
  const total = h("p", { class: "muted num" });
  const editor = linesEditor(spools, (g) => { total.textContent = g ? `Total : ${g} g` : ""; });
  const nameIn = h("input", { type: "text", autocomplete: "off", maxlength: 200 });
  const printerSel = printers.length > 1 ? select(printers.map((p) => [p.id, p.name]), printers[0].id) : null;
  const result = resultChoice();
  const err = errorLine();
  const plateHolder = h("div", {});

  const fill = (plate) => {
    editor.clear();
    const taken = new Set();
    for (const f of plate.filaments) {
      const s = suggestSpool(f, spools, taken);
      if (s) taken.add(s.id);
      editor.add({ place: null, choose: true, spool_id: s?.id, grams: f.grams === null ? null : Math.round(f.grams), mm: f.grams === null ? f.mm : null,
        color_hex: f.color, sub: f.type ? `Dans le fichier : ${f.type}` : "Dans le fichier" });
    }
  };
  const fileIn = h("input", { type: "file", accept: ".gcode,.3mf,.bgcode,.gco,.g", onchange: async () => {
    const [file] = fileIn.files;
    if (!file) return;
    err.show("");
    plateHolder.replaceChildren();
    try {
      const { name, plates } = await readPrintFile(file);
      nameIn.value = name;
      if (plates.length > 1) {
        const sel = select(plates.map((p, i) => [i, `Plateau n° ${p.index}`]), 0);
        sel.addEventListener("change", () => fill(plates[Number(sel.value)]));
        plateHolder.append(field("Plateau imprimé", sel));
      }
      fill(plates[0]);
    } catch (ex) { err.show(ex.message); }
  } });
  editor.add({ place: null, grams: null });

  const done = await formModal("Noter une impression", [
    followed.length ? h("p", { class: "tray-seen" }, "Pour une autre impression : celle en cours est déjà suivie et apparaîtra ici à la fin.") : null,
    field("Fichier d'impression (facultatif)", fileIn,
      "Remplit les grammes. Fichier .gcode, .gcode.3mf ou .bgcode de votre logiciel d'impression ; il est lu ici, jamais envoyé."),
    err, plateHolder,
    field("Nom (facultatif)", nameIn),
    printerSel ? field("Imprimante", printerSel) : null,
    h("div", { class: "field" }, h("span", { class: "field-label" }, "Bobines utilisées"), editor.el,
      h("button", { type: "button", class: "btn small", onclick: () => editor.add({ place: null, grams: null }) }, "Ajouter une bobine"), total),
    result.el,
  ], () => api.post("api/prints", { name: nameIn.value, printer_id: printerSel ? Number(printerSel.value) : null, lines: editor.read(),
    failed: result.failed() }),
  "Retirer du stock");
  if (done) toast("Impression notée", "ok");
  return Boolean(done);
}
