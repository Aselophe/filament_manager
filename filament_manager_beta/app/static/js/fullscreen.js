// Plein écran d'une image ou de la caméra : une seule fenêtre pour tout.
import { icon } from "./icons.js";
import { h } from "./ui.js";

const WIDE = 1.2; // largeur sur hauteur : au-delà, l'image est tournée sur un téléphone tenu droit

const shown = () => document.querySelector("dialog.viewer[open]");

/** Une image ou la caméra est-elle en plein écran ? La page derrière attend alors pour se redessiner. */
export const viewerOpen = () => Boolean(shown());

/** Résout à la fermeture du plein écran, ou tout de suite s'il n'y en a pas. */
export const viewerClosed = () => new Promise((done) => { if (viewerOpen()) shown().addEventListener("close", () => done(), { once: true }); else done(); });

/** Montre `media` sur tout l'écran ; là où le navigateur refuse (iPhone), sur toute la fenêtre de l'application.
 *  `wide` : plus large que haut ; `light` : fond clair ; `onclose` : pour reprendre `media` avant qu'il disparaisse. */
export function fullView(title, media, { wide = false, light = false, onclose = null } = {}) {
  const stage = h("div", { class: `viewer-stage${wide ? " wide" : ""}${light ? " light" : ""}` },
    h("div", { class: "viewer-media" }, media),
    h("button", { type: "button", class: "viewer-close", "aria-label": "Fermer", autofocus: true, onclick: () => close() }, icon("fermer")));
  const dlg = h("dialog", { class: "viewer", "aria-label": title }, stage);
  let done = false, entered = false;
  const close = () => {
    if (done) return;
    done = true;
    document.removeEventListener("fullscreenchange", left);
    onclose?.();
    if (document.fullscreenElement === stage) document.exitFullscreen().catch(() => {});
    dlg.close();
    dlg.remove();
  };
  // « retour » d'Android ou Échap sort du plein écran : la fenêtre se ferme en même temps
  const left = () => { if (document.fullscreenElement === stage) entered = true; else if (entered) close(); };
  dlg.addEventListener("cancel", (e) => { e.preventDefault(); close(); });
  document.addEventListener("fullscreenchange", left);
  document.body.append(dlg);
  dlg.showModal();
  stage.requestFullscreen?.().catch(() => {}); // refusé : la fenêtre suffit
  return { stage, close };
}

/** Une image en plein écran. */
export function fullImage(title, src, alt, light = false) {
  const img = h("img", { src, alt, onload: () => view.stage.classList.toggle("wide", img.naturalWidth > img.naturalHeight * WIDE) });
  const view = fullView(title, img, { light });
}

/** Icône posée dans un coin d'une image qui s'agrandit. */
export const fullIcon = () => h("span", { class: "full-icon", "aria-hidden": "true" }, icon("plein-ecran"));
