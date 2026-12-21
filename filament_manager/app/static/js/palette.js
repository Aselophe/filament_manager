import { currentLang } from "./i18n.js";

// Palette fixe proposée dans le formulaire de référence (ordre d'affichage).
const PALETTE_FR = [
  { name: "Blanc", hex: "#FFFFFF" },
  { name: "Noir", hex: "#000000" },
  { name: "Gris", hex: "#8A8D91" },
  { name: "Argent", hex: "#C0C0C0" },
  { name: "Rouge", hex: "#D32F2F" },
  { name: "Orange", hex: "#F57C00" },
  { name: "Jaune", hex: "#FBC02D" },
  { name: "Or", hex: "#C9A227" },
  { name: "Vert", hex: "#388E3C" },
  { name: "Bleu", hex: "#1976D2" },
  { name: "Violet", hex: "#7B1FA2" },
  { name: "Rose", hex: "#E91E63" },
  { name: "Marron", hex: "#6D4C41" },
  { name: "Beige", hex: "#D7C4A3" },
  { name: "Naturel", hex: "#EDE6D6" },
];

const EN_NAMES = { Blanc: "White", Noir: "Black", Gris: "Grey", Argent: "Silver", Rouge: "Red", Orange: "Orange",
  Jaune: "Yellow", Or: "Gold", Vert: "Green", Bleu: "Blue", Violet: "Purple", Rose: "Pink", Marron: "Brown",
  Beige: "Beige", Naturel: "Natural" };
/** Palette dans la langue de l'interface (le nom choisi est enregistré tel quel). */
export const PALETTE = currentLang() === "en" ? PALETTE_FR.map((c) => ({ ...c, name: EN_NAMES[c.name] || c.name })) : PALETTE_FR;
