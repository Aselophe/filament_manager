// Menu d'une liste simple (marque, matière, fournisseur) avec un bouton « + » : créer l'élément manquant sans
// quitter le formulaire ni perdre ce qui y est déjà saisi.
import { api } from "./api.js";
import { icon } from "./icons.js";
import { field, formModal, h, toast } from "./ui.js";

/** `sel` : menu [id, nom] ; `path` : liste à compléter ; `addLabel` : « Nouvelle marque ». */
export function selectWithAdd(label, sel, path, addLabel) {
  const add = h("button", { type: "button", class: "btn add-option", title: addLabel, onclick: async () => {
    const name = h("input", { type: "text", autocomplete: "off" });
    const created = await formModal(addLabel, field("Nom", name), () => {
      if (!name.value.trim()) throw new Error("Indiquez un nom");
      return api.post(path, { name: name.value.trim() });
    }, "Ajouter");
    if (!created) return;
    sel.append(h("option", { value: String(created.id) }, created.name));
    sel.value = String(created.id);
    sel.dispatchEvent(new Event("change"));
    toast(`« ${created.name} » ajouté à la liste`, "ok");
  } }, icon("ajouter"), h("span", { class: "visually-hidden" }, addLabel));
  const box = field(label, sel);
  const row = h("div", { class: "select-add" });
  sel.before(row);
  row.append(sel, add);
  return box;
}
