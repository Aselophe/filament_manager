// « Reprendre ces réglages » d'une impression passée : les réglages du filament, remplis avec les siens, à vérifier avant d'enregistrer.
import { api } from "./api.js";
import { dateTimeFr } from "./format.js";
import { editValues } from "./spec-forms.js";
import { SETTING_FIELDS } from "./specs.js";
import { reusable, reused } from "./print-trace.js";
import { attempt, h, toast } from "./ui.js";

async function openReuse(p, line, values) {
  const nozzle = (await api.get("api/nozzles")).find((n) => n.mounted);
  if (!nozzle) throw new Error("Choisissez d'abord la buse montée, dans Buses");
  const { filament_id: id } = await api.get(`api/spools/${line.spool_id}`);
  const st = (await api.get(`api/filaments/${id}/settings`)).find((s) => s.nozzle_id === nozzle.id);
  if (Object.entries(values).every(([name, v]) => st?.[name] === v)) return toast("Ce sont déjà les réglages de ce filament", "ok");
  const used = p.conditions?.nozzles?.[0]?.mm;
  const saved = await editValues({ title: `Réglages — ${nozzle.label}`, fields: SETTING_FIELDS, values: reused(values, st), placeholders: st?.gamme || null,
    hint: [h("strong", { translate: "no" }, line.label), h("br", {}), `Rempli avec l'impression du ${dateTimeFr(p.ended_at)}. Vérifiez, puis enregistrez : ces valeurs remplaceront les réglages de ce filament.`,
      used && used !== nozzle.diameter_mm ? [" ", `Attention : elle utilisait une buse de ${used} mm.`] : null],
    save: (body) => api.put(`api/filaments/${id}/settings/${nozzle.id}`, body) });
  if (saved) toast("Réglages enregistrés", "ok");
  return saved;
}

/** Bouton, ou null : plusieurs bobines, bobine supprimée, ou rien à reprendre. */
export function reuseButton(p, lines) {
  const [line] = lines;
  if (lines.length !== 1 || !line.spool_id) return null;
  const values = reusable(p.conditions, line.settings);
  return Object.keys(values).length
    ? h("button", { type: "button", class: "btn small", onclick: () => attempt(() => openReuse(p, line, values)) }, "Reprendre ces réglages") : null;
}
