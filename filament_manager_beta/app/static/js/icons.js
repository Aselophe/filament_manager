// Icônes de l'interface (SVG en ligne, aucune ressource externe) et logo de l'application.
const NS = "http://www.w3.org/2000/svg";

// Tracés 24 × 24, trait de 1.8, extrémités arrondies.
const PATHS = {
  accueil: "M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
  bobines: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm0 5.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7zm0 2.5v2M3 12h2.5M18.5 12H21",
  references: "M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9zM7.5 7.5h.01",
  commandes: "M3 4h2l2.2 11.2a1.5 1.5 0 0 0 1.5 1.3h8.6a1.5 1.5 0 0 0 1.5-1.2L20.5 8H6M9 20.5h.01M17 20.5h.01",
  fiche: "M6 3h8l5 5v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM14 3v5h5M9 13h6M9 17h6",
  buses: "M8 3h8v5H8zM9.5 8h5l-1 6h-3zM12 14v3m-2 4h4",
  reglages: "M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0M14 4v4M8 10v4M16 16v4",
  compta: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  impressions: "M4 3h16M6 3v13M18 3v13M9 3h6v4l-2 2.5h-2L9 7zM9 13h6v3H9zM3 20h18M6 16h12v4H6z",
  parametres: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zm7.4 3a7.4 7.4 0 0 0-.1-1.3l2-1.6-2-3.4-2.4 1a7.6 7.6 0 0 0-2.2-1.3L14.3 2h-4l-.4 2.4a7.6 7.6 0 0 0-2.2 1.3l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2.6l-2 1.6 2 3.4 2.4-1a7.6 7.6 0 0 0 2.2 1.3l.4 2.4h4l.4-2.4a7.6 7.6 0 0 0 2.2-1.3l2.4 1 2-3.4-2-1.6c.1-.4.1-.9.1-1.3z",
  plus: "M5 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2zM12 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2zM19 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2z",
  filtres: "M3 5h18l-7 8.5V19l-4 2v-7.5z",
  ajouter: "M12 5v14M5 12h14",
  clients: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21v-1a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v1M16 3.5a4 4 0 0 1 0 7.5M19 14a5 5 0 0 1 3 4.6V21",
  modifier: "M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16zM13.5 6.5l4 4",
  supprimer: "M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3",
  humidite: "M12 3.5s6 6.3 6 10.7a6 6 0 0 1-12 0C6 9.8 12 3.5 12 3.5z",
  retirer: "M5 12h14",
  fermer: "M6 6l12 12M18 6 6 18",
  "plein-ecran": "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
  scanner: "M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M8 8v8M11 8v8M14 8v8M17 8v8",
};

/** Icône de navigation ou d'action ; `name` est une clé de PATHS. */
export function icon(name, cls = "icon") {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", cls);
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(NS, "path");
  path.setAttribute("d", PATHS[name] || PATHS.plus);
  svg.append(path);
  return svg;
}

/** Logo : une bobine vue de face, le fil qui s'en échappe en dégradé. */
export const LOGO_SVG = `<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#7c6cff"/><stop offset=".55" stop-color="#e0559e"/><stop offset="1" stop-color="#ffa24c"/>
  </linearGradient></defs>
  <rect width="64" height="64" rx="16" fill="url(#lg)"/>
  <circle cx="30" cy="32" r="18" fill="#fff" fill-opacity=".22"/>
  <circle cx="30" cy="32" r="13" fill="none" stroke="#fff" stroke-width="4" stroke-dasharray="3 3.2"/>
  <circle cx="30" cy="32" r="5.5" fill="#fff"/>
  <path d="M43 32c6 0 9 4 9 9s3 9 7 9" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round"/>
</svg>`;

let logoCount = 0;

/** État vide : icône dans un disque, puis le texte (inchangé, lu par les tests et les lecteurs d'écran). */
export function emptyState(name, text) {
  const box = document.createElement("div");
  box.className = "empty-state";
  const disc = document.createElement("span");
  disc.className = "empty-icon";
  disc.append(icon(name));
  const p = document.createElement("p");
  p.className = "muted";
  p.textContent = text;
  box.append(disc, p);
  return box;
}

/** Logo dans un élément (barre latérale, en-tête). */
export function logo(cls = "logo") {
  const span = document.createElement("span");
  span.className = cls;
  // identifiant de dégradé propre à chaque logo : un logo masqué (barre latérale sur téléphone)
  // ne doit pas priver les autres de leur dégradé
  const id = `lg${++logoCount}`;
  span.innerHTML = LOGO_SVG.replace('id="lg"', `id="${id}"`).replace("url(#lg)", `url(#${id})`);
  return span;
}
