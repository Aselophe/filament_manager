// Fiche bobine : restant, emplacement, actions rapides, sortie du stock, historique, photos, réglages, édition.
// Aussi le formulaire de création (#/bobine/nouvelle?filament_id=…&order_id=…).
import { openLabel } from "../labels.js";
import { api } from "../api.js";
import { shrinkPhoto } from "../image-resize.js";
import {
  amountInput, chf, dateFr, dateTimeFr, EXIT_LABELS, grams, nowLocalInput,
  outText, settingsText, spoolPlace, STATUS_LABELS, SUPPORT_LABELS, todayInput,
} from "../format.js";
import { isPrinterLocation, locationLabel, locationOptions } from "../locations.js";
import { lotSummary } from "../lot.js";
import { emptyCheck } from "../empty-check.js";
import { estimateLine } from "../print-estimate.js";
import { minusControls } from "../minus.js";
import { fullIcon, fullImage } from "../fullscreen.js";
import { endPhoto, openPicture } from "../print-picture.js";
import { quickPrint } from "../quick-print.js";
import { printNotes } from "../print-notes.js";
import { resultRows, resultSelect, weight } from "../print-results.js";
import { figuresRow } from "../print-live.js";
import { shortText } from "../print-trace.js";
import { toCheck } from "../spool-state.js";
import { parseAmountToCents, parseDecimal, parseGrams } from "../parse.js";
import {
  attempt, backLink, bar, confirmBox, errorLine, field, go, h, modal, numberInput, readNumber, select, setText, swatch, toast,
  whileBusy,
} from "../ui.js";
import { reviewBadges, reviewSuffix } from "../review.js";
import { remindWarnings } from "../warnings.js";
import { currencySymbol } from "../format.js";
import { useChart } from "../use-chart.js";
import { customerPicker } from "../customers.js";
import { matcher } from "../text-search.js";
import { knownFilament } from "../known-filament.js";
import { loadLists, newFilamentFields } from "./filaments.js";

export async function render(root, [id], query) {
  if (id === "nouvelle") await renderNew(root, query);
  else await renderSpool(root, Number(id));
}

// ---------- Aides ----------

function orderLabel(o) {
  return [dateFr(o.order_date), o.supplier || "sans fournisseur", o.order_number ? `n° ${o.order_number}` : null]
    .filter(Boolean).join(" — ");
}

function movedMessage(movedId) {
  if (movedId) toast(`La bobine n° ${movedId} qui occupait cet emplacement est passée en stock.`, "ok");
}

// ---------- Formulaire (création et édition) ----------

/** Choix de la référence : le menu « Référence » garde sa place, avec à côté la pastille de la couleur choisie,
 *  et au-dessus une recherche qui réduit le menu et propose les références trouvées en pastilles à toucher. */
function referencePicker(sel, filaments) {
  const preview = h("span", { class: "ref-preview" });
  const note = h("div", { class: "ref-review" }); // avis de la référence choisie
  const results = h("div", { class: "ref-results", role: "group", "aria-label": "Résultats de la recherche" });
  const all = [...sel.options].map((o) => [o.value, o.textContent]);
  const drawPreview = () => {
    const f = filaments.find((x) => String(x.id) === sel.value);
    preview.replaceChildren(f ? swatch(f.color_hex, "", f.translucent) : h("span", { class: "swatch empty-swatch" }));
    note.replaceChildren(...(f ? [reviewBadges(f.rating, f.usage_status), f.review ? h("span", { class: "hint" }, f.review) : null]
      .filter(Boolean) : []));
  };
  const choose = (f) => {
    sel.value = String(f.id);
    sel.dispatchEvent(new Event("change"));
    search.value = "";
    filter();
  };
  function filter() {
    const found = matcher(search.value);
    const keep = (label) => found([label]);
    const current = sel.value;
    sel.replaceChildren(...all.filter(([v, t]) => !v || v === current || keep(t))
      .map(([v, t]) => h("option", { value: v }, t)));
    sel.value = current;
    const hits = search.value.trim() ? filaments.filter((f) => keep(f.label)).slice(0, 8) : [];
    results.replaceChildren(...hits.map((f) => h("button", { type: "button", class: "ref-result", onclick: () => choose(f) },
      swatch(f.color_hex, "dot", f.translucent), f.label)));
    results.hidden = !hits.length;
  }
  const search = h("input", { type: "search", placeholder: "Rechercher (marque, couleur…)",
    "aria-label": "Rechercher un filament", autocomplete: "off", oninput: filter });
  sel.addEventListener("change", drawPreview);
  drawPreview();
  results.hidden = true;
  if (!sel.id) sel.id = "choix-reference";
  return h("div", { class: "field ref-picker" },
    h("label", { class: "field-label", for: sel.id }, "Filament"),
    filaments.length > 6 ? search : null,
    results,
    h("div", { class: "ref-select-row" }, preview, sel),
    note);
}

const NEW_NET_G = 1000; // filament d'une bobine neuve d'un nouveau filament, sauf autre poids tapé

/** Champs de la bobine ; read() renvoie le corps de POST/PUT api/spools plus quantity et price_mode
 * (création en lot) — spoolBody() retire ces deux champs. `fresh` (création) : champs d'un nouveau filament ; read() met
 * alors ses valeurs dans new_filament, et filament_id vaut null. */
