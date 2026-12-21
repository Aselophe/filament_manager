// Buses : liste, ajout, modification, suppression, choix de la buse montée.
import { api } from "../api.js";
import { parseDecimal } from "../parse.js";
import {
  attempt, confirmBox, field, formModal, go, h, numberInput, readNumber, select, toast,
} from "../ui.js";
import { emptyState } from "../icons.js";

const DIAMETERS = ["0.2", "0.4", "0.6", "0.8"];

export async function render(root) {
  const [nozzles, types] = await Promise.all([api.get("api/nozzles"), api.get("api/nozzle-types")]);
  const reload = () => go("#/buses");
  const mounted = nozzles.find((n) => n.mounted);

  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, "Buses"),
      h("button", { type: "button", class: "btn primary", onclick: () => openForm(null, nozzles, types, reload) },
        "Nouvelle buse")),
    h("p", { class: "muted" }, mounted
      ? `Buse montée : ${mounted.label}. Le tableau de bord et les fiches affichent les réglages pour cette buse.`
      : "Aucune buse montée : choisissez la buse montée sur l'imprimante avec « Monter »."),
    nozzles.length
      ? h("ul", { class: "list card-list" }, nozzles.map((n) => nozzleRow(n, nozzles, types, reload)))
      : h("section", { class: "card" }, emptyState("buses", "Aucune buse enregistrée.")));
}

function nozzleRow(n, nozzles, types, reload) {
  const buttons = [];
  if (!n.mounted) {
    buttons.push(h("button", { type: "button", class: "btn small primary", onclick: () => attempt(async () => {
      await api.post(`api/nozzles/${n.id}/mount`);
      toast(`Buse montée : ${n.label}`, "ok");
      reload();
    }) }, "Monter"));
  }
  buttons.push(
    h("button", { type: "button", class: "btn small", onclick: () => openForm(n, nozzles, types, reload) }, "Modifier"),
    h("button", { type: "button", class: "btn small danger", onclick: async () => {
      const ok = await confirmBox(
        `Supprimer la buse « ${n.label} » ? Les réglages d'impression liés à cette buse seront aussi supprimés.`,
        "Supprimer", true);
      if (!ok) return;
      await attempt(async () => {
        await api.del(`api/nozzles/${n.id}`);
        toast("Buse supprimée", "ok");
        reload();
      });
    } }, "Supprimer"));
  return h("li", { class: `nozzle${n.mounted ? " is-mounted" : ""}` },
    h("div", { class: "row-main" },
      h("span", { class: "row-title" }, n.label),
      n.mounted ? h("span", { class: "badge" }, "Montée") : null,
      n.note ? h("span", { class: "row-sub" }, n.note) : null),
    h("div", { class: "row-actions" }, buttons));
}

async function openForm(nozzle, nozzles, types, reload) {
  if (!types.length) {
    toast("Aucun type de buse : ajoutez-en dans les Paramètres.");
    return;
  }
  const brands = [...new Set(nozzles.map((n) => n.brand).filter(Boolean))].sort((a, b) => a.localeCompare(b, "fr"));
  const brandList = h("datalist", { id: "nozzle-brands" }, brands.map((b) => h("option", { value: b })));
  const diamList = h("datalist", { id: "nozzle-diameters" }, DIAMETERS.map((d) => h("option", { value: d })));
  const brandIn = h("input", { type: "text", list: "nozzle-brands", autocomplete: "off", value: nozzle?.brand ?? "" });
  const typeSel = select(types.map((t) => [t.id, t.name]), nozzle ? nozzle.type_id : types[0].id);
  const diamIn = numberInput(nozzle ? String(nozzle.diameter_mm) : "", "0.4");
  diamIn.setAttribute("list", "nozzle-diameters");
  const noteIn = h("textarea", { rows: 2 }, nozzle?.note ?? "");

  const saved = await formModal(nozzle ? "Modifier la buse" : "Nouvelle buse", [
    field("Marque", brandIn),
    field("Type", typeSel, "Liste modifiable dans les Paramètres."),
    field("Diamètre (mm)", diamIn, "Par exemple 0,2 · 0,4 · 0,6 · 0,8"),
    field("Note", noteIn),
    brandList, diamList,
  ], () => {
    const brand = brandIn.value.trim();
    if (!brand) throw new Error("Indiquez la marque de la buse");
    const diameter = readNumber(diamIn, parseDecimal, "Diamètre");
    if (diameter === null || diameter <= 0) throw new Error("Diamètre : nombre positif attendu");
    const body = { brand, type_id: Number(typeSel.value), diameter_mm: diameter, note: noteIn.value.trim() || null };
    return nozzle ? api.put(`api/nozzles/${nozzle.id}`, body) : api.post("api/nozzles", body);
  });
  if (saved) {
    toast(nozzle ? "Buse enregistrée" : "Buse ajoutée", "ok");
    reload();
  }
}
