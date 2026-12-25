// Fenêtres rapides d'une place d'AMS ou d'un support externe (accueil) : y mettre une bobine, la changer,
// la remettre au stock, la marquer terminée, retirer ce qui vient d'être imprimé. Sans quitter l'accueil.
import { api } from "./api.js";
import { grams } from "./format.js";
import { isPrinterLocation, loadLocations, locationLabel } from "./locations.js";
import { emptyPicks, matchesPicks, pickOptions, pickValue, togglePick } from "./pick-filters.js";
import { matcher } from "./text-search.js";
import { attempt, confirmBox, h, modal, swatch, toast } from "./ui.js";
import { icon } from "./icons.js";
import { trayLine } from "./print-live.js";
import { emptyCheck } from "./empty-check.js";
import { minusControls } from "./minus.js";
import { avoid, reviewBadges } from "./review.js";
import { toCheck } from "./spool-state.js";
import { settingList, specList } from "./spec-forms.js";
import { remindWarnings } from "./warnings.js";

const ring = (s, size = "sm") => h("span", { class: `ring ${size}`, style: `--p: ${Math.max(0, Math.min(100, s.percent || 0))}%` },
  swatch(s.color_hex, size === "sm" ? "" : "lg", s.translucent));

/** Bobines qu'on peut mettre dans une place : neuves et entamées, pas sorties ; entamées d'abord (à finir),
 *  puis même référence que la bobine actuelle, puis par nom. */
async function candidates(location, current) {
  const rows = await api.get("api/spools");
  const usable = rows.filter((s) => !s.exit_at && (s.status === "neuve" || s.status === "entamee") && s.location !== location);
  // entamées d'abord (à finir), puis rangées avant celles déjà sur l'imprimante, puis même référence que l'actuelle
  const rank = (s) => (avoid(s.usage_status) ? 100 : 0) + (s.status === "entamee" ? 0 : 10) + (isPrinterLocation(s.location) ? 4 : 0)
    + (current && s.filament_id === current.filament_id ? 0 : 1);
  return usable.sort((a, b) => rank(a) - rank(b) || a.label.localeCompare(b.label, "fr") || a.id - b.id);
}

const ALL = Symbol("toutes"); // pastille « Toutes » de l'état

const FINISHED = "terminee"; // réponse de chooseStorage : la bobine n'est pas rangée, elle est finie

/** Où ranger une bobine qui quitte l'imprimante : Stock et les emplacements de stock (Paramètres > Mon
 *  installation) ; sans autre emplacement, elle va au Stock sans question. À 0 g selon l'appli : « Elle est finie » est aussi
 *  proposé. Résout le code choisi, FINISHED, ou null si la fenêtre est fermée. */
async function chooseStorage(spool) {
  const places = (await loadLocations()).filter((l) => l.kind === "stock" || l.kind === "storage");
  const unsure = toCheck(spool);
  if (places.length <= 1 && !unsure) return places[0]?.code || "STOCK";
  return modal(`Où ranger ${spool.label} ?`, (close) => h("div", { class: "sheet-body" },
    h("p", { class: "hint" }, unsure ? "0 g selon l'appli. S'il en reste, choisissez où la ranger."
      : `Il reste ${grams(spool.remaining_g)} (${spool.percent} %).`),
    h("div", { class: "store-choices" }, places.map((l) => h("button", { type: "button", class: "sheet-action store-choice",
      onclick: () => close(l.code) }, icon(l.kind === "stock" ? "bobines" : "accueil"), h("span", {}, l.label))),
    unsure ? h("button", { type: "button", class: "sheet-action store-choice danger", onclick: () => close(FINISHED) },
      icon("supprimer"), h("span", {}, "Elle est finie")) : null)));
}

/** Applique la réponse de chooseStorage ; résout ce qui est dit ensuite de la bobine. */
async function takeAway(spool, place) {
  if (place === FINISHED) {
    await api.post(`api/spools/${spool.id}/finish`, {});
    return "bobine terminée";
  }
  await api.put(`api/spools/${spool.id}/location`, { location: place });
  return `bobine rangée (${locationLabel(place)})`;
}