function spoolForm(spool, refs, prefill = {}, fresh = null) {
  const { filaments, orders, brands } = refs;
  const filamentSel = select([["", "Choisir un filament…"],
    ...filaments.map((f) => [f.id, f.label + reviewSuffix(f.rating, f.usage_status)])],
    spool ? spool.filament_id : prefill.filament_id);
  const orderSel = select([["", "Sans commande"], ...orders.map((o) => [o.id, orderLabel(o)])],
    spool ? spool.order_id : prefill.order_id);
  const dateIn = h("input", { type: "date", value: spool ? spool.purchase_date : (prefill.order_id ? "" : todayInput()) });
  const priceIn = numberInput(spool ? amountInput(spool.price_cents) : "", "0.00");
  const initialIn = numberInput(spool ? spool.initial_net_g : "", "");
  const supportSel = select([["", "Non renseigné"], ["marque", SUPPORT_LABELS.marque], ["personnel", SUPPORT_LABELS.personnel]],
    spool ? spool.support : "");
  const tareIn = numberInput(spool ? spool.tare_g ?? "" : "", "");
  const locationSel = select(locationOptions(), spool ? spool.location : (prefill.order_id ? "COMMANDE" : "STOCK"));
  /** Plusieurs bobines : seulement « Stock » et les emplacements de stock (une place d'AMS ne prend qu'une bobine). */
  function setLocationChoices(several) {
    const keep = locationSel.value;
    const options = locationOptions({ printer: !several });
    locationSel.replaceChildren(...options.map(([code, label]) => h("option", { value: code }, label)));
    locationSel.value = options.some(([code]) => code === keep) ? keep : "STOCK";
  }
  const noteIn = h("textarea", { rows: 2 }, spool?.note ?? "");
  // Création seulement : plusieurs bobines identiques, prix par bobine ou pour le lot.
  const quantityIn = numberInput("1", "1");
  quantityIn.inputMode = "numeric";
  let priceMode = "unit";
  let several = false; // la liste d'emplacements est réduite pour plusieurs bobines
  const modeRadios = h("fieldset", { class: "radios span-2", hidden: true },
    h("legend", {}, "Le prix saisi est"),
    [["unit", "par bobine"], ["lot", "pour le lot"]].map(([value, label]) => h("label", { class: "radio" },
      h("input", { type: "radio", name: "price-mode", value, checked: value === "unit",
        onchange: () => { priceMode = value; updateLot(); } }), label)));
  const lotLine = h("p", { class: "strong span-2 lot-summary", "aria-live": "polite" });
  const locationField = field("Emplacement", locationSel);
  const quantity = () => {
    const n = Number(quantityIn.value.trim());
    return Number.isInteger(n) && n >= 1 && n <= 50 ? n : null;
  };
  function updateLot() {
    const n = quantity() ?? 1;
    modeRadios.hidden = n <= 1;
    if ((n > 1) !== several) {
      several = n > 1;
      setLocationChoices(several);
    }
    const price = parseAmountToCents(priceIn.value);
    setText(lotLine, Number.isNaN(price) ? "" : lotSummary(price, n, priceMode));
  }
  quantityIn.addEventListener("input", updateLot);
  priceIn.addEventListener("input", updateLot);
  const initialHint = h("span", { class: "hint" });
  const tareHint = h("span", { class: "hint" });

  function updateHints() {
    const f = isNew ? null : filaments.find((x) => String(x.id) === filamentSel.value);
    initialIn.placeholder = f ? String(f.nominal_net_g) : isNew ? String(NEW_NET_G) : "";
    setText(initialHint, isNew ? `Filament dans la bobine neuve. Vide = ${grams(NEW_NET_G)}` : f ? `Vide = poids habituel de ce filament (${grams(f.nominal_net_g)})` : "");
    const brand = f && brands.find((b) => b.id === f.brand_id);
    if (supportSel.value === "marque" && brand && brand.default_tare_g !== null) {
      setText(tareHint, `Laissé vide : le poids par défaut de la marque (${grams(brand.default_tare_g)})`);
      tareIn.placeholder = String(brand.default_tare_g);
    } else {
      setText(tareHint, "Le plastique ou le carton seul, sans filament ; sert à la pesée sur la balance.");
      tareIn.placeholder = "";
    }
  }
  filamentSel.addEventListener("change", updateHints);
  supportSel.addEventListener("change", updateHints);
  // Changement de commande : la date d'achat est vidée pour que le serveur prenne la date de la
  // nouvelle commande ; sans commande, une date est requise (date enregistrée, sinon aujourd'hui).
  orderSel.addEventListener("change", () => {
    dateIn.value = orderSel.value ? "" : (spool ? spool.purchase_date : todayInput());
  });

  const reference = h("div", { class: "span-2" }, referencePicker(filamentSel, filaments));
  const order = [field("Commande", orderSel), field("Date d'achat", dateIn, "Vide = date de la commande")];
  const price = field(`Prix d'achat (${currencySymbol()})`, priceIn);
  const weights = [field("Filament au départ (g)", initialIn, initialHint), field("Type de bobine", supportSel),
    field("Poids de la bobine vide (g)", tareIn, tareHint)];
  const note = h("div", { class: "span-2" }, field("Note", noteIn));
  let isNew = false; // « Nouveau filament » choisi
  let el, more;
  if (spool) {
    el = h("div", { class: "form-grid" }, reference, order, price, weights, note);
    updateHints();
  } else {
    // l'essentiel d'abord ; le reste sous « Plus de détails », ouvert quand la bobine s'ajoute à une commande
    const what = h("div", { class: "span-2 form-grid" }), extra = h("div", { class: "form-grid" });
    const tabs = [["Filament connu", false], ["Nouveau filament", true]].map(([label, value]) =>
      h("button", { type: "button", role: "tab", class: "tab", onclick: () => choose(value) }, label));
    const choose = (value) => {
      isNew = value;
      tabs.forEach((t, i) => t.setAttribute("aria-selected", String(Boolean(i) === value)));
      what.replaceChildren(...(value ? fresh.main : [reference]));
      extra.replaceChildren(...(value ? fresh.more : []));
      updateHints();
    };
    more = h("details", { class: "fold span-2 more-details", open: Boolean(prefill.order_id) }, h("summary", {}, "Plus de détails"),
      h("p", { class: "hint" }, "Commande, date, poids, type de bobine, note…"), extra, h("div", { class: "form-grid" }, order, weights, note));
    choose(!filaments.length);
    el = h("div", { class: "form-grid" },
      filaments.length ? h("div", { class: "tabs span-2", role: "tablist", "aria-label": "Filament" }, tabs) : null,
      what, price, field("Quantité", quantityIn, "Bobines identiques à créer (1 à 50)"), modeRadios, lotLine, locationField, more);
  }

  function read() {
    if (!isNew && !filamentSel.value) throw new Error("Choisissez un filament");
    const newFilament = isNew ? fresh.read() : null;
    try {
      return values(newFilament);
    } catch (e) {
      if (more) more.open = true; // le champ à corriger est peut-être replié
      throw e;
    }
  }

  function values(newFilament) {
    const n = spool ? 1 : quantity();
    if (n === null) throw new Error("Quantité : nombre entier de 1 à 50");
    const initial = readNumber(initialIn, parseGrams, "Filament au départ");
    // dit ici : refusé par le serveur, ce serait après la création du nouveau filament
    if (initial !== null && initial <= 0) throw new Error("Filament au départ : plus que 0 g attendu");
    const price = readNumber(priceIn, parseAmountToCents, "Prix d'achat");
    if (price < 0) throw new Error("Prix d'achat : 0 ou plus attendu");
    const tare = readNumber(tareIn, parseGrams, "Poids de la bobine vide");
    if (tare < 0) throw new Error("Poids de la bobine vide : 0 g ou plus attendu");
    if (!dateIn.value && !orderSel.value) throw new Error("Indiquez la date d'achat");
    return {
      quantity: n,
      price_mode: priceMode,
      filament_id: isNew ? null : Number(filamentSel.value),
      new_filament: newFilament,
      order_id: orderSel.value ? Number(orderSel.value) : null,
      purchase_date: dateIn.value || null,
      price_cents: price,
      initial_net_g: initial ?? (isNew ? NEW_NET_G : null),
      support: supportSel.value || null,
      tare_g: tare,
      location: spool ? spool.location : locationSel.value,
      note: noteIn.value.trim() || null,
    };
  }
  return { el, read };
}

