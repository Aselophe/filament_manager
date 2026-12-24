// Gammes (marque + modèle + matière) avec leur fiche fabricant et leurs réglages par
// buse, repris par chaque couleur sauf ses propres valeurs.
import { api } from "../api.js";
import { SETTING_FIELDS, SPEC_FIELDS } from "../specs.js";
import { editValues, settingsLine, specList } from "../spec-forms.js";
import { attempt, confirmBox, h, swatch, toast } from "../ui.js";
import { emptyState } from "../icons.js";
import { lineWarningsCard } from "../warnings.js";

/** Lien vers la page d'une gamme. */
export function lineHref(l) {
  return `#/gamme?${new URLSearchParams({ brand_id: l.brand_id, material_id: l.material_id, model: l.model })}`;
}

/** Nom d'une gamme sans la marque : son modèle, ou sa matière quand le filament n'a pas de modèle (« ASA »). */
export function lineName(l) {
  return l.model || l.material;
}

export async function render(root, _params, query) {
  if (query.brand_id) return renderLine(root, query);
  return renderList(root);
}

function plural(n, one, many) {
  return `${n} ${n > 1 ? many : one}`;
}

async function renderList(root) {
  const lines = await api.get("api/lines");
  const brands = [];
  for (const l of lines) {
    if (!brands.length || brands.at(-1).name !== l.brand) brands.push({ name: l.brand, lines: [] });
    brands.at(-1).lines.push(l);
  }
  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Réglages d'impression")),
    h("p", { class: "hint" }, "Une gamme = une marque, un modèle (s'il y en a un) et une matière. Sa fiche fabricant et ses réglages "
      + "par buse valent pour toutes ses couleurs ; chaque couleur peut en changer depuis sa fiche."),
    ...(brands.length ? brands.map((b) => h("section", { class: "card" },
      h("h2", {}, b.name),
      h("ul", { class: "list" }, b.lines.map((l) => {
        const own = l.colors.filter((c) => c.own_spec_count || c.own_settings_count).length;
        const sub = [l.spec_count ? `Fiche : ${plural(l.spec_count, "valeur", "valeurs")}` : "Fiche vide",
          l.settings_count ? plural(l.settings_count, "buse réglée", "buses réglées") : null,
          own ? `${plural(own, "couleur", "couleurs")} avec ses valeurs` : null].filter(Boolean).join(" · ");
        return h("li", {}, h("a", { class: "row line-row", href: lineHref(l) },
          h("span", { class: "row-main" },
            h("span", { class: "row-title" }, lineName(l), l.model ? h("span", { class: "muted" }, ` ${l.material}`) : null),
            h("span", { class: "row-sub" }, sub)),
          h("span", { class: "line-swatches" }, l.colors.slice(0, 8).map((c) => swatch(c.color_hex, "", c.translucent)))));
      }))))
      : [h("section", { class: "card" }, emptyState("reglages", "Aucune référence pour l'instant."))]));
}

