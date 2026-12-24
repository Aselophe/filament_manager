// Références de filament : liste avec recherche, fiche (champs, couleur, codes-barres, réglages
// d'impression par buse, « Copier depuis… », « Ajouter une bobine »), création.
import { api } from "../api.js";
import { acceptScanner, scanButton } from "../barcode.js";
import { colorText, grams, settingsText } from "../format.js";
import { SETTING_FIELDS, SPEC_FIELDS } from "../specs.js";
import { editValues, settingsLine, specList } from "../spec-forms.js";
import { lineHref, lineName } from "./lines.js";
import { clearFilters, facetPills } from "../facet-menus.js";
import { matchesFacets } from "../facets.js";
import { openAlertDialog } from "../alert-dialog.js";
import { alertRule } from "../alerts.js";
import { cumulRows, cumulText, groupReferences } from "../grouping.js";
import { emptyState } from "../icons.js";
import { PALETTE } from "../palette.js";
import { parseGrams } from "../parse.js";
import { selectWithAdd } from "../quick-create.js";
import { matcher } from "../text-search.js";
import {
  attempt, backLink, confirmBox, field, foldGroup, formModal, go, h, numberInput, readNumber, select, swatch, toast,
} from "../ui.js";
import { reviewBadges, reviewCard } from "../review.js";
import { filamentWarningsCard } from "../warnings.js";
import { warnButton } from "../warnings.js";

export async function render(root, [id], query) {
  if (id === undefined) await renderList(root);
  else if (id === "nouvelle") await renderNew(root, query);
  else await renderFilament(root, Number(id));
}

// ---------- Liste ----------

let search = ""; // conservée le temps de la session (retour depuis une fiche)
let facets = { brand_id: "", material_id: "", color: "" }; // idem, menus Marque / Matière / Couleur
const openGroups = new Map(); // idem, groupes repliés : clé -> ouvert

async function renderList(root) {
  const [filaments, brands, materials, summaries, settings] = await Promise.all([api.get("api/filaments"),
    api.get("api/brands"), api.get("api/materials"), api.get("api/filaments/summary"), api.get("api/settings")]);
  let grouped = settings.references_view === "groupes";
  stockById = new Map(summaries.map((r) => [r.filament_id, r]));
  const list = h("div", {});
  const count = h("p", { class: "muted count" });

  function refresh() {
    clear.update({ ...facets, search });
    const found = matcher(search);
    const rows = filaments.filter((f) => found([f.label, ...f.barcodes]) && matchesFacets(f, facets));
    count.textContent = rows.length === 1 ? "1 filament" : `${rows.length} filaments`;
    if (grouped && rows.length) {
      // recherche ou menu choisi : tout ouvert, pour ne cacher aucun résultat
      const expandAll = Boolean(search.trim()) || Object.values(facets).some(Boolean);
      list.replaceChildren(h("div", { class: "spool-groups ref-groups" }, groupedRows(groupReferences(rows, { brands, materials }), expandAll)));
      return;
    }
    list.replaceChildren(h("ul", { class: "list spool-list" }, rows.length ? rows.map((f) => filamentRow(f))
      : h("li", { class: "muted empty-list" }, "Aucun filament ne correspond.")));
  }

  const groupBox = h("input", { type: "checkbox", checked: grouped, onchange: () => {
    grouped = groupBox.checked;
    refresh();
    attempt(() => api.put("api/settings", { references_view: grouped ? "groupes" : "liste" }));
  } });

  // Entrée sur un code-barres (douchette USB) ouvre la référence correspondante.
  const input = acceptScanner(h("input", { type: "search", placeholder: "Rechercher (marque, modèle, couleur, code-barres)",
    value: search, "aria-label": "Rechercher un filament",
    oninput: () => { search = input.value; refresh(); } }));

  const pills = facetPills(filaments, facets, { brands, materials }, refresh);
  const clear = clearFilters(() => {
    for (const k of Object.keys(facets)) facets[k] = "";
    search = input.value = "";
    pills.update();
    refresh();
  }, () => pills.first());
  clear.el.classList.add("ghost");
  pills.bar.append(clear.el);

  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, "Filaments"),
      h("div", { class: "head-actions" },
        scanButton(),
        h("a", { class: "btn primary", href: "#/reference/nouvelle" }, "Nouveau filament"))),
    h("p", { class: "hint" }, "Un filament, c'est une marque, une matière et une couleur. Vous pouvez en avoir plusieurs bobines."),
    ...(filaments.length ? [
      h("div", { class: "searchbar" }, input),
      pills.el,
      h("div", { class: "list-tools" }, count, h("label", { class: "check" }, groupBox, "Regrouper par marque")),
      list] : [h("section", { class: "card" }, emptyState("references", "Aucun filament pour l'instant. Il se crée tout seul avec votre première bobine."))]));
  if (filaments.length) refresh();
}

