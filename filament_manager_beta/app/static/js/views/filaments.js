// Références de filament : liste avec recherche, fiche (champs, couleur, codes-barres, réglages
// d'impression par buse, « Copier depuis… », « Ajouter une bobine »), création.
import { api } from "../api.js";
import { acceptScanner, scanButton } from "../barcode.js";
import { grams, settingsText } from "../format.js";
import { facetMenus } from "../facet-menus.js";
import { matchesFacets } from "../facets.js";
import { openAlertDialog } from "../alert-dialog.js";
import { alertRule } from "../alerts.js";
import { cumulText } from "../grouping.js";
import { PALETTE } from "../palette.js";
import { parseDecimal, parseGrams } from "../parse.js";
import {
  attempt, confirmBox, field, formModal, go, h, numberInput, readNumber, select, swatch, toast,
} from "../ui.js";

export async function render(root, [id], query) {
  if (id === undefined) await renderList(root);
  else if (id === "nouvelle") await renderNew(root, query);
  else await renderFilament(root, Number(id));
}

// ---------- Liste ----------

let search = ""; // conservée le temps de la session (retour depuis une fiche)
let facets = { brand_id: "", material_id: "", color: "" }; // idem, menus Marque / Matière / Couleur

/** Recherche sur le libellé et les codes-barres ; `needle` déjà en minuscules. */
function matches(f, needle) {
  return !needle || f.label.toLowerCase().includes(needle) || f.barcodes.some((c) => c.toLowerCase().includes(needle));
}

async function renderList(root) {
  const [filaments, brands, materials] = await Promise.all(
    [api.get("api/filaments"), api.get("api/brands"), api.get("api/materials")]);
  const list = h("ul", { class: "list spool-list" });
  const count = h("p", { class: "muted count" });

  function refresh() {
    const needle = search.trim().toLowerCase();
    const rows = filaments.filter((f) => matches(f, needle) && matchesFacets(f, facets));
    count.textContent = rows.length === 1 ? "1 référence" : `${rows.length} références`;
    list.replaceChildren(...(rows.length ? rows.map(filamentRow)
      : [h("li", { class: "muted empty-list" },
        filaments.length ? "Aucune référence ne correspond." : "Aucune référence pour l'instant.")]));
  }

  // Entrée sur un code-barres (douchette USB) ouvre la référence correspondante.
  const input = acceptScanner(h("input", { type: "search", placeholder: "Rechercher (marque, modèle, couleur, code-barres)",
    value: search, "aria-label": "Rechercher une référence",
    oninput: () => { search = input.value; refresh(); } }));

  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, "Références"),
      h("div", { class: "head-actions" },
        scanButton(),
        h("a", { class: "btn primary", href: "#/reference/nouvelle" }, "Nouvelle référence"))),
    h("div", { class: "searchbar" }, input),
    facetMenus(filaments, facets, { brands, materials }, refresh),
    count,
    list);
  refresh();
}

function filamentRow(f) {
  const sub = [`${f.diameter_mm} mm`, grams(f.nominal_net_g),
    f.barcodes.length ? `${f.barcodes.length} code(s)-barres` : null].filter(Boolean).join(" · ");
  return h("li", {}, h("a", { class: "row", href: `#/reference/${f.id}` },
    swatch(f.color_hex, "", f.translucent),
    h("span", { class: "row-main" },
      h("span", { class: "row-title" }, f.label),
      h("span", { class: "row-sub" }, sub))));
}

// ---------- Formulaire (création et édition) ----------

const DIAMETERS = [1.75, 2.85];

async function loadLists() {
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
        const name = c.translucent ? `${c.name} translucide` : c.name;
        return h("button", { type: "button", class: "color-chip", title: name, "aria-label": name,
          onclick: () => onPick(c) }, swatch(c.hex, "sm", c.translucent));
      })));
}