async function renderLine(root, query) {
  const key = { brand_id: Number(query.brand_id), material_id: Number(query.material_id), model: query.model || "" };
  const qs = new URLSearchParams(key);
  async function draw() {
    const [d, nozzles, warningsCard] = await Promise.all([api.get(`api/lines/detail?${qs}`), api.get("api/nozzles"),
      lineWarningsCard(key, reload)]);
    root.replaceChildren(
      h("div", { class: "page-head" }, h("h1", {}, `${d.brand} ${lineName(d)}`)),
      h("p", { class: "muted" }, `${d.material} · ${plural(d.colors.length, "couleur", "couleurs")} · `,
        h("a", { href: "#/reglages" }, "Toutes les gammes")),
      specCard(d),
      settingsCard(d, nozzles),
      warningsCard,
      colorsCard(d));
  }
  async function reload() {
    const y = window.scrollY;
    await attempt(draw);
    window.scrollTo(0, y);
  }

  function specCard(d) {
    return h("section", { class: "card" },
      h("h2", {}, "Fiche fabricant"),
      specList(d.spec, null, false) || h("p", { class: "muted" }, "Rien de renseigné."),
      h("div", { class: "actions" }, h("button", { type: "button", class: "btn", onclick: async () => {
        const saved = await editValues({ title: `Fiche fabricant — ${d.brand} ${lineName(d)}`, fields: SPEC_FIELDS,
          values: d.spec, hint: "Valeurs de la bobine ou de la fiche technique, pour toutes les couleurs. Champ vide = non renseigné.",
          save: (body) => api.put("api/lines/spec", { ...key, ...body }) });
        if (saved) { toast("Fiche enregistrée", "ok"); await reload(); }
      } }, "Modifier")),
      h("p", { class: "hint" }, "Ce qui ne dépend pas de la buse : plages de température, ventilateur, séchage…"));
  }

  function settingsCard(d, nozzles) {
    const byNozzle = new Map(d.settings.map((s) => [s.nozzle_id, s]));
    const ordered = [...nozzles].sort((a, b) => Number(b.mounted) - Number(a.mounted));
    return h("section", { class: "card" },
      h("h2", {}, "Réglages par buse"),
      ordered.length ? h("ul", { class: "list settings-list" }, ordered.map((n) => {
        const st = byNozzle.get(n.id);
        return h("li", { class: "setting-row" },
          h("div", { class: "row-main" },
            h("span", { class: "row-title" }, n.label, n.mounted ? h("span", { class: "badge" }, "Montée") : null),
            (st && settingsLine(st, false)) || h("span", { class: "muted" }, "Aucun réglage"),
            st?.note ? h("span", { class: "row-sub" }, st.note) : null),
          h("div", { class: "row-actions" },
            h("button", { type: "button", class: "btn small", onclick: async () => {
              const saved = await editValues({ title: `Réglages — ${n.label}`, fields: SETTING_FIELDS, values: st,
                hint: "Pour toutes les couleurs de la gamme. Champ vide = non renseigné.",
                save: (body) => api.put(`api/lines/settings/${n.id}`, { ...key, ...body }) });
              if (saved) { toast("Réglages enregistrés", "ok"); await reload(); }
            } }, st ? "Modifier" : "Saisir"),
            st ? h("button", { type: "button", class: "btn small danger", onclick: async () => {
              if (!(await confirmBox(`Supprimer les réglages de la gamme pour la buse « ${n.label} » ?`, "Supprimer", true))) return;
              await attempt(async () => {
                await api.del(`api/lines/settings/${n.id}?${qs}`);
                toast("Réglages supprimés", "ok");
                await reload();
              });
            } }, "Supprimer") : null));
      })) : h("p", { class: "muted" }, "Aucune buse enregistrée. ", h("a", { href: "#/buses" }, "Ajouter une buse")),
      h("p", { class: "hint" }, "Ce que vous avez réglé ou calibré pour chaque buse : températures, vitesse, facteur K, débit."));
  }

  function colorsCard(d) {
    return h("section", { class: "card" },
      h("h2", {}, "Couleurs"),
      h("ul", { class: "list" }, d.colors.map((c) => {
        const own = [c.own_spec_count ? `fiche ${c.own_spec_count}` : null,
          c.own_settings_count ? plural(c.own_settings_count, "buse", "buses") : null].filter(Boolean);
        return h("li", {}, h("a", { class: "row line-color", href: `#/reference/${c.id}` },
          swatch(c.color_hex, "", c.translucent),
          h("span", { class: "row-main" }, h("span", { class: "row-title" }, c.color_name),
            h("span", { class: "row-sub" }, own.length ? `Avec ses propres valeurs : ${own.join(" · ")}` : "Reprend la gamme"))));
      })),
      h("p", { class: "hint" }, "Touchez une couleur pour changer une valeur pour elle seule."));
  }

  await draw();
}