const countBadge = (n) => h("span", { class: "group-count", "aria-label": n === 1 ? "1 filament" : `${n} filaments` }, String(n));

/** Marque > matière > modèle (s'il y en a un) > couleur : ouverts de base, repliables. */
function groupedRows(tree, expandAll) {
  const fold = (key, level, title, count, content) => foldGroup(openGroups, key, level, { expandAll, defaultOpen: true },
    [h("span", { class: "group-title" }, title), countBadge(count)], content);
  const colors = (refs) => h("ul", { class: "list spool-list" }, refs.map((f) => filamentRow(f, true)));
  return tree.map((b) => fold(`${b.id}`, "brand", b.brand, b.count, b.materials.map((m) =>
    fold(`${b.id}|${m.id}`, "material", m.material, m.count, [
      m.references.length ? colors(m.references) : null,
      ...m.models.map((x) => fold(`${b.id}|${m.id}|${x.key}`, "model", x.model, x.count, colors(x.references)))]))));
}

let stockById = new Map();

/** Pastilles : bobines neuves et entamées de la référence, ou « aucune » ; dessous, celles en commande. */
function stockPills(f) {
  const c = stockById.get(f.id)?.counts || {};
  const n = (c.neuve || 0) + (c.entamee || 0);
  return h("span", { class: "stock-pills" },
    h("span", { class: `stock-pill${n ? "" : " none"}`, title: n ? cumulText({ neuve: c.neuve, entamee: c.entamee }) : "Aucune bobine en stock" },
      n ? `${n} en stock` : "aucune"),
    c.commandee ? h("span", { class: "stock-pill ordered" }, `${c.commandee} en commande`) : null);
}

/** Une référence ; `colorOnly` : sous ses groupes, seule la couleur est écrite (le nom entier reste dit aux lecteurs d'écran). */
function filamentRow(f, colorOnly = false) {
  const sub = [`${f.diameter_mm} mm`, grams(f.nominal_net_g),
    f.barcodes.length ? (f.barcodes.length === 1 ? "1 code-barres" : `${f.barcodes.length} codes-barres`) : null].filter(Boolean).join(" · ");
  return h("li", { class: "row-with-warn" }, h("a", { class: `row${f.usage_status === "bloquee" || f.usage_status === "incompatible" ? " avoided" : ""}`,
    href: `#/reference/${f.id}` },
    swatch(f.color_hex, "", f.translucent),
    h("span", { class: "row-main" },
      colorOnly ? [h("span", { class: "visually-hidden" }, f.label),
        h("span", { class: "row-title", "aria-hidden": "true" }, colorText(f.color_name, f.translucent))]
        : h("span", { class: "row-title" }, f.label),
      h("span", { class: "row-sub" }, sub),
      reviewBadges(f.rating, f.usage_status)),
    stockPills(f)), warnButton(f.label, stockById.get(f.id)?.warnings));
}

// ---------- Formulaire (création et édition) ----------

const DIAMETERS = [1.75, 2.85];

export async function loadLists() {
  const [brands, materials, colors] = await Promise.all([
    api.get("api/brands"), api.get("api/materials"), api.get("api/colors")]);
  return { brands, materials, colors };
}