/** Champs de la référence ; read() renvoie le corps complet attendu par POST/PUT api/filaments. */
function filamentForm(f, { brands, materials, colors }, prefill = {}) {
  const brandSel = select([["", "Choisir une marque…"], ...brands.map((b) => [b.id, b.name])], f?.brand_id);
  const modelIn = h("input", { type: "text", value: f?.model ?? "", placeholder: "PLA Basic", autocomplete: "off" });
  const materialSel = select([["", "Choisir une matière…"], ...materials.map((m) => [m.id, m.name])], f?.material_id);
  const colorNameIn = h("input", { type: "text", value: f?.color_name ?? "", placeholder: "Rouge", autocomplete: "off" });
  const colorIn = h("input", { type: "color", class: "color-input", value: f?.color_hex ?? "#888888" });
  const translucentIn = h("input", { type: "checkbox", checked: Boolean(f?.translucent) });
  const pick = (c, withTranslucent) => {
    colorNameIn.value = c.name;
    colorIn.value = c.hex.toLowerCase();
    if (withTranslucent) translucentIn.checked = Boolean(c.translucent);
  };
  const chips = h("div", { class: "span-2 color-picker" },
    colors.length ? colorChips("Déjà utilisées", colors, (c) => pick(c, true)) : null,
    colorChips("Palette", PALETTE, (c) => pick(c, false)));
  const diameters = DIAMETERS.includes(f?.diameter_mm ?? 1.75) ? DIAMETERS : [...DIAMETERS, f.diameter_mm];
  const diamSel = select(diameters.map((d) => [d, `${d} mm`]), f?.diameter_mm ?? 1.75);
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
    field("Marque", brandSel, brands.length ? null
      : h("span", { class: "hint" }, "Aucune marque : ", h("a", { href: "#/parametres" }, "ajoutez-en dans les Paramètres"), ".")),
    field("Modèle", modelIn),
    field("Matière", materialSel),
    field("Diamètre", diamSel),
    field("Nom de la couleur", colorNameIn),
    chips,
    field("Code couleur", colorIn, "Couleur de la pastille"),
    h("div", { class: "field" }, h("label", { class: "check" }, translucentIn, "Translucide")),
    field("Poids net nominal (g)", nominalIn, "Poids de filament d'une bobine neuve"),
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
    if (!brandSel.value) throw new Error("Choisissez une marque");
    if (!materialSel.value) throw new Error("Choisissez une matière");
    const model = modelIn.value.trim();
    const colorName = colorNameIn.value.trim();
    if (!model) throw new Error("Indiquez le modèle");
    if (!colorName) throw new Error("Indiquez le nom de la couleur");
    const nominal = readNumber(nominalIn, parseGrams, "Poids net nominal");
    if (nominal === null || nominal <= 0) throw new Error("Poids net nominal : nombre de grammes positif attendu");
    if (codeIn.value.trim()) addCode(); // code saisi mais pas encore ajouté
    return {
      brand_id: Number(brandSel.value),
      model,
      material_id: Number(materialSel.value),
      color_name: colorName,
      color_hex: colorIn.value,
      translucent: translucentIn.checked,
      diameter_mm: Number(diamSel.value),
      nominal_net_g: nominal,
      note: noteIn.value.trim() || null,
      barcodes: [...codes],
    };
  }
  return { el, read };
}

// ---------- Création ----------

const SETTING_KEYS = ["nozzle_temp_c", "bed_temp_c", "chamber_temp_c", "speed_mm_s", "k_factor", "note"];

