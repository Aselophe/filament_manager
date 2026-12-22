// Codes-barres : lecture par la caméra (BarcodeDetector du navigateur, sinon ZXing embarqué),
// par une photo (ZXing), ou par une douchette USB (champ de recherche) ; suite donnée au code lu.
import { api } from "./api.js";
import { spoolFromCode } from "./labels.js";
import { matcher } from "./text-search.js";
import { attempt, errorLine, go, h, modal, swatch, toast } from "./ui.js";

// ---------- Bibliothèque ZXing (chargée à la première lecture) ----------

let zxingLoading = null;

/** Charge static/vendor/zxing.min.js (UMD, définit window.ZXing) une seule fois. */
function loadZXing() {
  if (window.ZXing) return Promise.resolve(window.ZXing);
  if (!zxingLoading) {
    zxingLoading = new Promise((resolve, reject) => {
      const script = h("script", { src: "static/vendor/zxing.min.js" });
      script.addEventListener("load", () => resolve(window.ZXing));
      script.addEventListener("error", () => {
        zxingLoading = null;
        script.remove();
        reject(new Error("Lecteur de code-barres introuvable"));
      });
      document.head.append(script);
    });
  }
  return zxingLoading;
}

function zxingReader(Z) {
  return new Z.BrowserMultiFormatReader(new Map([[Z.DecodeHintType.TRY_HARDER, true]]));
}

/** Décode le contenu d'un canvas ; null si aucun code n'est reconnu. */
function decodeCanvas(Z, reader, canvas) {
  // seuillage local d'abord, puis global (meilleur sur certaines photos)
  for (const Binarizer of [Z.HybridBinarizer, Z.GlobalHistogramBinarizer]) {
    try {
      const source = new Z.HTMLCanvasElementLuminanceSource(canvas);
      return reader.decodeBitmap(new Z.BinaryBitmap(new Binarizer(source))).getText();
    } catch (e) {
      const notFound = e instanceof Z.NotFoundException || e instanceof Z.ChecksumException
        || e instanceof Z.FormatException;
      if (!notFound) throw e;
    }
  }
  return null;
}