/** Rangée de pastilles-boutons ; `onPick(couleur)` au clic. */
function colorChips(label, colors, onPick) {
  return h("div", { class: "color-chips-block" },
    h("span", { class: "hint" }, label),
    h("div", { class: "color-chips", role: "group", "aria-label": label },
      colors.map((c) => {
        const name = colorText(c.name, c.translucent);
        return h("button", { type: "button", class: "color-chip", title: name, "aria-label": name,
          onclick: () => onPick(c) }, swatch(c.hex, "sm", c.translucent));
      })));
}

const HEX = /^#?[0-9a-fA-F]{6}$/;

/** Éclaircit (t > 0) ou fonce (t < 0) une couleur #RRGGBB, en mélangeant avec du blanc ou du noir. */
function shade(hex, t) {
  const n = parseInt(hex.slice(1), 16);
  const mix = (c) => Math.round(t >= 0 ? c + (255 - c) * t : c * (1 + t));
  const r = mix(n >> 16), g = mix((n >> 8) & 255), b = mix(n & 255);
  return `#${((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1).toUpperCase()}`;
}

/** Autour du champ « Code couleur » : aperçu, nuances de la couleur choisie et bouton « Autre… »
 *  (grand sélecteur du système). `value()` donne toujours un code valide (le dernier bon si la saisie est fausse). */
function colorCodeField(input) {
  let current = HEX.test(input.value) ? `#${input.value.replace("#", "").toUpperCase()}` : "#888888";
  const preview = h("span", { class: "hex-preview", "aria-hidden": "true" });
  const shades = h("div", { class: "color-chips shades", role: "group", "aria-label": "Nuances" });
  const native = h("input", { type: "color", class: "native-color", tabindex: "-1", "aria-hidden": "true",
    oninput: () => set(native.value) });
  const other = h("button", { type: "button", class: "btn small ghost", onclick: () => {
    native.value = current.toLowerCase();
    if (native.showPicker) { try { native.showPicker(); return; } catch { /* repli : clic */ } }
    native.click();
  } }, "Autre…");

  function draw() {
    preview.style.background = current;
    input.classList.toggle("invalid", !HEX.test(input.value));
    shades.replaceChildren(...[-0.45, -0.25, 0, 0.3, 0.55].map((t) => {
      const hex = t === 0 ? current : shade(current, t);
      return h("button", { type: "button", class: `color-chip${t === 0 ? " current" : ""}`, title: hex,
        "aria-label": t < 0 ? `Plus foncé ${hex}` : t > 0 ? `Plus clair ${hex}` : `Couleur actuelle ${hex}`,
        onclick: () => set(hex) }, swatch(hex, "sm"));
    }));
  }
  function set(hex) {
    current = `#${hex.replace("#", "").toUpperCase()}`;
    input.value = current;
    draw();
  }
  input.addEventListener("input", () => {
    if (HEX.test(input.value.trim())) current = `#${input.value.trim().replace("#", "").toUpperCase()}`;
    draw();
  });
  input.addEventListener("blur", () => { input.value = current; draw(); });
  draw();
  input.id ||= "code-couleur";
  return {
    set,
    value: () => current,
    // libellé relié au champ texte ; aperçu à gauche, « Autre… » à droite
    field: h("div", { class: "field" },
      h("label", { class: "field-label", for: input.id }, "Code couleur"),
      h("div", { class: "hex-row" }, preview, input, other, native)),
    extras: h("div", { class: "span-2 shades-block" }, h("span", { class: "hint" }, "Nuances : plus foncé ← → plus clair"), shades),
  };
}

/** Nouvelle bobine : l'essentiel d'un nouveau filament ({ main, more }, champs du formulaire et de « Plus de détails ») ;
 *  read() renvoie le corps de POST api/filaments, sans le poids. */
