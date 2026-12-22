// Clients : champs de la fiche, fenêtre de création ou de modification, choix d'un client avec recherche
// (vente d'une bobine). Le client est facultatif : une vente sans client est « inconnu ».
import { api } from "./api.js";
import { field, formModal, h } from "./ui.js";

/** Champs d'un client ; `prefill` : texte cherché, réparti en prénom et nom (« Jean Dupont »). */
function customerFields(c, prefill = "") {
  const words = prefill.trim().split(/\s+/).filter(Boolean);
  const first = h("input", { type: "text", autocomplete: "off", value: c?.first_name ?? (words.length > 1 ? words[0] : "") });
  const last = h("input", { type: "text", autocomplete: "off", value: c?.last_name ?? (words.length > 1 ? words.slice(1).join(" ") : words[0] || "") });
  const address = h("textarea", { rows: 2 }, c?.address ?? "");
  const email = h("input", { type: "email", autocomplete: "off", value: c?.email ?? "", placeholder: "nom@exemple.ch" });
  const phone = h("input", { type: "tel", autocomplete: "off", value: c?.phone ?? "", placeholder: "+41 79 000 00 00" });
  const note = h("textarea", { rows: 2 }, c?.note ?? "");
  return {
    fields: h("div", { class: "form-grid" },
      field("Prénom", first), field("Nom", last),
      h("div", { class: "span-2" }, field("Adresse", address)),
      field("E-mail", email), field("Téléphone", phone),
      h("div", { class: "span-2" }, field("Note", note)),
      h("p", { class: "hint span-2" }, "Un nom ou un prénom suffit ; le reste est facultatif.")),
    read() {
      const body = { first_name: first.value, last_name: last.value, address: address.value, email: email.value,
        phone: phone.value, note: note.value };
      if (!body.first_name.trim() && !body.last_name.trim()) throw new Error("Indiquez au moins un nom ou un prénom");
      return body;
    },
  };
}

/** Nouveau client (prérempli avec `prefill`) ou modification ; résout le client enregistré, ou null. */
export function openCustomerDialog(c = null, prefill = "") {
  const f = customerFields(c, prefill);
  return formModal(c ? "Modifier le client" : "Nouveau client", f.fields,
    () => (c ? api.put(`api/customers/${c.id}`, f.read()) : api.post("api/customers", f.read())),
    c ? "Enregistrer" : "Ajouter le client");
}

/** Coordonnées en liens à toucher (appel, e-mail) et adresse. */
export function customerContact(c) {
  if (!c.email && !c.phone && !c.address) return null;
  return h("span", { class: "contact-links", translate: "no" },
    c.phone ? h("a", { translate: "no", href: `tel:${c.phone.replace(/[^+\d]/g, "")}` }, "📞 ", c.phone) : null,
    c.email ? h("a", { translate: "no", href: `mailto:${c.email}` }, "✉️ ", c.email) : null,
    c.address ? h("span", { class: "muted address" }, "📍 ", c.address.replace(/\n/g, ", ")) : null);
}

/** Choix du client d'une vente : recherche dans la liste ; « Ajouter « … » comme nouveau client » s'il n'y est pas.
 *  `value()` : identifiant choisi, ou null (client inconnu). */
export function customerPicker(initial = null) {
  let chosen = initial;
  const search = h("input", { type: "search", autocomplete: "off", placeholder: "Rechercher un client (nom, e-mail, téléphone…)",
    "aria-label": "Rechercher un client" });
  const results = h("div", { class: "customer-results", role: "group", "aria-label": "Clients trouvés" });
  const chosenBox = h("div", { class: "customer-chosen" });
  let token = 0;

  async function find() {
    const t = ++token;
    const q = search.value.trim();
    if (!q) { results.replaceChildren(); return; }
    const list = await api.get(`api/customers?q=${encodeURIComponent(q)}`);
    if (t !== token) return;
    results.replaceChildren(
      ...list.slice(0, 6).map((c) => h("button", { type: "button", class: "customer-result", onclick: () => choose(c) },
        h("span", { class: "strong", translate: "no" }, c.name),
        c.email || c.phone ? h("span", { class: "muted", translate: "no" }, ` · ${c.email || c.phone}`) : null)),
      h("button", { type: "button", class: "customer-result add", onclick: async () => {
        const created = await openCustomerDialog(null, q);
        if (created) choose(created);
      } }, `＋ Ajouter « ${q} » comme nouveau client`));
  }
  function choose(c) {
    chosen = c;
    search.value = "";
    results.replaceChildren();
    draw();
  }
  function draw() {
    chosenBox.replaceChildren(chosen
      ? h("div", { class: "customer-chip" }, h("span", { translate: "no" }, `👤 ${chosen.name}`),
        h("button", { type: "button", class: "btn small ghost", onclick: () => { chosen = null; draw(); search.focus(); } }, "Retirer"))
      : h("p", { class: "muted" }, "Aucun client choisi : la vente sera notée « client inconnu »."));
    search.hidden = Boolean(chosen);
  }
  search.addEventListener("input", () => { find().catch(() => {}); });
  // Entrée dans la recherche ne doit pas envoyer le formulaire de la vente
  search.addEventListener("keydown", (e) => { if (e.key === "Enter") e.preventDefault(); });
  draw();
  return {
    el: h("div", { class: "field customer-picker" }, h("span", { class: "field-label" }, "Client (facultatif)"),
      chosenBox, search, results),
    value: () => (chosen ? chosen.id : null),
  };
}
