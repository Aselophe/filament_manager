// Clients : liste avec recherche ; fiche d'un client (coordonnées, ses achats, modifier, supprimer).
import { api } from "../api.js";
import { chf, dateFr } from "../format.js";
import { customerContact, openCustomerDialog } from "../customers.js";
import { emptyState } from "../icons.js";
import { attempt, confirmBox, go, h, toast } from "../ui.js";

export async function render(root, [id]) {
  if (id === undefined) await renderList(root);
  else await renderCustomer(root, Number(id));
}

const salesText = (c) => (c.sales_count === 0 ? "Aucun achat"
  : c.sales_count === 1 ? `1 bobine achetée · ${chf(c.sales_cents)}` : `${c.sales_count} bobines achetées · ${chf(c.sales_cents)}`);

async function renderList(root) {
  const list = h("ul", { class: "list spool-list" });
  const count = h("p", { class: "muted count" });
  let token = 0;
  async function refresh() {
    const t = ++token;
    const q = search.value.trim();
    const rows = await api.get(`api/customers${q ? `?q=${encodeURIComponent(q)}` : ""}`);
    if (t !== token) return;
    count.textContent = rows.length === 1 ? "1 client" : `${rows.length} clients`;
    list.replaceChildren(...(rows.length ? rows.map((c) => h("li", {}, h("a", { class: "row", href: `#/client/${c.id}` },
      h("span", { class: "customer-avatar", "aria-hidden": "true" }, initials(c)),
      h("span", { class: "row-main" },
        h("span", { class: "row-title", translate: "no" }, c.name),
        h("span", { class: "row-sub" }, salesText(c)),
        c.email || c.phone ? h("span", { class: "row-sub", translate: "no" }, [c.phone, c.email].filter(Boolean).join(" · ")) : null))))
      : [h("li", {}, emptyState("clients", q ? "Aucun client ne correspond." : "Aucun client pour l'instant."))]));
  }
  const search = h("input", { type: "search", placeholder: "Rechercher (nom, e-mail, téléphone, adresse)",
    "aria-label": "Rechercher un client", oninput: () => { refresh().catch(() => {}); } });
  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Clients"),
      h("button", { type: "button", class: "btn primary", onclick: async () => {
        const c = await openCustomerDialog();
        if (c) { toast("Client ajouté", "ok"); go(`#/client/${c.id}`); }
      } }, "Nouveau client")),
    h("p", { class: "hint" }, "Les clients à qui vous vendez des bobines (Sortir du stock → Vendue). Facultatif : une vente peut rester sans client."),
    h("div", { class: "searchbar" }, search),
    count, list);
  await refresh();
}

const initials = (c) => ((c.first_name || "")[0] || "") + ((c.last_name || "")[0] || "") || "?";

async function renderCustomer(root, id) {
  async function draw() {
    const c = await api.get(`api/customers/${id}`);
    root.replaceChildren(
      h("div", { class: "page-head" },
        h("div", { class: "customer-head" }, h("span", { class: "customer-avatar lg", "aria-hidden": "true" }, initials(c)),
          h("div", {}, h("h1", { translate: "no" }, c.name), h("p", { class: "muted" }, salesText(c))))),
      h("section", { class: "card" },
        h("h2", {}, "Coordonnées"),
        customerContact(c) || h("p", { class: "muted" }, "Aucune coordonnée."),
        c.note ? h("p", { class: "order-note", translate: "no" }, c.note) : null,
        h("div", { class: "actions wrap" },
          h("button", { type: "button", class: "btn", onclick: async () => {
            if (await openCustomerDialog(c)) { toast("Client enregistré", "ok"); await attempt(draw); }
          } }, "Modifier"),
          h("button", { type: "button", class: "btn danger", onclick: async () => {
            if (!(await confirmBox(`Supprimer le client « ${c.name} » ? Ses ventes sont gardées, sans client.`, "Supprimer", true))) return;
            await attempt(async () => {
              await api.del(`api/customers/${id}`);
              toast("Client supprimé", "ok");
              go("#/clients");
            });
          } }, "Supprimer"))),
      h("section", { class: "card" },
        h("h2", {}, "Achats"),
        c.sales.length ? h("ul", { class: "list" }, c.sales.map((s) => h("li", {}, h("a", { class: "row", href: `#/bobine/${s.spool_id}` },
          h("span", { class: "row-main" },
            h("span", { class: "row-title" }, s.label),
            h("span", { class: "row-sub" }, `n° ${s.spool_id} · ${dateFr(s.at)}`)),
          h("span", { class: "num strong" }, chf(s.sale_price_cents))))))
          : h("p", { class: "muted" }, "Aucun achat pour l'instant.")),
      h("p", {}, h("a", { href: "#/clients" }, "Tous les clients")));
  }
  await draw();
}
