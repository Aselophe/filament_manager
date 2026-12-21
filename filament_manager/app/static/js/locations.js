// Emplacements de l'installation (AMS, supports externes, Stock, emplacements de stock), lus une fois
// depuis api/locations puis gardés en mémoire ; à recharger après une modification dans Paramètres.
import { api } from "./api.js";

let cache = [];

/** Charge (ou recharge avec force) la liste des emplacements ; renvoie la liste. */
export async function loadLocations(force = false) {
  if (force || !cache.length) cache = await api.get("api/locations");
  return cache;
}

/** Nom affiché d'un code d'emplacement (« AMS 1 · 2 », « Cave ») ; le code lui-même s'il est inconnu. */
export function locationLabel(code) {
  return cache.find((l) => l.code === code)?.label ?? code ?? "—";
}

/** Place d'imprimante (AMS ou support externe) : une bobine au plus. */
export function isPrinterLocation(code) {
  const kind = cache.find((l) => l.code === code)?.kind;
  return kind === "ams" || kind === "external";
}

/** Options [code, nom] pour une liste déroulante ; printer=false : seulement Stock et emplacements de stock. */
export function locationOptions({ printer = true } = {}) {
  return cache.filter((l) => printer || (l.kind !== "ams" && l.kind !== "external")).map((l) => [l.code, l.label]);
}