/** Corps de POST/PUT api/spools (sans les champs de lot ni ceux d'un nouveau filament). */
function spoolBody({ quantity, price_mode: _mode, new_filament: _new, ...body }) {
  return body;
}

async function loadRefs() {
  const [filaments, orders, brands] = await Promise.all(
    [api.get("api/filaments"), api.get("api/orders"), api.get("api/brands")]);
  return { filaments, orders, brands };
}

// ---------- Création ----------

async function renderNew(root, query) {
  const [refs, lists] = await Promise.all([loadRefs(), loadLists()]);
  root.append(h("div", { class: "page-head" }, h("h1", {}, "Nouvelle bobine")));
  const form = spoolForm(null, refs, { filament_id: query.filament_id, order_id: query.order_id }, newFilamentFields(lists));
  /** Référence du nouveau filament : celle qui existe déjà, sinon créée ; un nouvel essai retrouve celle du premier. */
  let madeId = null;
  const filamentFor = async (values) => {
    if (!values.new_filament) return values.filament_id;
    const known = knownFilament(refs.filaments, values.new_filament);
    if (known) return known.id;
    const created = await api.post("api/filaments", { ...values.new_filament, nominal_net_g: values.initial_net_g });
    refs.filaments.push(created);
    madeId = created.id;
    return created.id;
  };
  const save = h("button", { type: "submit", class: "btn primary" }, "Créer la bobine");
  root.append(h("form", {
    class: "card",
    onsubmit: (e) => {
      e.preventDefault();
      attempt(async () => {
        save.disabled = true;
        try {
          const values = form.read();
          values.filament_id = await filamentFor(values);
          if (values.quantity > 1) {
            await api.post("api/spools/batch",
              { quantity: values.quantity, price_mode: values.price_mode, spool: spoolBody(values) });
            toast(`${values.quantity} bobines ajoutées`, "ok");
            go(values.order_id ? `#/commande/${values.order_id}` : "#/bobines");
            return;
          }
          const created = await api.post("api/spools", spoolBody(values));
          toast(values.new_filament && values.filament_id !== madeId ? "Bobine créée : vous aviez déjà ce filament" : "Bobine créée", "ok");
          movedMessage(created.moved_to_stock);
          go(`#/bobine/${created.id}`);
        } finally {
          save.disabled = false;
        }
      });
    },
  }, form.el, h("div", { class: "actions" }, h("a", { class: "btn", href: "#/bobines" }, "Annuler"), save)));
}