/** Range la bobine de `slot` : demande où, puis libère la place. Résout true si c'est fait, null si la fenêtre est fermée. */
export async function storeSpool(slot, spool) {
  const place = await chooseStorage(spool);
  if (!place) return null;
  toast(`${slot.label} libéré : ${await takeAway(spool, place)}`, "ok");
  return true;
}

/** Confirmation de « Terminée » : quelle bobine, ce qu'il en reste (mise en garde s'il en reste), où la
 *  retrouver ; « Ranger plutôt » si elle n'est pas finie. Résout "terminer", "ranger" ou null. */
function confirmFinish(s, slot) {
  const left = s.remaining_g > 0;
  return modal("Bobine terminée ?", (close) => h("div", { class: "sheet-body" },
    h("div", { class: "sheet-spool" }, ring(s, "md"),
      h("div", { class: "row-main" },
        h("span", { class: "row-title" }, s.label),
        h("span", { class: "row-sub" }, `n° ${s.id} · ${slot.label}`))),
    left ? h("p", { class: "finish-warning" },
      `Il reste encore ${grams(s.remaining_g)} (${s.percent} %) selon l'appli. Si elle n'est pas vide, rangez-la plutôt.`) : null,
    h("p", {}, `Le restant passe à 0 g et ${slot.label} se libère.`),
    h("p", { class: "hint" }, "Par erreur ? Retrouvez-la dans Bobines, État « Terminée », et corrigez son restant."),
    h("div", { class: "actions wrap finish-actions" },
      h("button", { type: "button", class: "btn", onclick: () => close(null) }, "Annuler"),
      left ? h("button", { type: "button", class: "btn", onclick: () => close("ranger") }, "Ranger plutôt") : null,
      h("button", { type: "button", class: "btn primary danger-fill", onclick: () => close("terminer") }, "Oui, elle est finie"))));
}

/** « Mettre une bobine » dans `slot` (vide ou à remplacer). `seen` : ce que l'imprimante y voit, ou null ; les bobines qui y
 *  ressemblent sont alors en tête. Résout true si une bobine a été placée. */
