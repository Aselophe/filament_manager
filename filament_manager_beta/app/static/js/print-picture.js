// Images d'une impression, données par Home Assistant : celle du modèle, et la photo de la caméra à la fin.
import { h, modal } from "./ui.js";

/** Petite image de la pièce, ou null ; elle disparaît si elle ne se charge pas. Son nom est écrit à côté. */
export const picture = (url) => (url ? h("img", { class: "print-picture", loading: "lazy", src: url, alt: "", onerror: (e) => e.target.remove() }) : null);

/** Photo de la pièce à la fin, ou null ; la toucher l'agrandit. `small` : à côté d'un texte. */
export function endPhoto(url, name, small = false) {
  if (!url) return null;
  const button = h("button", { type: "button", class: `end-photo${small ? " small" : ""}`, "aria-label": "Agrandir la photo de la pièce", onclick: () =>
    modal(name, () => h("img", { class: "photo-full", src: url, alt: "Photo de la pièce à la fin de l'impression" })) },
  h("img", { loading: "lazy", src: url, alt: "", onerror: () => button.remove() }), small ? null : h("span", { class: "camera-badge" }, "Photo de fin"));
  return button;
}
