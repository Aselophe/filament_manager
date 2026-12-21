// Fenêtre « Ajouter / Modifier une alerte » : que surveiller (une matière ou une référence), seuil et unité,
// phrase de contrôle en direct (« Prévenu quand… Aujourd'hui : … »). Partagée par Paramètres et la fiche
// d'une référence.
import { alertRule, currentText, materialColors, previewAlert } from "./alerts.js";
import { api } from "./api.js";
import { parseGrams } from "./parse.js";
import { field, formModal, h, numberInput, select } from "./ui.js";

const UNITS = [["neuves", "bobines neuves"], ["g", "grammes"]];
let radioSeq = 0;

/**
 * Ouvre la fenêtre ; `alert` : alerte existante à modifier ; `filament_id` : nouvelle alerte pré-remplie
 * sur cette référence. Renvoie l'alerte enregistrée, ou null si annulée.
 */
export async function openAlertDialog({ alert = null, filament_id = null } = {}) {
  const [materials, filaments, summaries] = await Promise.all(
    [api.get("api/materials"), api.get("api/filaments"), api.get("api/filaments/summary")]);
  const byName = (a, b) => a[1].localeCompare(b[1], "fr");
  const materialSel = select([["", "Choisir…"], ...materials.map((m) => [m.id, m.name]).sort(byName)],
    alert?.material_id ?? "");
  const filamentSel = select([["", "Choisir…"], ...filaments.map((f) => [f.id, f.label]).sort(byName)],
    alert?.filament_id ?? filament_id ?? "");
  const unitSel = select(UNITS, alert?.unit ?? "neuves");
  // couleur facultative d'une alerte de matière : couleurs des références de cette matière
  const colorSel = h("select");
  function fillColors() {
    const current = colorSel.options.length ? colorSel.value : (alert?.color_name ?? "");
    const colors = materialColors(summaries, materialSel.value);
    if (current && !colors.some((c) => c.toLowerCase() === current.toLowerCase())) colors.push(current);
    colorSel.replaceChildren(...[["", "Toutes les couleurs"], ...colors.map((c) => [c, c])]
      .map(([v, t]) => h("option", { value: v }, t)));
    const match = colors.find((c) => c.toLowerCase() === current.toLowerCase());
    colorSel.value = match ?? "";
  }
  fillColors();
  const thresholdIn = numberInput(alert ? String(alert.threshold) : "", "2");

  const group = `cible-${++radioSeq}`;
  const radio = (value, label, checked) => {
    const input = h("input", { type: "radio", name: group, value, checked });
    return [input, h("label", { class: "radio" }, input, label)];
  };
  const onMaterial = alert ? alert.material_id !== null : !filament_id;
  const [materialRadio, materialLabel] = radio("material", "Une matière", onMaterial);
  const [filamentRadio, filamentLabel] = radio("filament", "Une référence", !onMaterial);
  const materialField = field("Matière", materialSel, "Toutes les marques de cette matière comptent.");
  const colorField = field("Couleur (facultatif)", colorSel, "Sans couleur : toute la matière.");
  const filamentField = field("Référence", filamentSel);
  const preview = h("p", { class: "alert-preview", "aria-live": "polite" });

  function read() {
    const threshold = parseGrams(thresholdIn.value);
    return {
      material_id: materialRadio.checked && materialSel.value ? Number(materialSel.value) : null,
      filament_id: filamentRadio.checked && filamentSel.value ? Number(filamentSel.value) : null,
      color_name: materialRadio.checked && colorSel.value ? colorSel.value : null,
      unit: unitSel.value,
      threshold: Number.isInteger(threshold) && threshold >= 1 ? threshold : null,
    };
  }

  function update() {
    materialField.hidden = !materialRadio.checked;
    colorField.hidden = !materialRadio.checked;
    filamentField.hidden = !filamentRadio.checked;
    const body = read();
    const p = previewAlert(body, summaries, materials);
    if (!p) {
      preview.replaceChildren("Choisissez quoi surveiller et un seuil (nombre entier, 1 ou plus).");
      preview.className = "alert-preview muted";
      return;
    }
    preview.className = `alert-preview${p.triggered ? " is-triggered" : ""}`;
    preview.replaceChildren(
      `Prévenu quand il restera ${alertRule(body)} de ${p.target_label}. `,
      h("strong", {}, `Aujourd'hui : ${currentText(body.unit, p.current)}, `
        + (p.triggered ? "alerte déclenchée." : "pas d'alerte.")));
  }
  materialSel.addEventListener("change", fillColors); // avant update : nouvelles couleurs, choix gardé s'il existe
  for (const el of [materialRadio, filamentRadio, materialSel, colorSel, filamentSel, unitSel]) {
    el.addEventListener("change", update);
  }
  thresholdIn.addEventListener("input", update);
  update();

  const content = [
    h("fieldset", { class: "radios" }, h("legend", { class: "field-label" }, "Que surveiller ?"),
      materialLabel, filamentLabel),
    materialField,
    colorField,
    filamentField,
    h("div", { class: "alert-rule" },
      field("Prévenir quand il reste moins de", thresholdIn),
      field("Unité", unitSel)),
    preview,
  ];
  const title = alert ? "Modifier l'alerte" : "Ajouter une alerte";
  return formModal(title, content, async () => {
    const body = read();
    if (!body.material_id && !body.filament_id) throw new Error("Choisissez une matière ou une référence");
    if (!body.threshold) throw new Error("Seuil : nombre entier, 1 ou plus");
    return alert ? api.put(`api/stock-alerts/${alert.id}`, body) : api.post("api/stock-alerts", body);
  });
}
