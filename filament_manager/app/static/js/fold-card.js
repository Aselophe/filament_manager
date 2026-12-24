// Carte repliable : seul son titre se voit, un toucher l'ouvre ou la ferme (Paramètres, Comptabilité).
import { h } from "./ui.js";

/** Rend `card` repliable ; `onToggle(ouverte)` à chaque changement. Renvoie le bouton du titre. */
export function foldCard(card, open, onToggle) {
  const h2 = card.querySelector("h2");
  const button = h("button", { type: "button", class: "fold-head" }, h2.textContent);
  const show = (on) => {
    card.classList.toggle("open", on);
    button.setAttribute("aria-expanded", String(on));
  };
  card.classList.add("fold-card");
  h2.replaceChildren(button);
  card.prepend(h2); // le titre reste le premier enfant de la carte (le reste est masqué quand elle est repliée)
  show(open);
  button.addEventListener("click", () => {
    const on = !card.classList.contains("open");
    show(on);
    onToggle(on);
  });
  return button;
}