export function newFilamentFields(lists) {
  const { brandSel, modelIn, materialSel, colorNameIn, colorCode, translucentIn, diamSel, chips } = identityFields(null, { ...lists, colors: [] }); // la palette seule : formulaire court
  return {
    main: [selectWithAdd("Marque", brandSel, "api/brands", "Nouvelle marque"),
      selectWithAdd("Matière", materialSel, "api/materials", "Nouvelle matière"),
      h("div", { class: "span-2" }, field("Modèle (facultatif)", modelIn)),
      chips, field("Nom de la couleur", colorNameIn), colorCode.field],
    more: [colorCode.extras, h("div", { class: "field" }, h("label", { class: "check" }, translucentIn, "Translucide")), field("Diamètre", diamSel)],
    read: () => readIdentity({ brandSel, modelIn, materialSel, colorNameIn, colorCode, translucentIn, diamSel }),
  };
}

/** Ce qui distingue une référence d'une autre : marque, modèle, matière, couleur, diamètre. */
function identityFields(f, { brands, materials, colors }) {
  const brandSel = select([["", "Choisir une marque…"], ...brands.map((b) => [b.id, b.name])], f?.brand_id);
  const modelIn = h("input", { type: "text", value: f?.model ?? "", placeholder: "Ex. : PLA Basic", autocomplete: "off" });
  const materialSel = select([["", "Choisir une matière…"], ...materials.map((m) => [m.id, m.name])], f?.material_id);
  const colorNameIn = h("input", { type: "text", value: f?.color_name ?? "", placeholder: "Rouge", autocomplete: "off" });
  // Code couleur : champ texte compact (#RRGGBB) avec aperçu et nuances ; le grand sélecteur du système
  // reste derrière « Autre… ».
  const colorIn = h("input", { type: "text", class: "hex-input", value: (f?.color_hex ?? "#888888").toUpperCase(),
    maxlength: 7, autocomplete: "off", spellcheck: false, inputmode: "text" });
  const colorCode = colorCodeField(colorIn);
  const translucentIn = h("input", { type: "checkbox", checked: Boolean(f?.translucent) });
  const pick = (c, withTranslucent) => {
    colorNameIn.value = c.name;
    colorCode.set(c.hex);
    if (withTranslucent) translucentIn.checked = Boolean(c.translucent);
  };
  const chips = h("div", { class: "span-2 color-picker" },
    colors.length ? colorChips("Déjà utilisées", colors, (c) => pick(c, true)) : null,
    colorChips("Palette", PALETTE, (c) => pick(c, false)));
  const diameters = DIAMETERS.includes(f?.diameter_mm ?? 1.75) ? DIAMETERS : [...DIAMETERS, f.diameter_mm];
  const diamSel = select(diameters.map((d) => [d, `${d} mm`]), f?.diameter_mm ?? 1.75);
  return { brandSel, modelIn, materialSel, colorNameIn, colorCode, translucentIn, diamSel, chips };
}

function readIdentity({ brandSel, modelIn, materialSel, colorNameIn, colorCode, translucentIn, diamSel }) {
  if (!brandSel.value) throw new Error("Choisissez une marque");
  if (!materialSel.value) throw new Error("Choisissez une matière");
  const colorName = colorNameIn.value.trim();
  if (!colorName) throw new Error("Indiquez le nom de la couleur");
  return {
    brand_id: Number(brandSel.value),
    model: modelIn.value.trim(),
    material_id: Number(materialSel.value),
    color_name: colorName,
    color_hex: colorCode.value(),
    translucent: translucentIn.checked,
    diameter_mm: Number(diamSel.value),
  };
}

