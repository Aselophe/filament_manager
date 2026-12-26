// Images d'une impression, données par Home Assistant : celle du modèle, et la photo de la caméra à la fin.
import { fullIcon, fullImage } from "./fullscreen.js";
import { h } from "./ui.js";

/** Petite image de la pièce, ou null ; elle disparaît si elle ne se charge pas. Son nom est écrit à côté. */
export const picture = (url) => (url ? h("img", { class: "print-picture", loading: "lazy", src: url, alt: "", onerror: (e) => e.target.remove() }) : null);

/** La même, à toucher pour la voir en plein écran ; `large` : dans une ligne dépliée de l'historique. */
export function openPicture(url, name, large = false) {
  if (!url) return null;
  const button = h("button", { type: "button", class: `picture-open${large ? " large" : ""}`, title: "Plein écran", "aria-label": "Voir l'image en plein écran",
    onclick: () => fullImage(name, url, "Image de la pièce", true) },
  h("img", { class: "print-picture", loading: "lazy", src: url, alt: "", onerror: () => button.remove() }), fullIcon());
  return button;
}

/** Photo de la pièce à la fin, ou null ; la toucher la montre en plein écran. `small` : à côté d'un texte. */
export function endPhoto(url, name, small = false) {
  if (!url) return null;
  const button = h("button", { type: "button", class: `end-photo${small ? " small" : ""}`, title: "Plein écran", "aria-label": "Agrandir la photo de la pièce",
    onclick: () => fullImage(name, url, "Photo de la pièce à la fin de l'impression") },
  h("img", { loading: "lazy", src: url, alt: "", onerror: () => button.remove() }), small ? null : h("span", { class: "camera-badge" }, "Photo de fin"), fullIcon());
  return button;
}
