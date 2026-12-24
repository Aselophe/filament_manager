// Explication d'un chiffre ou d'une liste, repliée : elle ne prend de place que si on la demande.
import { h } from "./ui.js";

export const explain = (title, ...texts) => h("details", { class: "fold explain" }, h("summary", {}, title),
  texts.map((t) => h("p", { class: "hint" }, t)));