/** Champs de la référence ; read() renvoie le corps complet attendu par POST/PUT api/filaments. */
function filamentForm(f, lists, prefill = {}) {
  const fields = identityFields(f, lists);
  const { brandSel, modelIn, materialSel, colorNameIn, colorCode, translucentIn, diamSel, chips } = fields;
  const nominalIn = numberInput(String(f?.nominal_net_g ?? 1000), "1000");
  const noteIn = h("textarea", { rows: 2 }, f?.note ?? "");

  // Codes-barres : liste modifiable
  const codes = [...(f?.barcodes ?? []), ...(prefill.barcode ? [prefill.barcode] : [])];
  const codeList = h("ul", { class: "list codes" });
  const codeIn = h("input", { type: "text", inputmode: "numeric", autocomplete: "off", id: "nouveau-code" });
  function drawCodes() {
    codeList.replaceChildren(...codes.map((c, i) => h("li", { class: "code" },
      h("span", { class: "num" }, c),
      h("button", { type: "button", class: "btn small", "aria-label": `Retirer le code ${c}`,
        onclick: () => { codes.splice(i, 1); drawCodes(); } }, "Retirer"))));
    if (!codes.length) codeList.append(h("li", { class: "muted" }, "Aucun code-barres."));
  }
  function addCode() {
    const c = codeIn.value.trim();
    if (!c) return;
    if (!codes.includes(c)) codes.push(c);
    codeIn.value = "";
    drawCodes();
  }
  // Entrée dans le champ (douchette USB) ajoute le code au lieu d'envoyer le formulaire.
  codeIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); addCode(); } });
  drawCodes();

  const el = h("div", { class: "form-grid" },
    selectWithAdd("Marque", brandSel, "api/brands", "Nouvelle marque"),
    field("Modèle (facultatif)", modelIn, "Laissez vide si la bobine n'indique que la matière, par exemple « ASA »."),
    selectWithAdd("Matière", materialSel, "api/materials", "Nouvelle matière"),
    field("Diamètre", diamSel),
    field("Nom de la couleur", colorNameIn),
    chips,
    colorCode.field,
    colorCode.extras,
    h("div", { class: "field" }, h("label", { class: "check" }, translucentIn, "Translucide")),
    field("Filament d'une bobine neuve (g)", nominalIn, "Sans le poids du support"),
    h("div", { class: "span-2" },
      h("div", { class: "field" },
        h("span", { class: "field-label" }, "Codes-barres"),
        codeList,
        h("div", { class: "input-row" },
          h("span", { class: "input-unit" }, h("label", { class: "visually-hidden", for: "nouveau-code" }, "Nouveau code-barres"),
            codeIn),
          h("button", { type: "button", class: "btn", onclick: addCode }, "Ajouter le code")))),
    h("div", { class: "span-2" }, field("Note", noteIn)));

  function read() {
    const identity = readIdentity(fields);
    const nominal = readNumber(nominalIn, parseGrams, "Filament d'une bobine neuve");
    if (nominal === null || nominal <= 0) throw new Error("Filament d'une bobine neuve : nombre de grammes positif attendu");
    if (codeIn.value.trim()) addCode(); // code saisi mais pas encore ajouté
    return {
      ...identity,
      nominal_net_g: nominal,
      note: noteIn.value.trim() || null,
      barcodes: [...codes],
    };
  }
  return { el, read };
}

// ---------- Création ----------

const SETTING_KEYS = SETTING_FIELDS.map(([k]) => k);

