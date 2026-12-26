// Accueil : une impression à valider où tout est sûr tient sur une ligne ; « Modifier » ouvre son formulaire.
import { dateTimeFr } from "./format.js";
import { endPhoto, openPicture } from "./print-picture.js";
import { h, whileBusy } from "./ui.js";

/** `form` : formulaire complet de l'impression `p`, caché derrière la ligne ; `send` l'envoie ; `title` : son nom ; `marks` : ses notes. */
export function plainLine(p, form, send, title, marks) {
  const total = p.lines.reduce((t, l) => t + (l.grams || 0), 0);
  const name = `impression-${p.id}`; // dit de quelle impression est chaque bouton (lecteurs d'écran)
  const edit = h("button", { type: "button", class: "btn small", "aria-describedby": name, onclick: () => {
    line.replaceWith(form);
    form.hidden = false;
    form.dispatchEvent(new Event("input", { bubbles: true })); // en train d'être corrigée : l'accueil ne se redessine plus seul
    form.querySelector("input").focus();
  } }, "Modifier");
  const remove = h("button", { type: "button", class: "btn small primary", "aria-describedby": name,
    onclick: () => whileBusy([edit, remove], send) }, `Retirer ${total} g`);
  form.hidden = true;
  const line = h("div", { class: "print-plain" }, endPhoto(p.photo, p.name || "Impression sans nom", true) || openPicture(p.picture, p.name || "Impression sans nom"),
    h("div", { class: "row-main" }, h("h3", { class: "print-name", id: name }, title), marks,
      h("span", { class: "row-sub" }, p.lines.filter((l) => l.grams).map((l) => l.label).join(" + "), " · ", dateTimeFr(p.ended_at))),
    h("div", { class: "print-plain-actions" }, edit, remove), form);
  return line;
}
