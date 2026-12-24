// « Changer la bobine » d'une impression déjà retirée du stock : une autre a servi que celle notée.
import { api } from "./api.js";
import { grams } from "./format.js";
import { errorLine, field, formModal, h, select, toast } from "./ui.js";

const onPrinter = (s) => /^(AMS|EXT)/.test(s.location);

/** Bobines à proposer à la place de `old` (absente si elle a été supprimée) : les plus ressemblantes d'abord, les terminées à la fin. */
export function sortChoices(spools, old) {
  const rank = (s) => (s.status === "terminee" ? 8 : 0) + (old && s.filament_id !== old.filament_id ? 2 : 0)
    + (old && s.material_id !== old.material_id ? 2 : 0) + (onPrinter(s) ? 0 : 1);
  return spools.filter((s) => s.id !== old?.id && ["neuve", "entamee", "terminee"].includes(s.status))
    .sort((a, b) => rank(a) - rank(b) || a.label.localeCompare(b.label, "fr") || a.id - b.id);
}

/** Restant d'une bobine avant et après la correction. */
export function changeText(s) {
  if (s.before_g !== s.after_g) return `${grams(s.before_g)} → ${grams(s.after_g)}`;
  return s.since === "finie" && !s.after_g ? "terminée, reste à 0 g" : `reste à ${grams(s.after_g)}`;
}

/** Ouvre la fenêtre pour l'impression `p`, dont les bobines `lines` ont servi ; vrai si une bobine a été changée. */
export async function openSpoolChange(p, lines) {
  const spools = await api.get("api/spools?status=@all");
  const preview = h("div", { class: "spool-change" }), err = errorLine();
  const name = (l) => (l.spool_id ? `${l.label} · n° ${l.spool_id}` : l.label);
  const lineSel = lines.length > 1 ? select(lines.map((l) => [l.id, `${name(l)} · ${grams(l.removed_g || l.grams)}`]), lines[0].id) : null;
  const spoolSel = select([], "");
  const line = () => lines.find((l) => !lineSel || String(l.id) === lineSel.value);
  let also = new Set(), asked = 0;

  const url = () => `api/prints/${p.id}/lines/${line().id}/spool`;

  function draw(out) {
    const focused = preview.contains(document.activeElement) ? document.activeElement.value : null;
    preview.replaceChildren(...[h("ul", { class: "list" }, out.spools.map((s) => h("li", { class: "row" }, h("span", { class: "row-main" },
      h("span", { class: "row-title" }, `${s.label} · n° ${s.id}`), h("span", { class: "row-sub num", role: "status" }, changeText(s)),
      s.since === "notee" ? h("label", { class: "check" }, h("input", { type: "checkbox", value: s.id, checked: also.has(s.id), onchange: (e) => {
        if (e.target.checked) also.add(s.id); else also.delete(s.id);
        look();
      } }), "Corriger aussi le restant noté depuis") : null)))),
    out.spools.some((s) => s.since === "notee") ? h("p", { class: "hint" }, "Bobine pesée depuis : ne cochez pas, son restant est déjà juste. Cochez après un « −50 g » ou un poids estimé.") : null,
    out.missing ? h("p", { class: "print-warning" }, `Il manque ${grams(out.missing)} sur la nouvelle bobine selon l'appli : elle sera à vérifier.`) : null].filter(Boolean));
    if (focused) preview.querySelector(`input[value="${focused}"]`)?.focus();
  }
  async function look() {
    const mine = ++asked;
    err.show("");
    if (!spoolSel.value) { preview.replaceChildren(); return; }
    const query = new URLSearchParams([["spool_id", spoolSel.value], ...[...also].map((id) => ["also", id])]);
    try {
      const out = await api.get(`${url()}?${query}`);
      if (mine === asked) draw(out);
    } catch (ex) {
      if (mine !== asked) return;
      preview.replaceChildren();
      err.show(ex.message);
    }
  }
  function fill() {
    also = new Set();
    const old = spools.find((s) => s.id === line().spool_id);
    spoolSel.replaceChildren(...[["", "Choisir la bobine…"], ...sortChoices(spools, old).map((s) =>
      [s.id, `${s.label} · n° ${s.id}${s.status === "terminee" ? " · Terminée" : ""}`])].map(([v, t]) => h("option", { value: v }, t)));
    look();
  }
  lineSel?.addEventListener("change", fill);
  spoolSel.addEventListener("change", () => { also = new Set(); look(); });
  fill();

  const done = await formModal("Changer la bobine", [
    lineSel ? field("Bobine notée par erreur", lineSel) : h("p", {}, "Notée : ", h("strong", {}, name(lines[0])), ` · ${grams(lines[0].removed_g || lines[0].grams)}`),
    field("Bobine qui a vraiment servi", spoolSel), preview, err,
  ], () => {
    if (!spoolSel.value) throw new Error("Choisissez la bobine qui a servi");
    return api.post(url(), { spool_id: Number(spoolSel.value), also: [...also] });
  }, "Changer la bobine");
  if (done) toast("Bobine changée", "ok");
  return Boolean(done);
}
