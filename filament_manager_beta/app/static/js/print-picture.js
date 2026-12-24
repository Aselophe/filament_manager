// Image du modèle d'une impression (donnée par Home Assistant).
import { h } from "./ui.js";

/** Petite image de la pièce, ou null ; elle disparaît si elle ne se charge pas. Son nom est écrit à côté. */
export const picture = (url) => (url ? h("img", { class: "print-picture", loading: "lazy", src: url, alt: "", onerror: (e) => e.target.remove() }) : null);
