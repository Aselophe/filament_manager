// Recherche de texte : tous les mots doivent être trouvés, dans n'importe quel ordre, sans tenir compte des
// accents, des majuscules ni de la forme des apostrophes. Même règle que app/text_search.py (serveur).

const NUMBER = /(?:n[°º]|#)\s*(\d{1,9})[.,;]?(?!\S)/g;

/** « Vert Forêt » → « vert foret ». */
export function fold(text) {
  return String(text ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/’/g, "'").replace(/œ/g, "oe").replace(/ß/g, "ss");
}

/** Prépare la recherche `q` ; renvoie trouve(champs, numéro). « n° 12 » et « #12 » ne visent que le numéro ;
 *  un nombre seul est cherché dans les textes, ou doit être exactement le numéro. */
export function matcher(q) {
  const needle = fold(q);
  const numbers = [...needle.matchAll(NUMBER)].map((m) => Number(m[1]));
  const words = needle.replace(NUMBER, " ").split(/\s+/).filter(Boolean);
  return (fields, number = null) => {
    if (numbers.some((n) => n !== number)) return false;
    const hay = fields.map(fold).join(" ");
    return words.every((w) => hay.includes(w) || (number !== null && w === String(number)));
  };
}
