// Accueil : une impression à valider où tout est sûr tient sur une ligne ; « Modifier » ouvre son formulaire.
import { picture } from "./print-picture.js";
import { h } from "./ui.js";

/** `form` : formulaire complet de l'impression `p`, caché derrière la ligne ; `title` : son nom. */
export function plainLine(p, form, title) {
  const open = () => {
    line.replaceWith(form);
    form.hidden = false;
    form.dispatchEvent(new Event("input", { bubbles: true })); // en train d'être corrigée : l'accueil ne se redessine plus seul
  };
  const total = p.lines.reduce((t, l) => t + (l.grams || 0), 0);
  const edit = h("button", { type: "button", class: "btn small", onclick: () => { open(); form.querySelector("input").focus(); } }, "Modifier");
  const remove = h("button", { type: "button", class: "btn small primary", onclick: () => form.requestSubmit() }, `Retirer ${total} g`);
  form.hidden = true;
  const line = h("div", { class: "print-plain" }, picture(p.picture),
    h("div", { class: "row-main" }, h("h3", { class: "print-name" }, title),
      h("span", { class: "row-sub" }, p.lines.filter((l) => l.grams).map((l) => l.label).join(" + "))),
    h("div", { class: "print-plain-actions" }, edit, remove), form);
  return line;
}
