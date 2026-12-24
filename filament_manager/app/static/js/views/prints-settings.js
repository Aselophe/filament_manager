// Paramètres > Suivi des impressions : appareil Home Assistant de chaque imprimante, retrait automatique, messages.
import { api } from "../api.js";
import { currentLang } from "../i18n.js";
import { attempt, field, h, select, setText, toast } from "../ui.js";

const MODES = [["auto", "Retirer les grammes tout seul"], ["proposer", "Me demander avant de retirer"]];
const MESSAGES = [["off", "Aucun"], ["manque", "Bobine insuffisante"], ["tout", "Bobine insuffisante et fin d'impression"]];
const ROLES = [["state", "État"], ["progress", "Avancement"], ["job", "Nom du fichier"], ["filament", "Filament utilisé"]];

/** Ce que l'imprimante donnera, en une phrase. */
export function givesText(found, sensors) {
  if (!found) return null;
  if (found.bambu) return "Donne le poids de chaque bobine.";
  if (!sensors.state) return "État de l'impression introuvable : choisissez-le dans les capteurs lus.";
  return sensors.filament ? "Donne le filament utilisé, converti en grammes si c'est une longueur."
    : "Ne donne pas le filament utilisé : à la fin, vous tapez les grammes.";
}

function printerField(printer, answer, others) {
  const watch = printer.watch;
  const options = [["", "Non suivie"], ...answer.printers.filter((f) => !others.has(f.id)).map((f) => [f.id, f.name])];
  // appareil enregistré : gardé dans la liste même si Home Assistant ne le propose pas ou plus
  if (watch && !options.some(([v]) => v === watch.device)) options.push([watch.device, "Appareil choisi"]);
  const sel = select(options, watch?.device ?? "");
  const hint = h("span", { class: "hint" });
  const sensorsHolder = h("div", {});
  let chosen = watch?.sensors ?? null;

  const save = () => attempt(async () => {
    await api.put(`api/printers/${printer.id}/watch`, { device: sel.value || null, sensors: chosen });
    toast("Paramètres enregistrés", "ok");
  });
  function draw() {
    const found = answer.printers.find((f) => f.id === sel.value);
    const sensors = { ...found?.sensors, ...chosen };
    setText(hint, givesText(found, sensors) || "");
    hint.hidden = !hint.textContent;
    sensorsHolder.replaceChildren(...(found && !found.bambu ? [h("details", { class: "fold" }, h("summary", {}, "Capteurs lus"),
      ROLES.map(([role, label]) => {
        const s = select([["", "Aucun"], ...found.choices.filter((c) => c.roles.includes(role)).map((c) => [c.entity, c.name])], sensors[role] ?? "");
        s.addEventListener("change", async () => {
          chosen = { ...chosen, [role]: s.value || null };
          await save();
          setText(hint, givesText(found, { ...found.sensors, ...chosen }));
        });
        return field(label, s);
      }))] : []));
  }
  sel.addEventListener("change", async () => { chosen = null; draw(); await save(); });
  draw();
  return h("div", { class: "watch-printer" }, field(printer.name, sel), hint, sensorsHolder);
}

export function printsSettingsCard(app) {
  const holder = h("div", {}, h("p", { class: "hint" }, "Recherche de vos imprimantes…"));
  // demandé à part : Home Assistant peut être lent à répondre, la page ne l'attend pas
  const draw = async () => {
    const [answer, printers] = await Promise.all([api.get("api/printers/found"), api.get("api/printers")]);
    const others = (p) => new Set(printers.filter((x) => x !== p && x.watch).map((x) => x.watch.device));
    const watched = printers.some((p) => p.watch);
    const text = !answer.available ? "Home Assistant ne répond pas : vos imprimantes ne peuvent pas être proposées."
      : answer.printers.length ? "Choisissez l'appareil Home Assistant de chaque imprimante."
        : "Aucune imprimante 3D trouvée dans Home Assistant. Vous pouvez noter vos impressions vous-même, à la main ou avec leur fichier.";
    holder.replaceChildren(h("p", { class: "hint" }, text),
      ...(answer.printers.length || watched ? printers.map((p) => printerField(p, answer, others(p))) : []),
      h("a", { class: "text-link", href: "#/impressions" }, "Page Impressions"));
  };
  draw().catch((e) => holder.replaceChildren(h("p", { class: "hint" }, e.message)));

  const setting = (key, options) => {
    const sel = select(options, app[key]);
    sel.addEventListener("change", () => attempt(async () => {
      await api.put("api/settings", { [key]: sel.value, notify_lang: currentLang() });
      toast("Paramètres enregistrés", "ok");
    }));
    return sel;
  };
  return h("section", { class: "card" }, h("h2", {}, "Suivi des impressions"), holder,
    field("À la fin d'une impression", setting("print_mode", MODES),
      "Tout seul : réussie, ratée ou arrêtée, c'est retiré aussitôt, et vous pouvez toujours corriger. En cas de doute sur la bobine ou le poids, l'accueil vous demande."),
    field("Messages sur mon appareil", setting("print_notify", MESSAGES),
      "Envoyés à l'appareil choisi dans « Alertes de stock » ; rien si aucun n'est choisi."));
}