/** Dessine `image` (bitmap ou vidéo) dans un canvas dont le grand côté mesure au plus `max` px. */
function drawScaled(image, width, height, max) {
  const scale = Math.min(1, max / Math.max(width, height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  canvas.getContext("2d", { willReadFrequently: true }).drawImage(image, 0, 0, canvas.width, canvas.height);
  return canvas;
}

/** Décode un code-barres dans une image (photo). Résout avec le texte du code, ou null. */
export async function scanImage(blob) {
  const Z = await loadZXing();
  let bitmap;
  try {
    bitmap = await createImageBitmap(blob);
  } catch {
    throw new Error("Image illisible");
  }
  try {
    const reader = zxingReader(Z);
    // grande taille d'abord (petit code sur la photo), puis réduite (photo floue ou très grande)
    let lastWidth = 0;
    for (const max of [2000, 1000]) {
      const canvas = drawScaled(bitmap, bitmap.width, bitmap.height, max);
      if (canvas.width === lastWidth) continue;
      lastWidth = canvas.width;
      const code = decodeCanvas(Z, reader, canvas);
      if (code) return code;
    }
    return null;
  } finally {
    bitmap.close();
  }
}

// ---------- Fenêtre de lecture ----------

/** Détecteur natif du navigateur s'il reconnaît au moins un format, sinon null. */
async function nativeDetector() {
  if (!("BarcodeDetector" in window)) return null;
  try {
    const formats = await window.BarcodeDetector.getSupportedFormats();
    return formats.length ? new window.BarcodeDetector({ formats }) : null;
  } catch {
    return null;
  }
}

/**
 * Ouvre la fenêtre de lecture : caméra arrière en direct si la page est en HTTPS et la caméra
 * accessible, sinon photo du code-barres. Résout avec le code lu, ou null si l'utilisateur annule.
 */
export async function scanBarcode() {
  let closed = false;
  const cleanups = [];
  const result = await modal("Scanner un code", (close) => {
    const err = errorLine();
    const status = h("p", { class: "hint", role: "status" });
    const video = h("video", { class: "scan-video", hidden: true, muted: true, playsInline: true });
    video.setAttribute("playsinline", "");
    video.setAttribute("muted", "");
    const file = h("input", { type: "file", accept: "image/*", capture: "environment", class: "visually-hidden",
      id: "scan-photo" });
    const photo = h("label", { class: "btn", for: "scan-photo" }, "Prendre une photo du code-barres");

    file.addEventListener("change", async () => {
      const f = file.files[0];
      file.value = "";
      if (!f) return;
      err.show("");
      status.textContent = "Lecture de la photo…";
      try {
        const code = await scanImage(f);
        if (code) close(code);
        else err.show("Aucun code-barres reconnu sur la photo. Reprenez-la plus près, bien éclairée et nette.");
      } catch (e) {
        err.show(e.message || String(e));
      } finally {
        status.textContent = "";
      }
    });

    async function startCamera() {
      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
      } catch {
        status.textContent = "Caméra indisponible ou refusée : prenez une photo du code-barres.";
        return;
      }
      const stop = () => stream.getTracks().forEach((t) => t.stop());
      if (closed) { // fenêtre fermée pendant l'autorisation de la caméra
        stop();
        return;
      }
      cleanups.push(stop);
      video.srcObject = stream;
      video.hidden = false;
      try {
        await video.play();
      } catch {
        // lecture automatique refusée : l'image reste figée, la photo reste possible
      }
      status.textContent = "Visez le code-barres d'une boîte ou l'étiquette d'une bobine.";
      const detector = await nativeDetector();
      const Z = detector ? null : await loadZXing();
      const reader = Z ? zxingReader(Z) : null;
      const tick = async () => {
        if (closed) return;
        let code = null;
        if (video.readyState >= 2 && video.videoWidth) {
          if (detector) {
            const found = await detector.detect(video).catch(() => []);
            code = found.length ? found[0].rawValue : null;
          } else {
            code = decodeCanvas(Z, reader, drawScaled(video, video.videoWidth, video.videoHeight, 1280));
          }
        }
        if (code) close(code);
        else if (!closed) setTimeout(tick, 200);
      };
      tick();
    }

    if (window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
      status.textContent = "Ouverture de la caméra…";
      startCamera().catch((e) => err.show(e.message || String(e)));
    } else {
      status.textContent = "La caméra en direct demande une connexion HTTPS : prenez une photo du code-barres.";
    }
    return h("div", { class: "scan" }, video, status, err, h("div", { class: "actions" }, file, photo));
  });
  closed = true;
  cleanups.forEach((fn) => fn());
  return result;
}

// ---------- Suite donnée à un code lu ----------

/**
 * Étiquette d'une bobine → sa fiche ; code connu → fiche de la référence (avec « Ajouter une bobine ») ;
 * code inconnu → nouvelle référence avec ce code, ou association à une référence existante.
 */
export async function openCode(raw) {
  const code = raw.trim();
  if (!code) return;
  const spoolId = spoolFromCode(code);
  if (spoolId !== null) {
    try {
      await api.get(`api/spools/${spoolId}`);
      go(`#/bobine/${spoolId}`);
    } catch (e) {
      toast(e.status === 404 ? `Bobine n° ${spoolId} introuvable` : e.message || String(e));
    }
    return;
  }
  let found = null;
  try {
    found = await api.get(`api/barcodes?code=${encodeURIComponent(code)}`);
  } catch (e) {
    if (e.status !== 404) {
      toast(e.message || String(e));
      return;
    }
  }
  if (found) {
    go(`#/reference/${found.filament.id}`);
    return;
  }
  const choice = await modal("Code-barres inconnu", (close) => h("div", {},
    h("p", {}, `Code-barres inconnu : ${code}`),
    h("p", { class: "muted" }, "Aucune référence ne porte ce code."),
    h("div", { class: "actions stack" },
      h("button", { type: "button", class: "btn primary", onclick: () => close("new") }, "Nouvelle référence avec ce code"),
      h("button", { type: "button", class: "btn", onclick: () => close("link") }, "Associer à une référence existante"))));
  if (choice === "new") go(`#/reference/nouvelle?barcode=${encodeURIComponent(code)}`);
  else if (choice === "link") await linkToFilament(code);
}

/** Choix d'une référence existante ; lui ajoute le code (PUT complet de la référence). */
async function linkToFilament(code) {
  const filaments = await attempt(() => api.get("api/filaments"));
  if (!filaments) return;
  const linked = await modal("Associer le code à une référence", (close) => {
    const err = errorLine();
    const list = h("ul", { class: "list picker" });
    const search = h("input", { type: "search", "aria-label": "Rechercher une référence",
      placeholder: "Rechercher (marque, modèle, couleur)", autocomplete: "off" });

    async function pick(f) {
      err.show("");
      try {
        await api.put(`api/filaments/${f.id}`, {
          brand_id: f.brand_id, model: f.model, material_id: f.material_id, color_name: f.color_name,
          color_hex: f.color_hex, diameter_mm: f.diameter_mm, nominal_net_g: f.nominal_net_g, note: f.note,
          barcodes: [...f.barcodes, code],
        });
        close(f);
      } catch (e) {
        err.show(e.message || String(e));
      }
    }
    function draw() {
      const matches = matcher(search.value);
      const rows = filaments.filter((f) => matches(f.label));
      list.replaceChildren(...(rows.length
        ? rows.map((f) => h("li", {}, h("button", { type: "button", class: "row picker-row", onclick: () => pick(f) },
          swatch(f.color_hex, "", f.translucent), h("span", { class: "row-title" }, f.label))))
        : [h("li", { class: "muted empty-list" }, filaments.length ? "Aucune référence ne correspond."
          : "Aucune référence pour l'instant.")]));
    }
    search.addEventListener("input", draw);
    draw();
    return h("div", {}, h("p", {}, `Code-barres ${code}`), h("div", { class: "searchbar" }, search), err, list);
  });
  if (linked) {
    toast("Code-barres associé à la référence", "ok");
    go(`#/reference/${linked.id}`);
  }
}

// ---------- Aides pour les listes ----------

/** Bouton « Scanner » : lecture puis suite donnée au code. */
export function scanButton() {
  return h("button", { type: "button", class: "btn", onclick: async () => {
    const code = await attempt(scanBarcode);
    if (code) await openCode(code);
  } }, "Scanner");
}

const SCANNED = /^\d{8,14}$/;

/**
 * Douchette USB : Entrée dans `input` sur un code tout en chiffres (8 à 14) ou une étiquette de bobine ouvre ce code.
 * Une seconde Entrée pendant la recherche est ignorée ; une erreur est signalée par un message.
 */
export function acceptScanner(input) {
  let pending = false;
  input.addEventListener("keydown", async (e) => {
    if (e.key !== "Enter" || !(SCANNED.test(input.value.trim()) || spoolFromCode(input.value) !== null)) return;
    e.preventDefault();
    if (pending) return;
    pending = true;
    try {
      await openCode(input.value);
    } catch (err) {
      toast(err.message || String(err));
    } finally {
      pending = false;
    }
  });
  return input;
}