// ---------- Fiche ----------

async function renderSpool(root, id) {
  const open = { prints: false, fix: false, noted: null }; // parties dépliées (gardées quand la fiche est redessinée), impression juste notée
  async function draw() {
    const [spool, events, photos, refs, nozzles, prints, estimate] = await Promise.all([
      api.get(`api/spools/${id}`), api.get(`api/spools/${id}/events`), api.get(`api/spools/${id}/photos`),
      loadRefs(), api.get("api/nozzles"), api.get(`api/prints/by-spool/${id}`),
      api.get(`api/prints/estimate/${id}`).catch(() => null)]); // en moins, elle n'empêche pas la fiche
    const settings = await api.get(`api/filaments/${spool.filament_id}/settings`);
    const ctx = { spool, events, prints, estimate, open, photos, refs, nozzles, settings, reload };
    root.replaceChildren(...[
      backLink("#/bobines", "Bobines"),
      header(spool),
      remainingCard(ctx),
      actionsCard(ctx),
      spool.exit_at ? exitCard(ctx) : null,
      settingsCard(ctx),
      infoCard(ctx),
      printsCard(ctx),
      historyCard(ctx),
      photosCard(ctx),
      editCard(ctx),
    ].filter(Boolean));
  }
  /** `noted` : impression juste notée par « −50 g », à montrer ; tout autre changement la fait oublier. */
  async function reload(noted = null) {
    open.noted = noted;
    const y = window.scrollY;
    await attempt(draw);
    window.scrollTo(0, y);
  }
  await draw();
}

function header(s) {
  const p = Math.max(0, Math.min(100, s.percent || 0));
  const hex = /^#[0-9a-fA-F]{6}$/.test(s.color_hex || "") ? s.color_hex : "#888888";
  return h("div", { class: "spool-head", style: `--spool: ${hex}` },
    h("span", { class: "ring xl", style: `--p: ${p}%` }, swatch(s.color_hex, "xl", s.translucent),
      h("span", { class: "ring-label num", "aria-hidden": "true" }, `${p} %`)),
    h("div", {},
      h("h1", {}, s.label),
      h("p", { class: "muted" },
        // sortie ou terminée : « Vendue le 03.11.2026 » dit déjà tout
        h("span", { class: `status status-${s.status}` }, spoolPlace(s, locationLabel).out ? outText(s) : toCheck(s) ? "À vérifier" : STATUS_LABELS[s.status]),
        ` · n° ${s.id}${spoolPlace(s, locationLabel).out ? "" : ` · ${locationLabel(s.location)}`}`),
      s.status === "sortie" && s.exit_type === "vendue"
        ? h("p", { class: "sold-to" }, "Client : ", s.sale_customer
          ? h("a", { href: `#/client/${s.sale_customer.id}`, translate: "no" }, s.sale_customer.name) : "inconnu")
        : null,
      s.exit_at || s.status === "terminee" ? null // plus rien à étiqueter
        : h("button", { type: "button", class: "btn small", onclick: () => openLabel(s.id) }, "Étiquette")));
}