export async function openLoadSheet(slot, current = null, seen = null) {
  const there = seen && !seen.empty ? seen : null;
  const [list, matching] = await Promise.all([candidates(slot.location, current),
    there ? api.get(`api/prints/matches?location=${encodeURIComponent(slot.location)}`) : []]);
  const rankOf = new Map(matching.map((id, i) => [id, i]));
  return modal(current ? `Changer : ${slot.label}` : `Mettre une bobine : ${slot.label}`, (close) => {
    const results = h("div", { class: "pick-results" });
    const search = h("input", { type: "search", placeholder: "Rechercher (marque, couleur…)", "aria-label": "Rechercher une bobine",
      autocomplete: "off", oninput: () => draw() });
    // pastilles État / Marque / Modèle / Matière / Couleur : celles qui ne donneraient aucune bobine sont cachées (pick-filters.js)
    let picked = emptyPicks();
    const rows = [];
    const facetRow = (key, label, textOf, withSwatch = false) => {
      const values = new Map();
      // « Noir » et « noir » : une seule pastille, au nom de la première bobine
      for (const s of list) if (!values.has(pickValue[key](s))) values.set(pickValue[key](s), { text: textOf(s), spool: s });
      if (values.size < 2) return null; // une seule valeur : rien à choisir
      const sorted = [...values].sort(([, a], [, b]) => a.text.localeCompare(b.text, "fr"));
      if (key === "status") sorted.unshift([ALL, { text: "Toutes" }]);
      const chips = sorted.map(([value, { text, spool }]) => ({ value, el: h("button", { type: "button", class: "facet-chip", onclick: () => {
        picked = togglePick(list, picked, key, value === ALL ? "" : value);
        draw();
        // la pastille touchée peut disparaître à son tour : le clavier reste dans la rangée
        if (chips.find((c) => c.value === value).el.hidden) chips.find((c) => !c.el.hidden)?.el.focus({ preventScroll: true });
      } }, withSwatch ? swatch(spool.color_hex, "dot", spool.translucent) : null, text) }));
      const el = h("div", { class: "facet-row", role: "group", "aria-label": label },
        h("span", { class: "facet-label" }, label), h("div", { class: "facet-chips" }, chips.map((c) => c.el)));
      rows.push({ key, el, chips });
      return el;
    };
    const facets = [
      facetRow("status", "État", (s) => (s.status === "entamee" ? "Entamées" : "Neuves")),
      facetRow("brand", "Marque", (s) => s.brand),
      facetRow("model", "Modèle", (s) => s.model.trim() || "Sans modèle"),
      facetRow("material", "Matière", (s) => s.material),
      facetRow("color", "Couleur", (s) => s.color_name.trim() || "Sans nom", true),
    ].filter(Boolean);
    function drawFacets() {
      for (const { key, el, chips } of rows) {
        const options = pickOptions(list, picked, key);
        for (const c of chips) {
          c.el.hidden = c.value !== ALL && !options.has(c.value);
          c.el.setAttribute("aria-pressed", String(c.value === ALL ? !picked[key].size : picked[key].has(c.value)));
        }
        el.hidden = !options.size; // modèle : sans marque choisie, ou marque sans aucun modèle
      }
    }

    const row = (s) => h("li", {},
      h("button", { type: "button", class: "row row-button pick-row", onclick: async () => {
        if (avoid(s.usage_status) && !(await confirmBox(
          `${s.label} est marqué « ${s.usage_status === "bloquee" ? "Bloqué" : "Pas compatible"} » dans votre avis. Le mettre quand même dans ${slot.label} ?`,
          "Le mettre quand même"))) return;
        const place = current ? await chooseStorage(current) : null;
        if (current && !place) return; // fenêtre « Où ranger » fermée : rien ne change
        await attempt(async () => {
          if (current) await takeAway(current, place);
          const r = await api.put(`api/spools/${s.id}/location`, { location: slot.location });
          toast(current ? `${s.label} : ${slot.label} · ${place === FINISHED ? "l'ancienne est terminée" : `l'ancienne rangée (${locationLabel(place)})`}` : `${s.label} : ${slot.label}`, "ok");
          close(true);
          await remindWarnings(r.spool, slot.label);
        });
      } },
      ring(s),
      h("span", { class: "row-main" },
        h("span", { class: "row-title" }, s.label),
        h("span", { class: "row-sub" }, `${s.percent} % · ${grams(s.remaining_g)} · n° ${s.id}`),
        reviewBadges(s.rating, s.usage_status)),
      h("span", { class: `loc-badge${isPrinterLocation(s.location) ? "" : " stock"}` }, locationLabel(s.location))));

    function draw() {
      drawFacets();
      const found = matcher(search.value);
      const shown = list.filter((s) => found([s.label, s.note], s.id) && matchesPicks(s, picked));
      const alike = shown.filter((s) => rankOf.has(s.id)).sort((a, b) => rankOf.get(a.id) - rankOf.get(b.id));
      const others = shown.filter((s) => !rankOf.has(s.id));
      const started = others.filter((s) => s.status === "entamee");
      const fresh = others.filter((s) => s.status !== "entamee");
      const section = (title, rows) => (rows.length ? [h("h3", { class: "pick-title" }, `${title} (${rows.length})`),
        h("ul", { class: "list pick-list" }, rows.map(row))] : []);
      results.replaceChildren(...(shown.length ? [...section("Correspondent", alike), ...section("Entamées", started), ...section("Neuves", fresh)]
        : [h("p", { class: "muted empty-list" }, list.length ? "Aucune bobine ne correspond." : "Aucune bobine neuve ou entamée.")]));
    }
    draw();
    return h("div", { class: "sheet-body" },
      there ? h("p", { class: "tray-seen" }, "L'imprimante y voit : ", trayLine(there)) : null,
      there?.type && !rankOf.size ? h("p", { class: "hint" }, "Aucune bobine rangée ne correspond : choisissez-la dans la liste, ou ajoutez-la.") : null,
      list.length > 5 ? search : null,
      facets.length ? h("div", { class: "facet-box" }, facets) : null,
      current ? h("p", { class: "hint" }, `Ensuite, vous choisirez où ranger ${current.label}.`) : null,
      results,
      h("div", { class: "actions" }, h("a", { class: "btn small ghost", href: "#/bobine/nouvelle", onclick: () => close(false) },
        icon("ajouter"), "Nouvelle bobine")));
  });
}

/** Fenêtre de lecture ouverte depuis une place : la bobine, `content`, puis le lien vers sa référence, où tout
 *  se modifie. `content(close)` ; résout true si un lien est suivi, null si on revient à la place. */
function infoSheet(title, s, content) {
  return modal(title, (close) => h("div", { class: "sheet-body" },
    h("div", { class: "sheet-spool" }, ring(s, "md"), h("span", { class: "row-title" }, s.label)),
    content(close),
    h("div", { class: "actions" },
      h("a", { class: "btn", href: `#/reference/${s.filament_id}`, onclick: () => close(true) }, "Voir le filament"))));
}

/** Réglages de ce filament pour la buse montée. */
function openSettings(s, nozzle) {
  return infoSheet("Réglages d'impression", s, (close) => (nozzle
    ? [h("p", { class: "muted" }, `Buse montée : ${nozzle.label}`),
      settingList(s.settings) || h("p", { class: "muted" }, "Aucun réglage pour cette buse.")]
    : h("p", { class: "muted" }, "Aucune buse montée. ",
      h("a", { href: "#/buses", onclick: () => close(true) }, "Choisir la buse montée"))));
}

/** Fiche fabricant de la référence (gamme comprise). */
function openSpec(s) {
  return infoSheet("Fiche fabricant", s,
    () => specList(s.spec, null, false) || h("p", { class: "muted" }, "Rien de renseigné."));
}

/** Bobine présente dans `slot` : retirer ce qui est imprimé, changer, remettre au stock, terminer, fiche,
 *  réglages d'impression (buse montée `nozzle`, ou null) et fiche fabricant.
 *  Résout true si quelque chose a changé (l'accueil se redessine) ; « Changer de bobine » enchaîne sur la liste. */
export async function openSlotSheet(slot, nozzle, seen = null) {
  const choice = await slotMenu(slot, nozzle);
  if (choice === "changer") return openLoadSheet(slot, slot.spool, seen);
  return choice === true;
}

function slotMenu(slot, nozzle) {
  const s = slot.spool;
  return modal(slot.label, (close) => {
    const act = (label, cls, ic, run) => h("button", { type: "button", class: `sheet-action ${cls}`, onclick: run },
      icon(ic), h("span", {}, label));
    const store = () => attempt(async () => { if (await storeSpool(slot, s)) close(true); });
    return h("div", { class: "sheet-body" },
      h("div", { class: "sheet-spool" }, ring(s, "md"),
        h("div", { class: "row-main" },
          h("span", { class: "row-title" }, s.label),
          h("span", { class: "row-sub" }, `${s.percent} % · ${grams(s.remaining_g)}`))),
      (toCheck(s) ? emptyCheck : minusControls)(s, () => close(true)),
      h("div", { class: "sheet-actions" },
        act("Changer de bobine", "", "bobines", () => close("changer")),
        act("Ranger", "", "retirer", store),
        act("Terminée", "danger", "supprimer", async () => {
          const answer = await confirmFinish(s, slot);
          if (answer === "ranger") { await store(); return; }
          if (answer !== "terminer") return;
          await attempt(async () => {
            await api.post(`api/spools/${s.id}/finish`, {});
            toast(`${s.label} terminée`, "ok");
            close(true);
          });
        }),
        h("a", { class: "sheet-action", href: `#/bobine/${s.id}`, onclick: () => close(false) },
          icon("references"), h("span", {}, "Voir la fiche")),
        act("Réglages d'impression", "", "reglages", async () => { if (await openSettings(s, nozzle)) close(false); }),
        act("Fiche fabricant", "", "fiche", async () => { if (await openSpec(s)) close(false); })));
  });
}