async function renderNew(root, query) {
  const fromId = query.from ? Number(query.from) : null;
  const [lists, source, sourceSettings, sourceSpec] = await Promise.all([loadLists(),
    fromId ? api.get(`api/filaments/${fromId}`) : null,
    fromId ? api.get(`api/filaments/${fromId}/settings`) : [],
    fromId ? api.get(`api/filaments/${fromId}/spec`) : null]);
  // Copie : mêmes marque, modèle, matière, diamètre, poids nominal et note ; couleur et codes-barres à saisir.
  const base = source && { brand_id: source.brand_id, model: source.model, material_id: source.material_id,
    diameter_mm: source.diameter_mm, nominal_net_g: source.nominal_net_g, note: source.note,
    color_name: "", color_hex: "#888888", translucent: false, barcodes: [] };
  const form = filamentForm(base, lists, { barcode: query.barcode });
  const save = h("button", { type: "submit", class: "btn primary" }, "Créer le filament");
  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, source ? `Nouveau filament (copie de ${source.label})` : "Nouveau filament")),
    h("form", {
      class: "card",
      onsubmit: (e) => {
        e.preventDefault();
        attempt(async () => {
          save.disabled = true;
          try {
            const created = await api.post("api/filaments", form.read());
            // La référence existe : quoi qu'il arrive à la copie des réglages, on ouvre sa fiche
            // (un nouvel essai depuis ce formulaire créerait une seconde référence).
            let failedCopies = 0;
            // seules les valeurs propres à la couleur copiée : celles de la gamme s'appliquent d'elles-mêmes
            for (const st of sourceSettings.filter((x) => x.own)) {
              try {
                await api.put(`api/filaments/${created.id}/settings/${st.nozzle_id}`,
                  Object.fromEntries(SETTING_KEYS.map((k) => [k, st.own_values[k]])));
              } catch {
                failedCopies += 1;
              }
            }
            // fiche fabricant : valeurs propres à la couleur copiée (celles de la gamme suivent d'elles-mêmes)
            const ownSpec = sourceSpec?.own || {};
            if (Object.values(ownSpec).some((v) => v !== null && v !== undefined)) {
              try {
                await api.put(`api/filaments/${created.id}/spec`, ownSpec);
              } catch {
                failedCopies += 1;
              }
            }
            if (failedCopies) {
              toast(`Filament créé, mais des réglages ou des valeurs de fiche n'ont pas pu être copiés (${failedCopies})`);
              go(`#/reference/${created.id}`);
              return;
            }
            toast("Filament créé", "ok");
            go(`#/reference/${created.id}`);
          } finally {
            save.disabled = false;
          }
        });
      },
    }, form.el, h("div", { class: "actions" }, h("a", { class: "btn", href: source ? `#/reference/${source.id}` : "#/references" }, "Annuler"), save)));
}

// ---------- Fiche ----------

async function renderFilament(root, id) {
  async function draw() {
    const [f, settings, nozzles, lists, summaries, alerts, spec] = await Promise.all([
      api.get(`api/filaments/${id}`), api.get(`api/filaments/${id}/settings`), api.get("api/nozzles"), loadLists(),
      api.get("api/filaments/summary"), api.get("api/stock-alerts"), api.get(`api/filaments/${id}/spec`)]);
    const alert = alerts.find((a) => a.filament_id === id) || null;
    const lineHref = `#/gamme?${new URLSearchParams({ brand_id: f.brand_id, material_id: f.material_id, model: f.model.trim() })}`;
    const warningsCard = await filamentWarningsCard(f, lineHref, reload);
    const ctx = { f, settings, nozzles, lists, spec, reload };
    // replaceChildren écrirait « null » pour un bloc absent (pas d'alerte) : on les retire
    root.replaceChildren(...[
      backLink("#/references", "Filaments"),
      h("div", { class: "spool-head" },
        swatch(f.color_hex, "xl", f.translucent),
        h("div", {}, h("h1", {}, f.label),
          h("p", { class: "muted" }, `${f.diameter_mm} mm · ${grams(f.nominal_net_g)}`),
          reviewBadges(f.rating, f.usage_status))),
      h("div", { class: "actions wrap top-actions" },
        h("a", { class: "btn primary", href: `#/bobine/nouvelle?filament_id=${f.id}` }, "Ajouter une bobine"),
        h("a", { class: "btn", href: `#/reference/nouvelle?from=${f.id}` }, "Dupliquer"),
        h("button", { type: "button", class: "btn", onclick: async () => {
          if (await openAlertDialog(alert ? { alert } : { filament_id: f.id })) {
            toast("Alerte enregistrée", "ok");
            await reload();
          }
        } }, alert ? "Modifier l'alerte" : "Créer une alerte")),
      alert ? h("p", { class: alert.triggered ? "low-text strong" : "muted" },
        `Alerte : ${alertRule(alert)}`, alert.triggered ? " · à racheter" : "") : null,
      cumulCard(summaries.find((x) => x.filament_id === f.id)),
      reviewCard(f, reload),
      warningsCard,
      specCard(ctx),
      settingsCard(ctx),
      barcodesCard(f),
      editCard(ctx)].filter(Boolean));
  }
  async function reload() {
    const y = window.scrollY;
    await attempt(draw);
    window.scrollTo(0, y);
  }
  await draw();
}