function remainingCard({ spool: s, prints, estimate, open, reload }) {
  const noted = prints.prints.find((p) => p.id === open.noted);
  const exited = Boolean(s.exit_at);
  const modes = [["percent", "%"], ["net", "Grammes"], ["gross", "Balance"]];
  let mode = "percent";
  const input = h("input", { type: "text", inputmode: "decimal", autocomplete: "off", class: "big-input",
    "aria-label": "Nouveau restant", disabled: exited });
  const unit = h("span", { class: "unit" });
  const hint = h("p", { class: "hint" });
  const save = h("button", { type: "submit", class: "btn primary", disabled: exited }, "Enregistrer");
  const tabs = modes.map(([m, label]) => h("button", {
    type: "button", role: "tab", class: "tab", disabled: exited,
    onclick: () => { mode = m; update(); input.focus(); },
  }, label));

  function update() {
    tabs.forEach((t, i) => t.setAttribute("aria-selected", String(modes[i][0] === mode)));
    save.disabled = exited;
    if (mode === "percent") {
      unit.textContent = "%";
      input.placeholder = String(s.percent);
      setText(hint, `Pourcentage du filament au départ (${grams(s.initial_net_g)}).`);
    } else if (mode === "net") {
      unit.textContent = "g";
      input.placeholder = String(s.remaining_g);
      setText(hint, `Filament restant, sans le support (0 à ${grams(s.initial_net_g)}).`);
    } else {
      unit.textContent = "g";
      input.placeholder = "";
      if (s.effective_tare_g === null) {
        setText(hint, "Poids de la bobine vide inconnu : indiquez-le dans « Modifier la fiche ».");
        save.disabled = true;
      } else {
        setText(hint, `Poids lu sur la balance ; la bobine vide (${grams(s.effective_tare_g)}) est déduite.`);
      }
    }
  }
  update();

  const form = h("form", {
    class: "remaining-form",
    onsubmit: (e) => {
      e.preventDefault();
      attempt(async () => {
        const value = parseDecimal(input.value);
        if (value === null) throw new Error("Saisissez une valeur");
        if (Number.isNaN(value)) throw new Error("Nombre invalide");
        await api.post(`api/spools/${s.id}/remaining`, { mode, value });
        toast("Restant enregistré", "ok");
        await reload();
      });
    },
  },
  toCheck(s) ? null : minusControls(s, reload),
  noted ? quickPrint(noted, () => reload(noted.id)) : null, // sous les boutons : ils ne bougent pas entre deux touchers
  h("details", { class: "fold fix-remaining", open: toCheck(s) || open.fix, ontoggle: (e) => { open.fix = e.currentTarget.open; } },
    h("summary", {}, "Corriger le restant"),
    h("div", { class: "tabs", role: "tablist", "aria-label": "Mode de saisie" }, tabs),
    h("div", { class: "input-row" }, h("span", { class: "input-unit" }, input, unit), save),
    hint));

  return h("section", { class: "card" },
    h("h2", {}, "Restant"),
    h("div", { class: "remaining-big" }, bar(s.percent),
      h("span", { class: "num strong" }, `${s.percent} %`),
      h("span", { class: "num" }, `${grams(s.remaining_g)} / ${grams(s.initial_net_g)}`)),
    estimateLine(s, estimate, reload),
    exited ? h("p", { class: "muted" }, "Bobine sortie du stock : le restant ne peut plus être modifié.")
      : s.status === "commandee"
        ? h("p", { class: "muted" }, "Bobine commandée : quand elle arrive, rangez-la (Emplacement, ci-dessous) pour noter son restant.")
        : toCheck(s) ? [emptyCheck(s, reload), form] : form);
}

function actionsCard(ctx) {
  const { spool: s, reload } = ctx;
  const exited = Boolean(s.exit_at);
  const finished = s.status === "terminee";
  const locSel = select(locationOptions(), s.location,
    { disabled: exited || finished, "aria-label": "Emplacement" });
  locSel.addEventListener("change", () => attempt(async () => {
    const r = await api.put(`api/spools/${s.id}/location`, { location: locSel.value });
    toast(`Bobine placée : ${locationLabel(r.spool.location)}`, "ok");
    movedMessage(r.moved_to_stock);
    if (isPrinterLocation(r.spool.location)) await remindWarnings(r.spool, locationLabel(r.spool.location));
    await reload();
    return true;
  }).then((ok) => { if (!ok) locSel.value = s.location; }));

  const buttons = [];
  if (!exited && s.status !== "terminee" && s.status !== "commandee") {
    buttons.push(h("button", { type: "button", class: "btn", onclick: async () => {
      const left = s.remaining_g > 0 ? ` Il reste encore ${grams(s.remaining_g)} (${s.percent} %) selon l'appli.` : "";
      if (!(await confirmBox(`Cette bobine est finie ?${left} Le restant passe à 0 g${isPrinterLocation(s.location)
        ? ` et ${locationLabel(s.location)} se libère` : ""}.`, "Oui, elle est finie"))) return;
      await attempt(async () => {
        await api.post(`api/spools/${s.id}/finish`, {});
        toast("Bobine terminée", "ok");
        await reload();
      });
    } }, "Bobine finie"));
  }
  if (!exited) {
    buttons.push(h("button", { type: "button", class: "btn", onclick: () => openExitDialog(ctx) }, "Vendre, donner ou jeter"));
  }
  const rare = [];
  rare.push(h("button", { type: "button", class: "btn small ghost", onclick: () => attempt(async () => {
    const copy = await api.post(`api/spools/${s.id}/duplicate`);
    toast(`Copie créée (n° ${copy.id})`, "ok");
    go(`#/bobine/${copy.id}`);
  }) }, "Dupliquer"));
  rare.push(h("button", { type: "button", class: "btn small ghost danger", onclick: async () => {
    if (!(await confirmBox("Supprimer définitivement cette bobine, son historique et ses photos ?", "Supprimer", true))) return;
    await attempt(async () => {
      await api.del(`api/spools/${s.id}`);
      toast("Bobine supprimée", "ok");
      go("#/bobines");
    });
  } }, "Supprimer"));

  return h("section", { class: "card" },
    h("h2", {}, "Actions"),
    exited || finished
      ? h("div", { class: "field" }, h("span", { class: "field-label" }, "Emplacement"),
        h("p", { class: "muted" }, `${exited ? "Bobine sortie du stock" : "Bobine terminée"} : elle n'est plus rangée nulle part.`))
      : field("Emplacement", locSel,
        s.status === "commandee" ? "Commandée, pas encore arrivée : choisissez où la ranger quand elle arrive." : null),
    buttons.length ? h("div", { class: "actions wrap" }, buttons) : null,
    // actions rares, à part et plus discrètes
    h("div", { class: "actions wrap rare-actions" }, rare));
}

