// Typographie française à l'affichage : espaces insécables devant « : ; ? ! % » », après « « », dans les nombres
// et devant leur unité, pour qu'un signe ou « 000 g » ne se retrouve jamais seul au début d'une ligne.

const NBSP = "\u00a0";

/** Texte à afficher, avec ses espaces insécables. Ne pas l'utiliser pour une valeur enregistrée. */
export function nbsp(text) {
  return text.replace(/« /g, `«${NBSP}`)
    .replace(/ (?=[»:;?!%](?:\s|[).,…]|$))/g, NBSP)
    .replace(/(\d) (?=\d{3}(?!\d))/g, `$1${NBSP}`)
    .replace(/(\d) (?=(?:g|kg|mm|°C|CHF|€|£|\$)(?![\wÀ-ÿ]))/g, `$1${NBSP}`)
    .replace(/(n°|×) (?=\d)/g, `$1${NBSP}`);
}
