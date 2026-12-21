// Coordonnées d'un fournisseur et suivi des colis : liens à toucher (site, appel, e-mail, suivi).
import { h } from "./ui.js";

/** Site, téléphone et e-mail en liens à toucher (ouvrir le site, appeler, écrire). */
export function contactLinks(s, prefix = "") {
  const site = s[`${prefix}website`];
  const phone = s[`${prefix}phone`];
  const email = s[`${prefix}email`];
  if (!site && !phone && !email) return null;
  return h("span", { class: "contact-links", translate: "no" },
    site ? h("a", { href: site, target: "_blank", rel: "noopener" }, "🌐 ", site.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/$/, "")) : null,
    phone ? h("a", { href: `tel:${phone.replace(/[^+\d]/g, "")}` }, "📞 ", phone) : null,
    email ? h("a", { href: `mailto:${email}` }, "✉️ ", email) : null);
}