function exitCard(ctx) {
  const { spool: s, reload } = ctx;
  const lines = [h("p", {}, h("strong", {}, EXIT_LABELS[s.exit_type] || s.exit_type), ` le ${dateTimeFr(s.exit_at)}`)];
  if (s.exit_type === "vendue") {
    lines.push(h("p", {}, `Prix de vente : ${chf(s.sale_price_cents)}`));
    lines.push(h("p", { class: s.sale_profit_cents < 0 ? "low-text" : "" }, `Bénéfice : ${chf(s.sale_profit_cents)}`));
    lines.push(h("p", {}, "Client : ", s.sale_customer
      ? h("a", { href: `#/client/${s.sale_customer.id}`, translate: "no" }, s.sale_customer.name) : "inconnu"));
  }
  return h("section", { class: "card exit-card" },
    h("h2", {}, "Sortie du stock"),
    lines,
    h("div", { class: "actions wrap" },
      h("button", { type: "button", class: "btn", onclick: () => openExitDialog(ctx) }, "Corriger la sortie"),
      h("button", { type: "button", class: "btn", onclick: async () => {
        if (!(await confirmBox("Annuler la sortie du stock ? La bobine redevient disponible en stock.", "Annuler la sortie"))) return;
        await attempt(async () => {
          await api.del(`api/spools/${s.id}/exit`);
          toast("Sortie annulée", "ok");
          await reload();
        });
      } }, "Annuler la sortie")));
}

