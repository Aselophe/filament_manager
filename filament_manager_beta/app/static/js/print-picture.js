// Image du modèle d'une impression, et caméra de l'imprimante (données par Home Assistant).
import { h } from "./ui.js";

const CAMERA_EVERY_MS = 10_000;
const CAMERA_RETRY_MS = 30_000;

/** Petite image de la pièce, ou null ; elle disparaît si elle ne se charge pas. Son nom est écrit à côté. */
export const picture = (url) => (url ? h("img", { class: "print-picture", loading: "lazy", src: url, alt: "", onerror: (e) => e.target.remove() }) : null);

/** Caméra : une image toutes les dix secondes, tant qu'elle est affichée. { el, start } : `start` après l'avoir mise dans la page. */
export function cameraView(url) {
  let running = false;
  const img = h("img", { alt: "", hidden: true });
  const text = h("p", { class: "hint" }, "Caméra : chargement…");
  const el = h("div", { class: "live-camera", role: "group", "aria-label": "Caméra" }, img, text);
  const again = (ms) => setTimeout(next, ms);
  function next() {
    if (!el.isConnected) { running = false; return; } // autre page, ou impression finie
    if (document.hidden) { again(CAMERA_EVERY_MS); return; }
    img.src = `${url}?t=${Date.now()}`;
  }
  img.addEventListener("load", () => { img.hidden = false; text.hidden = true; again(CAMERA_EVERY_MS); });
  img.addEventListener("error", () => {
    img.hidden = true; // l'image d'avant ferait croire que la caméra marche
    text.hidden = false;
    text.textContent = "La caméra ne répond pas pour l'instant.";
    again(CAMERA_RETRY_MS);
  });
  return { el, start() { if (!running) { running = true; setTimeout(next); } } };
}