function cumulCard(sum) {
  const counts = sum?.counts ?? {};
  const rows = cumulRows(counts);
  return h("section", { class: "card" },
    h("h2", {}, "Mes bobines"),
    rows.length ? h("dl", { class: "cumul-grid" }, rows.map(([label, n]) => h("div", {},
      h("dt", {}, label), h("dd", { class: "num" }, String(n))))) : null,
    h("p", { class: "strong" }, rows.length ? `${grams(sum?.remaining_g ?? 0)} restants` : cumulText(counts)));
}

function barcodesCard(f) {
  return h("section", { class: "card" },
    h("h2", {}, "Codes-barres"),
    f.barcodes.length
      ? h("ul", { class: "list codes" }, f.barcodes.map((c) => h("li", { class: "code" }, h("span", { class: "num" }, c))))
      : h("p", { class: "muted" }, "Aucun code-barres. Ajoutez-en dans « Modifier le filament »."));
}

/** Lien vers les réglages communs à toutes les couleurs (marque + modèle + matière). */
function lineLink(spec) {
  const l = spec.line;
  return h("a", { href: lineHref(l) }, `${l.brand} ${lineName(l)}`);
}

function specCard({ f, spec, reload }) {
  return h("section", { class: "card" },
    h("h2", {}, "Fiche fabricant"),
    specList(spec.effective, spec.sources, true)
      || h("p", { class: "muted" }, "Rien de noté : températures conseillées, séchage… Une seule saisie suffit pour toutes les couleurs."),
    h("div", { class: "actions wrap" },
      h("button", { type: "button", class: "btn", onclick: async () => {
        const saved = await editValues({ title: `Fiche fabricant — ${f.color_name} seulement`, fields: SPEC_FIELDS,
          values: spec.own, placeholders: spec.gamme,
          hint: "Pour cette couleur seulement. En gris : la valeur commune à toutes les couleurs, gardée si le champ reste vide.",
          save: (body) => api.put(`api/filaments/${f.id}/spec`, body) });
        if (saved) { toast("Fiche enregistrée", "ok"); await reload(); }
      } }, "Modifier pour cette couleur"),
      h("a", { class: "btn", href: lineHref(spec.line) }, "Modifier pour toutes les couleurs")));
}