async function openExitDialog({ spool: s, reload }) {
  const correcting = Boolean(s.exit_at);
  const saved = await modal(correcting ? "Corriger la sortie" : "Vendre, donner ou jeter", (close) => {
    let type = s.exit_type || "vendue";
    let costCents = null;
    let priceTouched = correcting && s.sale_price_cents !== null;
    const types = Object.entries(EXIT_LABELS).map(([value, label]) => h("label", { class: "radio" },
      h("input", { type: "radio", name: "exit-type", value, checked: value === type,
        onchange: () => { type = value; update(); } }), label));
    const dateIn = h("input", { type: "datetime-local",
      value: correcting ? s.exit_at.slice(0, 16) : nowLocalInput() });
    const priceIn = numberInput(priceTouched ? amountInput(s.sale_price_cents) : "", "0.00");
    priceIn.addEventListener("input", () => { priceTouched = true; update(); });
    const priceField = field(`Prix de vente (${currencySymbol()})`, priceIn, "Proposé : la valeur du filament restant.");
    const picker = customerPicker(correcting ? s.sale_customer : null);
    const costLine = h("p", { class: "muted" }, "Calcul de la valeur restante…");
    const resultLine = h("p", { class: "strong" });
    const err = errorLine();
    const save = h("button", { type: "submit", class: "btn primary" }, "Enregistrer");

    function update() {
      priceField.hidden = type !== "vendue";
      picker.el.hidden = type !== "vendue";
      if (costCents === null) { resultLine.textContent = ""; return; }
      if (type === "vendue") {
        const price = parseAmountToCents(priceIn.value);
        setText(resultLine, price === null || Number.isNaN(price) ? ""
          : s.price_cents === null ? "Bénéfice inconnu : cette bobine n'a pas de prix d'achat."
            : `Bénéfice de la vente : ${price - costCents >= 0 ? "+" : ""}${chf(price - costCents)}`);
      } else {
        setText(resultLine, `${type === "donnee" ? "Don" : "Perte"} : ${chf(costCents)}`);
      }
    }

    let previewToken = 0;
    async function preview(at) {
      const t = ++previewToken;
      const qs = at ? `?at=${encodeURIComponent(at)}` : "";
      try {
        const r = await api.get(`api/spools/${s.id}/exit-preview${qs}`);
        if (t !== previewToken) return;
        costCents = r.exit_cost_cents;
        setText(costLine, `Valeur du filament restant : ${chf(costCents)}`);
        if (!priceTouched) priceIn.value = amountInput(costCents);
        err.show("");
      } catch (e) {
        if (t !== previewToken) return;
        costCents = null;
        setText(costLine, "");
        err.show(e.message);
      }
      update();
    }
    // Date non modifiée : date enregistrée (correction) ou « maintenant » choisi par le serveur (à la
    // seconde, jamais avant le dernier relevé) ; la valeur affichée est arrondie à la minute.
    let dateTouched = false;
    const chosenAt = () => (dateTouched ? dateIn.value || null : (correcting ? s.exit_at : null));
    dateIn.addEventListener("change", () => { dateTouched = true; preview(chosenAt()); });
    preview(chosenAt());
    update();

    return h("form", {
      onsubmit: async (e) => {
        e.preventDefault();
        try {
          let sale = null;
          if (type === "vendue") {
            sale = parseAmountToCents(priceIn.value);
            if (sale === null) throw new Error("Prix de vente requis");
            if (Number.isNaN(sale)) throw new Error("Prix de vente : nombre invalide");
          }
          // correction : une date vide déplacerait la sortie à maintenant
          if (correcting && !dateIn.value) throw new Error("Date de sortie requise");
          const body = { type, at: chosenAt(), sale_price_cents: sale, customer_id: type === "vendue" ? picker.value() : null };
          save.disabled = true;
          const r = correcting ? await api.put(`api/spools/${s.id}/exit`, body) : await api.post(`api/spools/${s.id}/exit`, body);
          close(r);
        } catch (ex) {
          err.show(ex.message);
        } finally {
          save.disabled = false;
        }
      },
    },
    h("fieldset", { class: "radios" }, h("legend", {}, "Que devient-elle ?"), types),
    field("Date", dateIn),
    priceField,
    picker.el,
    costLine,
    resultLine,
    err,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn", onclick: () => close(null) }, "Annuler"), save));
  });
  if (saved) {
    toast(correcting ? "Sortie corrigée" : "Bobine sortie du stock", "ok");
    await reload();
  }
}

function settingsCard({ spool: s, nozzles, settings }) {
  const mounted = nozzles.find((n) => n.mounted);
  let body;
  if (!mounted) {
    body = h("p", { class: "muted" }, "Aucune buse montée. ", h("a", { href: "#/buses" }, "Choisir la buse montée"));
  } else {
    const st = settings.find((p) => p.nozzle_id === mounted.id);
    body = [
      h("p", { class: "muted" }, `Buse montée : ${mounted.label}`),
      st && (settingsText(st) || st.note)
        ? [settingsText(st) ? h("p", { class: "strong" }, settingsText(st)) : null, st.note ? h("p", {}, st.note) : null]
        : h("p", { class: "muted" }, "Aucun réglage pour cette buse."),
    ];
  }
  return h("section", { class: "card" },
    h("h2", {}, "Réglages d'impression"),
    body,
    h("a", { class: "btn small", href: `#/reference/${s.filament_id}` }, "Réglages de ce filament"));
}

function infoCard({ spool: s, refs }) {
  const order = refs.orders.find((o) => o.id === s.order_id);
  const known = (label, value, shown) => (value === null || value === undefined || value === "" ? null : [label, shown ?? value]);
  // seulement ce qui est renseigné : le reste s'ajoute avec « Modifier »
  const rows = [
    ["Matière", s.material],
    ["Marque", s.brand],
    known("Fournisseur", s.supplier),
    order ? ["Commande", h("a", { href: `#/commande/${order.id}` }, orderLabel(order))] : null,
    known("Date d'achat", s.purchase_date, dateFr(s.purchase_date)),
    known("Prix d'achat", s.price_cents, chf(s.price_cents)),
    s.fee_share_cents ? ["Part des frais", chf(s.fee_share_cents)] : null,
    s.fee_share_cents ? ["Coût réel", chf(s.real_cost_cents)] : null,
    known("Coût au kg", s.cost_per_kg_cents, chf(s.cost_per_kg_cents)),
    ["Filament au départ", grams(s.initial_net_g)],
    known("Type de bobine", SUPPORT_LABELS[s.support]),
    known("Bobine vide", s.effective_tare_g, `${grams(s.effective_tare_g)}${s.tare_g === null ? " (défaut de la marque)" : ""}`),
    known("Entamée le", s.opened_at, dateTimeFr(s.opened_at)),
    known("Terminée le", s.finished_at, dateTimeFr(s.finished_at)),
    s.chip ? ["Puce Bambu Lab", "Reconnue par l'AMS"] : null,
    known("Note", s.note),
  ].filter(Boolean);
  return h("section", { class: "card" },
    h("div", { class: "card-head" }, h("h2", {}, "Informations"),
      h("button", { type: "button", class: "btn small", "aria-label": "Modifier la fiche", onclick: () => {
        const edit = document.querySelector("details.edit-card");
        edit.open = true;
        edit.scrollIntoView({ block: "start" });
        edit.querySelector("summary").focus({ preventScroll: true });
      } }, "Modifier")),
    h("dl", { class: "info" }, rows.map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])));
}

/** Impressions faites avec cette bobine : chiffres par résultat, et celui de chacune à changer ; null s'il n'y en a pas. */
function printsCard({ prints, open, reload }) {
  if (!prints.prints.length) return null;
  return h("section", { class: "card print-results" },
    h("h2", {}, "Impressions"),
    resultRows(prints),
    h("details", { class: "fold", open: open.prints, ontoggle: (e) => { open.prints = e.currentTarget.open; } },
      h("summary", {}, `Voir les impressions (${prints.prints.length})`),
      h("ul", { class: "list" }, prints.prints.map((p) => [p, printNotes(p)]).map(([p, own]) => h("li", { class: "row item-row" }, openPicture(p.picture, p.name || "Impression sans nom") || endPhoto(p.photo, p.name || "Impression sans nom", true),
        h("span", { class: "row-main" }, h("span", { class: "row-title" }, p.name ? h("span", { translate: "no" }, p.name) : "Impression sans nom"), own.marks,
          h("span", { class: "row-sub" }, dateTimeFr(p.ended_at), " · ", weight(p.grams),
            p.completed ? null : [" · ", h("span", { class: "print-ratee" }, "Arrêtée : ratée")])),
        resultSelect(p, () => reload()), own.button, own.text, figuresRow(shortText(p)?.split(" · ") || []))))));
}