async function renderNew(root, query) {
  const fromId = query.from ? Number(query.from) : null;
  const [lists, source, sourceSettings] = await Promise.all([loadLists(),
    fromId ? api.get(`api/filaments/${fromId}`) : null,
    fromId ? api.get(`api/filaments/${fromId}/settings`) : []]);
  // Copie : mêmes marque, modèle, matière, diamètre, poids nominal et note ; couleur et codes-barres à saisir.
  const base = source && { brand_id: source.brand_id, model: source.model, material_id: source.material_id,
    diameter_mm: source.diameter_mm, nominal_net_g: source.nominal_net_g, note: source.note,
    color_name: "", color_hex: "#888888", translucent: false, barcodes: [] };
  const form = filamentForm(base, lists, { barcode: query.barcode });
  const save = h("button", { type: "submit", class: "btn primary" }, "Créer la référence");
  root.append(
    h("div", { class: "page-head" },
      h("h1", {}, source ? `Nouvelle référence (copie de ${source.label})` : "Nouvelle référence")),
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
            for (const st of sourceSettings) {
              try {
                await api.put(`api/filaments/${created.id}/settings/${st.nozzle_id}`,
                  Object.fromEntries(SETTING_KEYS.map((k) => [k, st[k]])));
              } catch {
                failedCopies += 1;
              }
            }
            if (failedCopies) {
              toast(`Référence créée, mais ${failedCopies} réglage(s) d'impression n'ont pas pu être copiés`);
              go(`#/reference/${created.id}`);
              return;
            }
            toast("Référence créée", "ok");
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
    const [f, settings, nozzles, lists, summaries, alerts] = await Promise.all([
      api.get(`api/filaments/${id}`), api.get(`api/filaments/${id}/settings`), api.get("api/nozzles"), loadLists(),
      api.get("api/filaments/summary"), api.get("api/stock-alerts")]);
    const alert = alerts.find((a) => a.filament_id === id) || null;
    const ctx = { f, settings, nozzles, lists, reload };
    // replaceChildren écrirait « null » pour un bloc absent (pas d'alerte) : on les retire
    root.replaceChildren(...[
      h("div", { class: "spool-head" },
        swatch(f.color_hex, "xl", f.translucent),
        h("div", {}, h("h1", {}, f.label),
          h("p", { class: "muted" }, `${f.diameter_mm} mm · ${grams(f.nominal_net_g)}`))),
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

const CUMUL_ROWS = [["commandee", "Commandées"], ["neuve", "Neuves"], ["entamee", "Entamées"], ["terminee", "Terminées"],
  ["vendue", "Vendues"], ["donnee", "Données"], ["jetee", "Jetées"]];

function cumulCard(sum) {
  const counts = sum?.counts ?? {};
  return h("section", { class: "card" },
    h("h2", {}, "Cumul"),
    h("p", { class: "strong" }, cumulText(counts), " · ", `${grams(sum?.remaining_g ?? 0)} restants`),
    h("dl", { class: "cumul-grid" }, CUMUL_ROWS.map(([k, label]) => h("div", {},
      h("dt", {}, label), h("dd", { class: "num" }, String(counts[k] ?? 0))))));
}

function barcodesCard(f) {
  return h("section", { class: "card" },
    h("h2", {}, "Codes-barres"),
    f.barcodes.length
      ? h("ul", { class: "list codes" }, f.barcodes.map((c) => h("li", { class: "code" }, h("span", { class: "num" }, c))))
      : h("p", { class: "muted" }, "Aucun code-barres. Ajoutez-en dans « Modifier la référence »."));
}

function settingsCard({ f, settings, nozzles, reload }) {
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
      + "Saisissez-les, ou copiez ceux d'une autre buse.");
  }
  return h("section", { class: "card" },
    h("h2", {}, "Réglages d'impression"),
    notice,
    ordered.length ? h("ul", { class: "list settings-list" }, ordered.map((n) => {
      const st = byNozzle.get(n.id);
      const sources = settings.filter((s) => s.nozzle_id !== n.id);
      return h("li", { class: "setting-row" },
        h("div", { class: "row-main" },
          h("span", { class: "row-title" }, n.label, n.mounted ? h("span", { class: "badge" }, "Montée") : null),
          st && settingsText(st) ? h("span", { class: "strong setting-text" }, settingsText(st)) : null,
          st && st.note ? h("span", { class: "row-sub" }, st.note) : null,
          st ? null : h("span", { class: "muted" }, "Aucun réglage")),
        h("div", { class: "row-actions" },
          h("button", { type: "button", class: "btn small", onclick: () => editSettings(f, n, st, reload) },
            st ? "Modifier" : "Saisir"),
          sources.length ? h("button", { type: "button", class: "btn small",
            onclick: () => copySettings(f, n, st, sources, reload) }, "Copier depuis…") : null,
          st ? h("button", { type: "button", class: "btn small danger", onclick: async () => {
            if (!(await confirmBox(`Supprimer les réglages pour la buse « ${n.label} » ?`, "Supprimer", true))) return;
            await attempt(async () => {
              await api.del(`api/filaments/${f.id}/settings/${n.id}`);
              toast("Réglages supprimés", "ok");
              await reload();
            });
          } }, "Supprimer") : null));
    })) : null);
}

/** Entier positif ou nul, null si vide. */
function readInt(input, label) {
  const v = readNumber(input, parseDecimal, label);
  if (v !== null && (!Number.isInteger(v) || v < 0)) throw new Error(`${label} : nombre entier positif attendu`);
  return v;
}

async function editSettings(f, nozzle, st, reload) {
  const val = (k) => (st && st[k] !== null && st[k] !== undefined ? String(st[k]) : "");
  const nozzleIn = numberInput(val("nozzle_temp_c"), "");
  const bedIn = numberInput(val("bed_temp_c"), "");
  const chamberIn = numberInput(val("chamber_temp_c"), "");
  const speedIn = numberInput(val("speed_mm_s"), "");
  const kIn = numberInput(val("k_factor"), "");
  const noteIn = h("textarea", { rows: 2 }, st?.note ?? "");
  const saved = await formModal(`Réglages — ${nozzle.label}`, [
    h("div", { class: "grid-2" },
      field("Température buse (°C)", nozzleIn),
      field("Température plateau (°C)", bedIn),
      field("Température caisson (°C)", chamberIn),
      field("Vitesse d'impression (mm/s)", speedIn),
      field("Facteur K", kIn)),
    field("Note", noteIn),
    h("p", { class: "hint" }, "Champ vide = non renseigné."),
  ], () => {
    const k = readNumber(kIn, parseDecimal, "Facteur K");
    if (k !== null && k < 0) throw new Error("Facteur K : nombre positif attendu");
    const body = {
      nozzle_temp_c: readInt(nozzleIn, "Température buse"),
      bed_temp_c: readInt(bedIn, "Température plateau"),
      chamber_temp_c: readInt(chamberIn, "Température caisson"),
      speed_mm_s: readInt(speedIn, "Vitesse d'impression"),
      k_factor: k,
      note: noteIn.value.trim() || null,
    };
    return api.put(`api/filaments/${f.id}/settings/${nozzle.id}`, body);
  });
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
    h("summary", {}, h("h2", {}, "Modifier la référence")),
    h("form", {
      onsubmit: (e) => {
        e.preventDefault();
        attempt(async () => {
          await api.put(`api/filaments/${f.id}`, form.read());
          toast("Référence enregistrée", "ok");
          await reload();
        });
      },
    },
    form.el,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn danger", onclick: async () => {
        const ok = await confirmBox(`Supprimer la référence « ${f.label} » ? Ses codes-barres et les réglages `
          + "d'impression liés à cette référence seront aussi supprimés.", "Supprimer", true);
        if (!ok) return;
        await attempt(async () => {
          await api.del(`api/filaments/${f.id}`);
          toast("Référence supprimée", "ok");
          go("#/references");
        });
      } }, "Supprimer la référence"),
      h("button", { type: "submit", class: "btn primary" }, "Enregistrer"))));
}
