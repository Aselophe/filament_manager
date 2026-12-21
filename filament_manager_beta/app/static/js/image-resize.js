// Photo réduite sur le téléphone avant l'envoi (1600 px au plus, JPEG) : envoi plus rapide, moins de travail
// pour Home Assistant. Si le navigateur ne sait pas lire l'image (format inconnu), le fichier d'origine est envoyé.
const MAX_SIDE = 1600;

/** Dimensions réduites (côté le plus long ≤ max), arrondies ; inchangées si déjà assez petites. */
export function fitSize(width, height, max = MAX_SIDE) {
  const scale = Math.min(1, max / Math.max(width, height));
  return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

/** Blob JPEG réduit, ou le fichier d'origine si la réduction est impossible ou inutile. */
export async function shrinkPhoto(file) {
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const { width, height } = fitSize(bitmap.width, bitmap.height);
    if (width === bitmap.width && file.size < 1024 * 1024) return file;
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff"; // JPEG sans transparence : fond blanc plutôt que noir
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(bitmap, 0, 0, width, height);
    bitmap.close?.();
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
    return blob ? new File([blob], "photo.jpg", { type: "image/jpeg" }) : file;
  } catch {
    return file;
  }
}