function historyCard({ spool: s, events, reload }) {
  const items = [h("li", { class: "event" },
    h("span", { class: "event-main" }, h("span", {}, "Filament au départ"),
      h("span", { class: "num strong" }, grams(s.initial_net_g))))];
  for (const e of events) {
    const used = e.before_g - e.remaining_g;
    items.push(h("li", { class: "event" },
      h("span", { class: "event-main" },
        h("span", {}, dateTimeFr(e.at)),
        h("span", { class: "num strong" }, grams(e.remaining_g)),
        h("span", { class: "num muted" }, used >= 0 ? `−${grams(used)}` : `+${grams(-used)}`)),
      h("button", { type: "button", class: "btn small", onclick: () => editEvent(s, e, reload) }, "Modifier")));
  }
  if (s.exit_at) {
    items.push(h("li", { class: "event" }, h("span", { class: "event-main" },
      h("span", {}, dateTimeFr(s.exit_at)), h("span", { class: "strong" }, `Sortie : ${EXIT_LABELS[s.exit_type]}`))));
  }
  return h("section", { class: "card" },
    h("h2", {}, "Historique du restant"),
    useChart(events, s.initial_net_g),
    h("ul", { class: "list events" }, items),
    events.length ? null : h("p", { class: "muted" }, "Aucun relevé pour l'instant."));
}

async function editEvent(s, e, reload) {
  const changed = await modal("Modifier le relevé", (close) => {
    const atIn = h("input", { type: "datetime-local", value: e.at.slice(0, 16) });
    const gIn = numberInput(e.remaining_g, "");
    const err = errorLine();
    return h("form", {
      onsubmit: async (ev) => {
        ev.preventDefault();
        try {
          const g = parseGrams(gIn.value);
          if (g === null || Number.isNaN(g)) throw new Error("Restant : nombre de grammes attendu");
          if (!atIn.value) throw new Error("Date requise");
          // date inchangée : garder les secondes enregistrées (le champ s'arrête à la minute)
          const at = atIn.value === e.at.slice(0, 16) ? e.at : atIn.value;
          await api.put(`api/events/${e.id}`, { at, remaining_g: g });
          close(true);
        } catch (ex) {
          err.show(ex.message);
        }
      },
    },
    field("Date", atIn),
    field("Restant (g)", gIn, `0 à ${grams(s.initial_net_g)}`),
    err,
    h("div", { class: "actions" },
      h("button", { type: "button", class: "btn danger", onclick: async () => {
        if (!(await confirmBox(`Supprimer le relevé du ${dateTimeFr(e.at)} (${grams(e.remaining_g)}) ?`,
          "Supprimer", true))) return;
        try {
          await api.del(`api/events/${e.id}`);
          close(true);
        } catch (ex) {
          err.show(ex.message);
        }
      } }, "Supprimer le relevé"),
      h("button", { type: "submit", class: "btn primary" }, "Enregistrer")));
  });
  if (changed) {
    toast("Historique mis à jour", "ok");
    await reload();
  }
}

function photosCard({ spool: s, photos, reload }) {
  const fileIn = h("input", { type: "file", accept: "image/*", capture: "environment", class: "visually-hidden",
    onchange: () => {
      const file = fileIn.files[0];
      if (!file) return;
      attempt(async () => {
        await api.upload(`api/spools/${s.id}/photos`, await shrinkPhoto(file));
        toast("Photo ajoutée", "ok");
        await reload();
      });
    } });
  return h("section", { class: "card" },
    h("h2", {}, "Photos"),
    photos.length
      ? h("div", { class: "photos" }, photos.map((p) => h("figure", { class: "photo" },
        h("button", { type: "button", class: "photo-open", title: "Plein écran", onclick: () => fullImage(`Photo de la bobine n° ${s.id}`, p.url, `Photo de la bobine n° ${s.id}`) },
          h("img", { src: p.url, alt: `Photo de la bobine n° ${s.id}`, loading: "lazy" }), fullIcon()),
        h("button", { type: "button", class: "btn small danger", onclick: async () => {
          if (!(await confirmBox("Supprimer cette photo ?", "Supprimer", true))) return;
          await attempt(async () => {
            await api.del(`api/photos/${p.id}`);
            await reload();
          });
        } }, "Supprimer"))))
      : h("p", { class: "muted" }, "Aucune photo."),
    h("label", { class: "btn" }, fileIn, "Prendre ou choisir une photo"));
}

function editCard({ spool: s, refs, reload }) {
  const form = spoolForm(s, refs);
  return h("details", { class: "card edit-card" },
    h("summary", {}, h("h2", {}, "Modifier la fiche")),
    h("form", {
      onsubmit: (e) => {
        e.preventDefault();
        attempt(async () => {
          await api.put(`api/spools/${s.id}`, spoolBody(form.read()));
          toast("Fiche enregistrée", "ok");
          await reload();
        });
      },
    }, form.el, h("div", { class: "actions" }, h("button", { type: "submit", class: "btn primary" }, "Enregistrer"))));
}