function settingsCard({ f, settings, nozzles, spec, reload }) {
  const byNozzle = new Map(settings.map((s) => [s.nozzle_id, s]));
  const mounted = nozzles.find((n) => n.mounted);
  // buse montée en premier
  const ordered = [...nozzles].sort((a, b) => Number(b.mounted) - Number(a.mounted));
  let notice = null;
  if (!nozzles.length) {
    notice = h("p", { class: "muted" }, "Aucune buse enregistrée. ", h("a", { href: "#/buses" }, "Ajouter une buse"));
  } else if (!mounted) {
    notice = h("p", { class: "muted" }, "Aucune buse montée. ", h("a", { href: "#/buses" }, "Choisir la buse montée"));
  } else if (!byNozzle.has(mounted.id)) {
    notice = h("p", { class: "notice" }, `Aucun réglage pour la buse montée (${mounted.label}). `
      + "Saisissez-les pour cette couleur, ou pour toutes les couleurs.");
  }
  return h("section", { class: "card" },
    h("h2", {}, "Réglages d'impression"),
    notice,
    ordered.length ? h("ul", { class: "list settings-list" }, ordered.map((n) => {
      const st = byNozzle.get(n.id);
      const sources = settings.filter((s) => s.own && s.nozzle_id !== n.id);
      return h("li", { class: "setting-row" },
        h("div", { class: "row-main" },
          h("span", { class: "row-title" }, n.label, n.mounted ? h("span", { class: "badge" }, "Montée") : null),
          (st && settingsLine(st, true)) || null,
          st && st.note ? h("span", { class: "row-sub" }, st.note) : null,
          st ? null : h("span", { class: "muted" }, "Aucun réglage")),
        h("div", { class: "row-actions" },
          h("button", { type: "button", class: "btn small", onclick: () => editSettings(f, n, st, reload) },
            st?.own ? "Modifier" : "Saisir pour cette couleur"),
          sources.length ? h("button", { type: "button", class: "btn small",
            onclick: () => copySettings(f, n, st, sources, reload) }, "Copier depuis…") : null,
          st?.own ? h("button", { type: "button", class: "btn small danger", onclick: async () => {
            const question = st.gamme
              ? `Retirer les valeurs propres à cette couleur pour la buse « ${n.label} » ? Les réglages communs à toutes les couleurs s'appliqueront.`
              : `Supprimer les réglages pour la buse « ${n.label} » ?`;
            if (!(await confirmBox(question, st.gamme ? "Retirer" : "Supprimer", true))) return;
            await attempt(async () => {
              await api.del(`api/filaments/${f.id}/settings/${n.id}`);
              toast(st.gamme ? "Réglages communs rétablis" : "Réglages supprimés", "ok");
              await reload();
            });
          } }, st.gamme ? "Revenir aux réglages communs" : "Supprimer") : null));
    })) : null,
    h("p", { class: "hint" }, "Réglages communs à toutes les couleurs : ", lineLink(spec)));
}

async function editSettings(f, nozzle, st, reload) {
  const saved = await editValues({ title: `Réglages — ${nozzle.label}`, fields: SETTING_FIELDS,
    values: st?.own_values || null, placeholders: st?.gamme || null,
    hint: st?.gamme ? "Pour cette couleur seulement. En gris : la valeur commune à toutes les couleurs, gardée si le champ reste vide."
      : "Pour cette couleur seulement. Champ vide = non renseigné.",
    save: (body) => api.put(`api/filaments/${f.id}/settings/${nozzle.id}`, body) });
  if (saved) {
    toast("Réglages enregistrés", "ok");
    await reload();
  }
}

async function copySettings(f, nozzle, st, sources, reload) {
  const srcSel = select(sources.map((s) => [s.nozzle_id, `${s.nozzle_label} — ${settingsText(s) || "sans valeur"}`]),
    sources[0].nozzle_id);
  const saved = await formModal(`Copier vers ${nozzle.label}`, [
    field("Copier les réglages de la buse", srcSel),
    st ? h("p", { class: "notice" }, "Les réglages actuels de cette buse seront remplacés.") : null,
  ], () => api.post(`api/filaments/${f.id}/settings/${nozzle.id}/copy-from/${srcSel.value}`), "Copier");
  if (saved) {
    toast("Réglages copiés", "ok");
    await reload();
  }
}

function editCard({ f, lists, reload }) {
  const form = filamentForm(f, lists);
  return h("details", { class: "card edit-card" },
    h("summary", {}, h("h2", {}, "Modifier le filament")),
    h("form", {
      onsubmit: (e) => {
        e.preventDefault();
        attempt(async () => {
          await api.put(`api/filaments/${f.id}`, form.read());
          toast("Filament enregistré", "ok");
          await reload();
          window.scrollTo(0, 0); // le nom, en haut de la fiche, a pu changer
        });
      },
    },
    form.el,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn danger", onclick: async () => {
        const ok = await confirmBox(`Supprimer le filament « ${f.label} » ? Ses codes-barres et ses réglages `
          + "d'impression seront aussi supprimés.", "Supprimer", true);
        if (!ok) return;
        await attempt(async () => {
          await api.del(`api/filaments/${f.id}`);
          toast("Filament supprimé", "ok");
          go("#/references");
        });
      } }, "Supprimer le filament"),
      h("button", { type: "submit", class: "btn primary" }, "Enregistrer"))));
}
