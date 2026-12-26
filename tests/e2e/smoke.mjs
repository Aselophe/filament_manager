// Parcours de bout en bout dans Chrome (playwright-core) contre un serveur lancé sur une base vide.
// Usage : node tests/e2e/smoke.mjs   (variables : CHROME = chemin du navigateur, SHOTS = dossier de captures,
//   ADDON = filament_manager_beta pour tester la bêta, PYTHON = interpréteur si pas de .venv)
import { execFileSync, spawn } from "node:child_process";
import { mkdtempSync, mkdirSync, rmSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const PORT = 8765 + Math.floor(Math.random() * 1000);
const BASE = `http://127.0.0.1:${PORT}`;
const CHROME = process.env.CHROME || ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]
  .find((p) => existsSync(p));
const SHOTS = process.env.SHOTS;
const ADDON = process.env.ADDON || "filament_manager";

const dataDir = mkdtempSync(join(tmpdir(), "filaments-e2e-"));
const shareDir = join(dataDir, "share"); // dossier partagé de Home Assistant simulé
mkdirSync(shareDir);
const PY = process.env.PYTHON || join(ROOT, ".venv", "bin", "python");
const server = spawn(PY,
  ["-m", "uvicorn", "app.main:app", "--port", String(PORT), "--log-level", "warning"],
  { cwd: join(ROOT, ADDON), env: { ...process.env, DATA_DIR: join(dataDir, "data"), SHARE_DIR: shareDir }, stdio: "inherit" });

async function api(method, path, body) {
  const r = await fetch(`${BASE}/${path}`, { method, headers: { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(`${method} ${path} : ${r.status} ${JSON.stringify(data)}`);
  return data;
}

async function waitServer() {
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch(`${BASE}/api/health`)).ok) return; } catch { /* pas encore prêt */ }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error("serveur injoignable");
}

const BETA = ADDON.endsWith("_beta");
const CHIPS = existsSync(join(ROOT, ADDON, "app/services/print_chips.py"));
const FAILED = existsSync(join(ROOT, ADDON, "app/services/print_results.py"));
const QUICK = existsSync(join(ROOT, ADDON, "app/static/js/quick-print.js"));
const PLAIN = existsSync(join(ROOT, ADDON, "app/static/js/print-plain.js"));
const SHORT_STATS = existsSync(join(ROOT, ADDON, "app/static/js/fold-card.js"));
const ONE_FORM = existsSync(join(ROOT, ADDON, "app/static/js/known-filament.js"));
const CAMERA_WEBRTC = existsSync(join(ROOT, ADDON, "app/services/camera_webrtc.py"));
const CAMERA_LIVE = existsSync(join(ROOT, ADDON, "app/services/camera_live.py"));
const END_PHOTO = existsSync(join(ROOT, ADDON, "app/services/print_photos.py"));
const PICTURES = existsSync(join(ROOT, ADDON, "app/services/print_pictures.py"));
const FIGURES = existsSync(join(ROOT, ADDON, "app/services/print_figures.py"));
const TRACE = existsSync(join(ROOT, ADDON, "app/services/print_trace.py"));
const CORRECT = existsSync(join(ROOT, ADDON, "app/services/print_correct.py"));
const NOTES = existsSync(join(ROOT, ADDON, "app/static/js/print-notes.js"));
const DONE = existsSync(join(ROOT, ADDON, "app/static/js/print-done.js"));
const STORAGE = existsSync(join(ROOT, ADDON, "app/services/print_retention.py"));
const USE_CHART = existsSync(join(ROOT, ADDON, "app/static/js/use-chart.js"));
const PICK_FILTERS = existsSync(join(ROOT, ADDON, "app/static/js/pick-filters.js"));
const STORE_DOUBT = readFileSync(join(ROOT, ADDON, "app/static/js/print-live.js"), "utf8").includes("Ranger la bobine");
const FULL = existsSync(join(ROOT, ADDON, "app/static/js/fullscreen.js"));
const QUALITY = existsSync(join(ROOT, ADDON, "app/static/js/explain.js"));
// mots changés par la bêta 0.7.31 : le module normal garde les anciens jusqu'à la prochaine version officielle
const NEW_WORDS = { "Référence": "Filament", "Références": "Filaments", "référence": "filament", "Une référence": "Un filament",
  "Créer la référence": "Créer le filament", "1 référence": "1 filament", "Rechercher une référence": "Rechercher un filament",
  "Aucune référence ne correspond.": "Aucun filament ne correspond.", "Voir la référence": "Voir le filament",
  "Modifier la référence": "Modifier le filament", "Associer à une référence existante": "Associer à un filament existant",
  "Sortir du stock": "Vendre, donner ou jeter", "Ignorer": "Ne rien retirer", "Les plus utilisées": "Les plus utilisés" };
const w = (old) => (QUALITY ? NEW_WORDS[old] ?? old : old);
const OUT = "Vendues, données ou jetées";
// dates des données : année en cours (« Cette année », groupes ouverts par défaut) et précédente
const YEAR = new Date().getFullYear();
const LAST = YEAR - 1;
const steps = [];
const step = (name, fn) => steps.push([name, fn]);

let browser;
let failed = 0;
try {
  await waitServer();
  // Données de départ
  const brand = await api("POST", "api/brands", { name: "Bambu Lab" });
  const pla = (await api("GET", "api/materials")).find((m) => m.name === "PLA");
  const types = await api("GET", "api/nozzle-types");
  const nozzle = await api("POST", "api/nozzles", { brand: "Bambu", type_id: types[0].id, diameter_mm: 0.4 });
  await api("POST", `api/nozzles/${nozzle.id}/mount`);
  const galaxy = await api("POST", "api/filaments", { brand_id: brand.id, model: "PLA Galaxy", material_id: pla.id,
    color_name: "Vert", color_hex: "#388E3C", nominal_net_g: 750, note: "note source", barcodes: ["6975337031234"] });
  await api("PUT", `api/filaments/${galaxy.id}/settings/${nozzle.id}`, { nozzle_temp_c: 227, bed_temp_c: 60 });
  await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-01-01` });
  const poly = await api("POST", "api/brands", { name: "Polymaker" });
  const petg = await api("POST", "api/filaments", { brand_id: poly.id, model: "PolyLite", material_id:
    (await api("GET", "api/materials")).find((m) => m.name === "PETG").id, color_name: "Noir", color_hex: "#000000" });
  await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-01-01` });

  browser = await chromium.launch({ executablePath: CHROME, headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "fr-FR" });
  page.setDefaultTimeout(5000);
  const pageErrors = [];
  page.on("pageerror", (e) => pageErrors.push(e.message));
  // espaces insécables de l'affichage (bêta) : lues comme des espaces ordinaires
  const proto = Object.getPrototypeOf(page.locator("body"));
  for (const name of ["innerText", "allInnerTexts"]) {
    const read = proto[name];
    const plain = (t) => t.replaceAll("\u00a0", " ");
    proto[name] = async function (...args) {
      const r = await read.apply(this, args);
      return Array.isArray(r) ? r.map(plain) : plain(r);
    };
  }
  // rechargement complet : la vue lue est forcément celle demandée
  const open = async (hash) => {
    await page.goto("about:blank");
    await page.goto(`${BASE}/#${hash}`);
    await page.waitForSelector(".view");
    // Paramètres repliables (bêta) : toutes les sections ouvertes pour les étapes qui y travaillent
    if (hash.startsWith("/parametres")) {
      await page.$$eval(".fold-head[aria-expanded='false']", (buttons) => buttons.forEach((b) => b.click()));
    }
    // Comptabilité courte : tout ouvert pour les étapes qui y travaillent (voir (dc) pour la page telle quelle)
    if (SHORT_STATS && hash === "/compta") {
      await page.waitForSelector(".chart-card");
      await page.$$eval("#main .fold-head[aria-expanded='false']", (buttons) => buttons.forEach((b) => b.click()));
      await page.$$eval(".period .fold, .chart-filters, .explain", (all) => all.forEach((d) => { d.open = true; }));
    }
    // nouvelle bobine : « Plus de détails » ouvert pour les étapes qui y travaillent (voir (cx) pour la page telle quelle)
    if (hash.startsWith("/bobine/nouvelle")) await page.$$eval(".more-details", (all) => all.forEach((d) => { d.open = true; }));
    // formulaire et fiche allégés : parties repliées ouvertes pour les étapes qui y travaillent (voir (ea) et (ec) pour les pages telles quelles)
    if (QUALITY && /^\/(bobine|commande)\//.test(hash)) await page.$$eval(".more-details, .fix-remaining", (all) => all.forEach((d) => { d.open = true; }));
    // aucun « null » / « undefined » écrit dans la page (valeur absente ajoutée telle quelle)
    const stray = await page.evaluate(() => {
      const walker = document.createTreeWalker(document.querySelector("#main"), NodeFilter.SHOW_TEXT);
      const found = [];
      for (let n = walker.nextNode(); n; n = walker.nextNode()) {
        if (/^\s*(null|undefined)\s*$/.test(n.textContent)) found.push(n.textContent.trim());
      }
      return found;
    });
    assert.deepEqual(stray, [], `texte parasite sur #${hash}`);
  };
  // filtres de Bobines et de Filaments : petits boutons (bêta) ou menus déroulants
  const pill = (label) => page.locator(".pill", { has: page.locator(".pill-open > span:first-child", { hasText: new RegExp(`^${label}$`) }) });
  const chooseFilter = async (label, text) => {
    if (!QUALITY) return page.getByLabel(label, { exact: true }).selectOption({ label: text });
    if (["Toutes", "Tous", "Actives"].includes(text)) return pill(label).locator(".pill-drop").click();
    await pill(label).locator(".pill-open").click();
    await page.locator(".pill-panel").getByRole("button", { name: text, exact: true }).click();
  };
  const filterOptions = async (label) => {
    if (!QUALITY) return page.getByLabel(label, { exact: true }).locator("option").allInnerTexts();
    await pill(label).locator(".pill-open").click();
    const texts = await page.locator(".pill-panel button").allInnerTexts();
    await page.keyboard.press("Escape");
    return ["Toutes", ...texts];
  };
  const filterValue = async (label) => { // "" : aucun choix
    if (QUALITY) return (await pill(label).locator(".pill-value").textContent()).trim();
    const select = page.getByLabel(label, { exact: true });
    return (await select.inputValue()) && select.locator("option:checked").innerText();
  };
  // navigation interne (mémoire de session des vues conservée)
  const navigate = async (hash, selector) => {
    await page.evaluate((hsh) => { location.hash = hsh; }, hash);
    await page.waitForFunction((hsh) => location.hash === `#${hsh}`, hash);
    await page.waitForSelector(selector);
  };

  step("(a) palette : Rouge remplit le nom ; translucide affiché sur la fiche", async () => {
    await open("/reference/nouvelle");
    await page.getByLabel("Marque").selectOption({ label: "Bambu Lab" });
    await page.getByLabel("Modèle").fill("PLA Basic");
    await page.getByLabel("Matière").selectOption({ label: "PLA" });
    await page.getByRole("group", { name: "Palette" }).getByRole("button", { name: "Rouge", exact: true }).click();
    assert.equal(await page.getByLabel("Nom de la couleur").inputValue(), "Rouge");
    assert.equal((await page.getByLabel("Code couleur").inputValue()).toLowerCase(), "#d32f2f");
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "reference-formulaire-390.png"), fullPage: true });
    await page.getByLabel("Translucide", { exact: true }).check();
    if (SHOTS) await page.locator(".color-picker").screenshot({ path: join(SHOTS, "reference-pastilles-390.png") });
    await page.getByRole("button", { name: w("Créer la référence") }).click();
    await page.waitForSelector(".spool-head h1");
    assert.match(await page.locator(".spool-head h1").innerText(), /translucide$/);
    assert.equal(await page.locator('.spool-head [aria-label*="translucide"]').count(), 1);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "reference-fiche-390.png") });
  });

  step("(b) « Déjà utilisées » contient Rouge", async () => {
    await open("/reference/nouvelle");
    const used = page.getByRole("group", { name: "Déjà utilisées" });
    await used.getByRole("button", { name: /^Rouge/ }).first().waitFor();
    await used.getByRole("button", { name: "Rouge translucide", exact: true }).click();
    assert.equal(await page.getByLabel("Nom de la couleur").inputValue(), "Rouge");
    assert.equal(await page.getByLabel("Translucide", { exact: true }).isChecked(), true);
  });

  step("(c) dupliquer : même modèle, sans code-barres, mêmes réglages", async () => {
    await open(`/reference/${galaxy.id}`);
    await page.getByRole("link", { name: "Dupliquer" }).click();
    await page.waitForSelector("h1:has-text('copie de')");
    assert.equal(await page.getByLabel("Modèle").inputValue(), "PLA Galaxy");
    assert.equal(await page.getByLabel("Nom de la couleur").inputValue(), "");
    assert.equal(await page.locator(".codes .code").count(), 0);
    await page.getByLabel("Nom de la couleur").fill("Bleu");
    await page.getByRole("button", { name: w("Créer la référence") }).click();
    await page.waitForFunction((src) => /^#\/reference\/\d+$/.test(location.hash) && location.hash !== `#/reference/${src}`,
      galaxy.id);
    await page.waitForSelector(".spool-head h1");
    assert.match(await page.locator(".spool-head h1").innerText(), /PLA Galaxy (PLA )?Bleu/);
    const text = await page.locator(".view").innerText();
    assert.match(text, /Aucun code-barres/);
    assert.match(text, /227/);
    const id = Number(page.url().split("/").pop());
    const settings = await api("GET", `api/filaments/${id}/settings`);
    assert.equal(settings.length, 1);
    assert.equal(settings[0].nozzle_temp_c, 227);
    assert.equal(settings[0].bed_temp_c, 60);
    const f = await api("GET", `api/filaments/${id}`);
    assert.deepEqual(f.barcodes, []);
    assert.equal(f.nominal_net_g, 750);
    assert.equal(f.note, "note source");
  });

  step("(d) liste des bobines regroupée : marque avec nombre, dépliable, cumul de la référence", async () => {
    await open("/bobines");
    const brandGroup = page.locator("details.group-brand", { has: page.locator("summary", { hasText: "Bambu Lab" }) });
    await brandGroup.waitFor();
    assert.equal(await brandGroup.evaluate((d) => d.open), false);
    assert.match(await brandGroup.locator(":scope > summary").innerText(), /Bambu Lab\s*1/);
    await brandGroup.locator(":scope > summary").click();
    const ref = brandGroup.locator(".ref-head", { hasText: "PLA Galaxy" });
    await ref.waitFor();
    assert.match(await ref.innerText(), /1 neuve/);
    assert.match(await ref.innerText(), /750 g restants/);
    assert.equal(await brandGroup.locator(".spool-row").count(), 1);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "bobines-390.png"), fullPage: true });
    // état conservé pendant la session
    await navigate("/references", "h1:has-text('" + w("Références") + "')");
    await navigate("/bobines", "details.group-brand");
    assert.equal(await page.locator("details.group-brand").first().evaluate((d) => d.open), true);
    // recherche active : tout déplié
    await page.getByRole("searchbox", { name: "Rechercher" }).fill("Galaxy");
    await page.locator("details.group-color[open]").first().waitFor();
    // recherche effacée : les marques jamais ouvertes par l'utilisateur sont de nouveau repliées
    await page.getByRole("searchbox", { name: "Rechercher" }).fill("Poly");
    const polyGroup = page.locator("details.group-brand", { has: page.locator("summary", { hasText: "Polymaker" }) });
    await page.locator("details.group-brand[open]", { hasText: "Polymaker" }).waitFor();
    await page.waitForTimeout(100);
    await page.getByRole("searchbox", { name: "Rechercher" }).fill("");
    await page.locator("details.group-brand", { hasText: "Bambu Lab" }).waitFor();
    await page.waitForTimeout(300);
    assert.equal(await polyGroup.evaluate((d) => d.open), false);
  });

  step("(g) duplication : échec de copie des réglages → pas de seconde référence au nouvel essai", async () => {
    const tmpNozzle = await api("POST", "api/nozzles", { brand: "Temp", type_id: types[0].id, diameter_mm: 0.6 });
    await api("PUT", `api/filaments/${galaxy.id}/settings/${tmpNozzle.id}`, { nozzle_temp_c: 230 });
    const before = (await api("GET", "api/filaments")).length;
    await open(`/reference/nouvelle?from=${galaxy.id}`);
    await api("DELETE", `api/nozzles/${tmpNozzle.id}`); // la copie vers cette buse échouera (404)
    await page.getByLabel("Nom de la couleur").fill("Orange");
    await page.getByRole("button", { name: w("Créer la référence") }).click();
    await page.waitForFunction(() => /^#\/reference\/\d+$/.test(location.hash));
    assert.equal((await api("GET", "api/filaments")).length, before + 1);
  });

  step("(e) fiche référence : bloc Cumul", async () => {
    await open(`/reference/${galaxy.id}`);
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Mes bobines" }) });
    await card.waitFor();
    assert.match(await card.innerText(), /Neuves\s*1/);
    assert.match(await card.innerText(), /750 g/);
    assert.equal(await card.getByText("Jetées").count(), 0); // états absents : pas affichés
  });

  step("(f) PC : liste des bobines", async () => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await open("/bobines");
    await page.locator("details.group-brand").first().waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "bobines-1280.png"), fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
  });

  step("(j) conditionnement : champ « Conditionnement », « Recharge » dans la liste", async () => {
    await open(`/bobine/nouvelle?filament_id=${galaxy.id}`);
    await page.getByLabel("Type de bobine").selectOption({ label: "Recharge" });
    await page.getByRole("button", { name: /Créer|Enregistrer/ }).click();
    await page.waitForFunction(() => /^#\/bobine\/\d+$/.test(location.hash));
    await open("/bobines");
    await page.getByRole("searchbox", { name: "Rechercher" }).fill("Galaxy");
    await page.locator(".spool-row", { hasText: "Recharge" }).first().waitFor();
  });

  step("(h) commande : 3 bobines pour le lot", async () => {
    const order = await api("POST", "api/orders", { order_date: `${YEAR}-12-13` });
    await open(`/bobine/nouvelle?order_id=${order.id}`);
    await page.getByRole("combobox", { name: w("Référence"), exact: true }).selectOption({ label: galaxy.label });
    await page.getByLabel("Quantité").fill("3");
    await page.getByLabel("Prix d'achat (CHF)").fill("50");
    await page.getByLabel("pour le lot").check();
    await page.getByText("16.67 CHF (×2), 16.66 CHF").waitFor();
    // plusieurs bobines : seuls Stock et les emplacements de stock sont proposés
    const opts = await page.getByLabel("Emplacement").locator("option").allTextContents();
    assert.ok(opts.includes("Stock") && !opts.some((o) => o.startsWith("AMS")), opts.join(", "));
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "bobine-lot-390.png"), fullPage: true });
    await page.getByRole("button", { name: /Créer/ }).click();
    await page.waitForFunction((id) => location.hash === `#/commande/${id}`, order.id);
    await page.locator(".order-spools tbody tr").nth(2).waitFor();
    assert.equal(await page.locator(".order-spools tbody tr").count(), 3);
    assert.match(await page.locator(".view").innerText(), /Prix des bobines\s+50\.00 CHF/);
  });

  step("(i) quantité 1 : comportement inchangé", async () => {
    await open(`/bobine/nouvelle?filament_id=${galaxy.id}`);
    assert.equal(await page.getByLabel("Quantité").inputValue(), "1");
    await page.getByRole("button", { name: /Créer/ }).click();
    await page.waitForFunction(() => /^#\/bobine\/\d+$/.test(location.hash));
  });

  step("(k) lot après avoir choisi un emplacement AMS : enregistré en Stock", async () => {
    const before = (await api("GET", "api/spools?include_finished=1")).length;
    await open(`/bobine/nouvelle?filament_id=${galaxy.id}`);
    await page.getByLabel("Emplacement").selectOption("AMS1-1");
    await page.getByLabel("Quantité").fill("2");
    await page.getByRole("button", { name: /Créer/ }).click();
    await page.waitForFunction(() => location.hash === "#/bobines");
    const after = await api("GET", "api/spools?include_finished=1");
    assert.equal(after.length, before + 2);
    assert.ok(after.slice(-2).every((s) => s.location === "STOCK"));
  });

  step("(l) comptabilité : plus de mention « premier entré, premier sorti »", async () => {
    await open("/compta");
    await page.getByText("Coût de sortie").first().waitFor();
    const text = await page.locator(".view").innerText();
    assert.doesNotMatch(text, /premier entré/);
    assert.match(text, /coût réel de chaque bobine/);
  });

  step("(m) liste des bobines : coût réel par bobine et total par référence", async () => {
    await open("/bobines");
    await page.getByRole("searchbox", { name: "Rechercher" }).fill("Galaxy");
    await page.locator(".spool-row", { hasText: "16.67 CHF" }).first().waitFor();
    await page.locator(".spool-row", { hasText: "sans prix" }).first().waitFor();
    const head = await page.locator(".ref-head", { hasText: "PLA Galaxy" }).first().innerText();
    assert.match(head, /\d+ bobines · \d+\.\d{2} CHF, dont \d+ sans prix/);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "bobines-prix-390.png"), fullPage: true });
  });

  step("(n) Mon installation : emplacement « Cave », placement, badge et filtre", async () => {
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Mon installation" }) });
    await card.getByRole("button", { name: "Ajouter un emplacement" }).click();
    await page.getByRole("dialog").getByLabel("Nom").fill("Cave");
    await page.getByRole("dialog").getByRole("button", { name: "Enregistrer" }).click();
    await card.getByText("Cave", { exact: true }).waitFor();
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "installation-390.png") });
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-01-01` });
    await open(`/bobine/${s.id}`);
    await page.getByLabel("Emplacement").selectOption({ label: "Cave" });
    await page.getByText("Bobine placée : Cave").waitFor();
    await open("/bobines");
    await chooseFilter("Lieu", "Tout le stock");
    await page.locator(".loc-badge", { hasText: "Cave" }).first().waitFor();
  });

  step("(q) lot de 2 dans « Cave » depuis le formulaire", async () => {
    const before = (await api("GET", "api/spools?location=@stock")).length;
    await open(`/bobine/nouvelle?filament_id=${galaxy.id}`);
    await page.getByLabel("Quantité").fill("2");
    await page.getByLabel("Emplacement").selectOption({ label: "Cave" });
    await page.getByRole("button", { name: /Créer/ }).click();
    await page.waitForFunction(() => location.hash === "#/bobines");
    const cave = (await api("GET", "api/locations")).find((l) => l.label === "Cave").code;
    assert.equal((await api("GET", `api/spools?location=${cave}`)).length >= 3, true);
    assert.equal((await api("GET", "api/spools?location=@stock")).length, before + 2);
  });

  step("(p) supprimer « Cave » avec des bobines : refusé", async () => {
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Mon installation" }) });
    await card.locator("li", { hasText: "Cave" }).getByRole("button", { name: "Supprimer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Supprimer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, supprimer" }).click(); // double confirmation
    await page.getByText(/Impossible\s: \d+ bobine(\(s\)|s) dans Cave/).waitFor();
  });

  step("(r) bobine vendue : étiquette « Vendue » au lieu de « Stock »", async () => {
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-01-01` });
    await api("POST", `api/spools/${s.id}/exit`, { type: "vendue", sale_price_cents: 500 });
    await open("/bobines");
    await page.getByRole("searchbox", { name: "Rechercher" }).fill("Galaxy");
    await chooseFilter("État", "Vendue");
    const row = page.locator(".spool-row", { hasText: `n° ${s.id} ` });
    await row.locator(".loc-badge.out", { hasText: "Vendue" }).waitFor();
    if (SHOTS) await row.screenshot({ path: join(SHOTS, "bobine-vendue-390.png") });
    await open(`/bobine/${s.id}`);
    const head = await page.locator(".spool-head").innerText();
    assert.match(head, /Vendue/);
    assert.doesNotMatch(head, /Stock/);
  });

  step("(s) références : menus Marque / Matière / Couleur qui s'adaptent", async () => {
    await open("/references");
    assert.deepEqual(await filterOptions("Matière"), ["Toutes", "PETG", "PLA"]);
    await chooseFilter("Marque", "Polymaker");
    assert.deepEqual(await filterOptions("Matière"), ["Toutes", "PETG"]);
    assert.deepEqual(await filterOptions("Couleur"), ["Toutes", "Noir"]);
    await page.getByText(w("1 référence"), { exact: true }).waitFor();
    assert.equal(await page.locator(".list .row-title").count(), 1);
    assert.match(await page.locator(".list .row-title").innerText(), /Polymaker/);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "references-menus-390.png") });
    // la barre de recherche reste et se combine
    await page.getByRole("searchbox", { name: w("Rechercher une référence") }).fill("Galaxy");
    await page.getByText(w("Aucune référence ne correspond.")).waitFor();
    await chooseFilter("Marque", "Toutes");
    await page.getByRole("searchbox", { name: w("Rechercher une référence") }).fill("");
  });

  step("(t) bobines : Marque / Matière / Couleur visibles sans ouvrir « Filtres »", async () => {
    await open("/bobines");
    assert.ok(await (QUALITY ? pill("Marque") : page.getByLabel("Marque", { exact: true })).isVisible());
    await chooseFilter("Marque", "Polymaker");
    assert.deepEqual(await filterOptions("Matière"), ["Toutes", "PETG"]);
    await page.getByText("1 bobine", { exact: true }).waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "bobines-menus-390.png") });
    await chooseFilter("Marque", "Toutes");
  });

  step("(u) bobines : menus État et Lieu", async () => {
    await open("/bobines");
    assert.deepEqual(await filterOptions("État"), [...(QUALITY ? ["Toutes", "Toutes, même finies"] : ["Actives", "Toutes"]), "Commandée", "Neuve", "Entamée",
      "Terminée", OUT, "Vendue", "Donnée", "Jetée"]);
    assert.equal(await page.getByText("Afficher les bobines terminées et sorties du stock").count(), 0);
    const lieux = await filterOptions("Lieu");
    for (const l of ["Sur l'imprimante", "AMS 1", "Tout le stock", "Stock", "Commandé"]) assert.ok(lieux.includes(l), l);
    assert.ok(!lieux.some((l) => l.startsWith("AMS 1 ·")), "pas de place par place");
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-01-01`, location: "AMS1-3" });
    await chooseFilter("Lieu", "AMS 1");
    await page.locator(".spool-row", { hasText: `n° ${s.id} ` }).waitFor();
    assert.equal(await page.locator(".loc-badge").filter({ hasNotText: /^AMS 1 ·/ }).count(), 0);
    await chooseFilter("État", OUT);
    await page.getByText("Aucune bobine ne correspond.").waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "bobines-etat-lieu-390.png") });
    await chooseFilter("État", "Actives");
    await chooseFilter("Lieu", "Tous");
  });

  step("(v) ancien fichier en cache : message « Recharger » au lieu d'un chargement sans fin", async () => {
    // version d'avant « Lieu » : il manque un export, le module principal ne peut pas démarrer
    const stale = "export async function loadLocations() { return []; }\nexport function locationLabel(c) { return c; }\n";
    await page.route("**/static/js/locations.js", (r) => r.fulfill({ contentType: "text/javascript", body: stale }));
    const before = pageErrors.length;
    try {
      await page.goto("about:blank");
      await page.goto(`${BASE}/#/bobines`);
      await page.getByText("L'application n'a pas pu démarrer").waitFor();
      await page.getByRole("button", { name: "Recharger" }).waitFor();
    } finally {
      await page.unroute("**/static/js/locations.js");
      pageErrors.splice(before); // erreur provoquée exprès
    }
    await page.getByRole("button", { name: "Recharger" }).click();
    await page.waitForSelector(".view");
  });

  step("(w) comptabilité : détail des sorties replié, ouvert d'un clic", async () => {
    await open("/compta");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: /Sorties de stock|Ventes, dons et pertes/ }) });
    await card.getByText("Ventes", { exact: true }).waitFor(); // totaux toujours visibles
    const table = card.locator("table");
    assert.equal(await table.isVisible(), false);
    await card.getByText(/^Voir le détail \(\d+ bobines?\)$/).click();
    await table.waitFor();
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "compta-sorties-390.png") });
    await card.getByText(/^Voir le détail/).click();
    await table.waitFor({ state: "hidden" });
  });

  let extraOrders = [];
  step("(x) commandes : classées par année, fournisseur, mois ; consommées en gris ou masquées (Paramètres)", async () => {
    const sup = await api("POST", "api/suppliers", { name: "Filament Shop" });
    const done = await api("POST", "api/orders", { order_date: `${LAST}-03-04`, supplier_id: sup.id });
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${LAST}-03-04`, order_id: done.id });
    await api("POST", `api/spools/${s.id}/finish`, {});
    // dix commandes au plus : une simple liste, rien à déplier
    await open("/commandes");
    await page.locator(`a[href="#/commande/${done.id}"].consumed`).waitFor();
    assert.equal(await page.locator("details.group").count(), 0);
    assert.equal(await page.getByLabel("Tout déplier").count(), 0);
    extraOrders = await Promise.all(Array.from({ length: 11 }, (_, i) => api("POST", "api/orders",
      { order_date: `${LAST}-04-${String(i + 1).padStart(2, "0")}`, supplier_id: sup.id })));
    await open("/commandes");
    const lastYear = page.locator("details.group-year", { has: page.locator("summary", { hasText: String(LAST) }) });
    assert.equal(await lastYear.getAttribute("open"), null); // années passées repliées
    await lastYear.locator("summary").first().click();
    await lastYear.locator("summary", { hasText: "Filament Shop" }).click();
    await lastYear.locator("summary", { hasText: "Mars" }).click();
    const row = page.locator(`a[href="#/commande/${done.id}"]`);
    await row.waitFor();
    assert.match(await row.getAttribute("class"), /consumed/);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "commandes-390.png"), fullPage: true });
    // Paramètres : Année › Mois › Fournisseur, commandes consommées masquées
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Commandes" }) });
    await card.getByLabel("Classement").selectOption({ label: "Année › Mois › Fournisseur" });
    await card.getByLabel("Commandes consommées").selectOption({ label: "Masquées" });
    await card.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByText("Paramètres enregistrés").waitFor();
    await open("/commandes");
    assert.equal(await page.locator("details.group-year", { has: page.locator("summary", { hasText: String(LAST) }) }).locator(`a[href="#/commande/${done.id}"]`).count(), 0);
    const thisYear = page.locator("details.group-year").first();
    assert.equal(await thisYear.getAttribute("open"), ""); // année en cours ouverte
    await thisYear.locator(":scope > ul a.row").first().waitFor(); // peu de commandes cette année : pas de niveaux
    await api("PUT", "api/settings", { orders_grouping: "annee-fournisseur-mois", consumed_orders: "gris" });
  });

  step("(y) commandes : case « Tout déplier »", async () => {
    await open("/commandes");
    const closed = () => page.locator("details.group:not([open])").count();
    assert.ok(await closed() > 0);
    await page.getByLabel("Tout déplier").check();
    assert.equal(await closed(), 0);
    await page.getByLabel("Tout déplier").uncheck();
    assert.ok(await closed() > 0);
    assert.equal(await page.locator("details.group-year").first().getAttribute("open"), ""); // année en cours
    for (const o of extraOrders) await api("DELETE", `api/orders/${o.id}`);
  });

  step("(z) bobines : case « Tout déplier »", async () => {
    await open("/bobines");
    const closed = () => page.locator("details.group:not([open])").count();
    assert.ok(await closed() > 0); // marques repliées par défaut
    await page.getByLabel("Tout déplier").check();
    await page.waitForFunction(() => !document.querySelector("details.group:not([open])"));
    await page.getByLabel("Tout déplier").uncheck();
    await page.waitForFunction(() => document.querySelector("details.group:not([open])"));
  });

  step("(aa) alerte de stock par matière : Paramètres, phrase de contrôle, tableau de bord, lien filtré", async () => {
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Alertes de stock" }) });
    await card.getByText("Aucune alerte.").waitFor();
    await card.getByRole("button", { name: "Ajouter une alerte" }).click();
    const dlg = page.getByRole("dialog");
    await dlg.getByLabel("Une matière").check();
    await dlg.getByLabel("Matière", { exact: true }).selectOption({ label: "PLA" });
    await dlg.getByLabel("Unité").selectOption({ label: "bobines neuves" });
    await dlg.getByLabel("Prévenir quand il reste moins de").fill("99");
    await dlg.getByText(/Aujourd'hui\s: \d+ bobines? neuves?.*alerte déclenchée/).waitFor();
    assert.match(await dlg.locator(".alert-preview").innerText(),
      /Prévenu quand il restera moins de 99 bobines neuves de PLA \(toutes marques\)/);
    if (SHOTS) await dlg.screenshot({ path: join(SHOTS, "alerte-fenetre-390.png") });
    await dlg.getByRole("button", { name: "Enregistrer" }).click();
    await card.getByText("PLA (toutes marques)").waitFor();
    await card.getByText("moins de 99 bobines neuves").waitFor();
    await open("/");
    const restock = page.locator("section.card", { has: page.locator("h2", { hasText: "À racheter" }) });
    await restock.getByText("PLA (toutes marques)").waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "a-racheter-390.png") });
    await restock.getByRole("link", { name: /PLA \(toutes marques\)/ }).click();
    await page.waitForFunction(() => location.hash.startsWith("#/bobines?material_id="));
    await page.waitForSelector(".view");
    assert.equal(await filterValue("Matière"), "PLA");
    // doublon refusé avec un message clair
    await open("/parametres");
    await card.getByRole("button", { name: "Ajouter une alerte" }).click();
    await dlg.getByLabel("Une matière").check();
    await dlg.getByLabel("Matière", { exact: true }).selectOption({ label: "PLA" });
    await dlg.getByLabel("Prévenir quand il reste moins de").fill("2");
    await dlg.getByRole("button", { name: "Enregistrer" }).click();
    await dlg.getByText("Une alerte existe déjà pour PLA (toutes marques)").waitFor();
    await dlg.getByRole("button", { name: "Annuler" }).click();
  });

  step("(ab) alerte depuis une fiche référence : pré-remplie, puis « Modifier l'alerte », suppression", async () => {
    await open(`/reference/${galaxy.id}`);
    await page.getByRole("button", { name: "Créer une alerte" }).click();
    const dlg = page.getByRole("dialog");
    assert.equal(await dlg.getByLabel(w("Une référence")).isChecked(), true);
    assert.equal(await dlg.getByLabel(w("Référence"), { exact: true }).inputValue(), String(galaxy.id));
    await dlg.getByLabel("Unité").selectOption({ label: "grammes" });
    await dlg.getByLabel("Prévenir quand il reste moins de").fill("500");
    await dlg.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByRole("button", { name: "Modifier l'alerte" }).waitFor();
    await page.getByText("Alerte : moins de 500 g").waitFor();
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Alertes de stock" }) });
    for (const name of [galaxy.label, "PLA (toutes marques)"]) {
      await card.locator("li", { hasText: name }).getByRole("button", { name: "Supprimer" }).click();
      await page.getByRole("dialog").getByRole("button", { name: "Supprimer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, supprimer" }).click(); // double confirmation
      await card.locator("li", { hasText: name }).waitFor({ state: "detached" });
    }
    await card.getByText("Aucune alerte.").waitFor();
  });

  step("(ac) accueil : valeur neuves / entamées ; stock par matière cliquable, neuves et couleurs", async () => {
    await open("/");
    const value = page.locator("section.card", { has: page.locator("h2", { hasText: "Valeur du stock" }) });
    await value.getByText("Neuves", { exact: true }).waitFor();
    await value.getByText("Entamées", { exact: true }).waitFor();
    const mat = page.locator("section.card", { has: page.locator("h2", { hasText: "Stock par matière" }) });
    const pla = mat.getByRole("link", { name: /^PLA \d+ neuves?/ });
    await pla.waitFor();
    const plaRow = mat.locator("li.material-row").filter({ has: page.locator(".row-title", { hasText: /^PLA$/ }) });
    assert.ok(await plaRow.locator(".color-dots .swatch").count() >= 1);
    // beaucoup de couleurs : toutes affichées (pas de « +N »), sur plusieurs lignes
    const many = await page.evaluate(() => {
      const row = document.querySelector(".material-row .color-dots");
      for (let i = 0; i < 14; i++) row.append(row.firstElementChild.cloneNode(true));
      const tops = new Set([...row.children].map((c) => c.getBoundingClientRect().top));
      return { lines: tops.size, overflow: row.scrollWidth > row.clientWidth };
    });
    assert.ok(many.lines >= 2 && !many.overflow, JSON.stringify(many));
    assert.equal(await mat.getByText(/^\+\d+$/).count(), 0);
    if (SHOTS) await page.locator(".grid-2").last().screenshot({ path: join(SHOTS, "accueil-stock-390.png") });
    await pla.click();
    await page.waitForFunction(() => location.hash.startsWith("#/bobines?material_id="));
    await page.waitForSelector(".view");
    assert.equal(await filterValue("Matière"), "PLA");
  });

  step("(ad) accueil : clic sur une pastille → bobines de cette matière et de cette couleur seulement", async () => {
    await open("/");
    const mat = page.locator("section.card", { has: page.locator("h2", { hasText: "Stock par matière" }) });
    await mat.getByRole("link", { name: "PLA Vert" }).click();
    await page.waitForFunction(() => location.hash.startsWith("#/bobines?") && location.hash.includes("color="));
    await page.waitForSelector(".view");
    assert.equal(await filterValue("Matière"), "PLA");
    assert.equal(await filterValue("Couleur"), "Vert");
    const titles = await page.locator(".group-color > summary .group-title").allInnerTexts();
    assert.ok(titles.length > 0 && titles.every((t) => t.startsWith("Vert")), titles.join(", "));
  });

  step("(ae) valeur du stock : par marque > matière > couleur et par matière > couleur, neuves et entamées", async () => {
    await open("/");
    const value = page.locator("section.card", { has: page.locator("h2", { hasText: "Valeur du stock" }) });
    await value.getByText("Neuves", { exact: true }).first().waitFor(); // l'existant ne bouge pas
    const byBrand = value.locator("details.fold", { has: page.locator("summary", { hasText: "Par marque" }) });
    assert.equal(await byBrand.getAttribute("open"), null);
    await byBrand.locator("summary").first().click();
    const bambu = byBrand.locator("details.value-node", { has: page.locator("summary", { hasText: "Bambu Lab" }) }).first();
    assert.match(await bambu.locator("summary").first().innerText(), /Neuves \d+\.\d{2} CHF · Entamées \d+\.\d{2} CHF/);
    await bambu.locator("summary").first().click();
    const pla = bambu.locator("details.value-node", { has: page.locator("summary", { hasText: "PLA" }) }).first();
    assert.match(await pla.locator("summary").first().innerText(), /Neuves .* · Entamées /);
    await pla.locator("summary").first().click();
    const vert = pla.locator(".value-leaf", { hasText: "Vert" });
    await vert.waitFor();
    assert.match(await vert.innerText(), /Neuves .* · Entamées /);
    assert.match(await vert.locator(".value-count").innerText(), /\d+ (neuve|entamée)s? .*\d+\.\d{2} kg$/);
    assert.equal(await vert.locator(".swatch").count(), 1);
    // en petit sous les prix : total, neuves, entamées
    assert.equal(await value.locator(":scope > .value-count").count(), 1);
    assert.match(await value.locator(":scope > .value-count").innerText(), /^\d+ bobines? · \d+\.\d{2} kg$/);
    assert.equal(await value.locator(".value-split .value-count").count(), 2);
    assert.match(await bambu.locator("summary .value-count").first().innerText(), /kg$/);
    const byMat = value.locator("details.fold", { has: page.locator("summary", { hasText: "Par matière" }) });
    await byMat.locator("summary").first().click();
    const matPla = byMat.locator("details.value-node", { has: page.locator("summary", { hasText: "PLA" }) }).first();
    await matPla.locator("summary").first().click();
    await matPla.locator(".value-leaf", { hasText: "Vert" }).waitFor();
    if (SHOTS) await value.screenshot({ path: join(SHOTS, "valeur-par-marque-390.png") });
  });

  step("(af) alerte de matière avec couleur facultative : PLA Vert", async () => {
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Alertes de stock" }) });
    await card.getByRole("button", { name: "Ajouter une alerte" }).click();
    const dlg = page.getByRole("dialog");
    await dlg.getByLabel("Une matière").check();
    await dlg.getByLabel("Matière", { exact: true }).selectOption({ label: "PLA" });
    const couleur = dlg.getByLabel("Couleur (facultatif)");
    assert.equal(await couleur.locator("option:checked").innerText(), "Toutes les couleurs");
    assert.ok((await couleur.locator("option").allInnerTexts()).includes("Vert"));
    await couleur.selectOption({ label: "Vert" });
    await dlg.getByLabel("Unité").selectOption({ label: "bobines neuves" });
    await dlg.getByLabel("Prévenir quand il reste moins de").fill("99");
    await dlg.getByText(/de PLA Vert \(toutes marques\)/).waitFor();
    if (SHOTS) await dlg.screenshot({ path: join(SHOTS, "alerte-couleur-390.png") });
    await dlg.getByRole("button", { name: "Enregistrer" }).click();
    await card.getByText("PLA Vert (toutes marques)").waitFor();
    await open("/");
    const restock = page.locator("section.card", { has: page.locator("h2", { hasText: "À racheter" }) });
    await restock.getByRole("link", { name: /PLA Vert/ }).click();
    await page.waitForFunction(() => location.hash.includes("color=Vert"));
    await page.waitForSelector(".view");
    assert.equal(await filterValue("Couleur"), "Vert");
    await open("/parametres");
    await card.locator("li", { hasText: "PLA Vert" }).getByRole("button", { name: "Supprimer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Supprimer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, supprimer" }).click(); // double confirmation
    await card.getByText("Aucune alerte.").waitFor();
  });

  step("(ag) fiche commande : état et emplacement de chaque bobine, résumé en haut", async () => {
    const order = await api("POST", "api/orders", { order_date: `${YEAR}-12-05` });
    const mk = () => api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-05`, order_id: order.id });
    const neuve = await mk();
    const entamee = await mk();
    await api("POST", `api/spools/${entamee.id}/remaining`, { mode: "net", value: 300 });
    const vendue = await mk();
    await api("POST", `api/spools/${vendue.id}/exit`, { type: "vendue", sale_price_cents: 900 });
    await open(`/commande/${order.id}`);
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Bobines" }) });
    await card.getByText("1 neuve · 1 entamée · 1 vendue").waitFor();
    const row = (id) => card.locator("tbody tr", { has: page.locator(`a[href="#/bobine/${id}"]`) });
    await row(neuve.id).locator(".state-pill.neuve", { hasText: "Neuve" }).waitFor();
    await row(neuve.id).locator(".loc-badge", { hasText: "Stock" }).waitFor();
    await row(entamee.id).locator(".state-pill.entamee", { hasText: "Entamée · 40 %" }).waitFor();
    await row(vendue.id).locator(".state-pill.sortie", { hasText: "Vendue" }).waitFor();
    assert.equal(await row(vendue.id).locator(".loc-badge").count(), 0); // plus chez soi : pas d'emplacement
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "commande-etats-390.png") });
  });

  step("(ah) commande : bobines « Commandé » par défaut, encadré « En commande », « Commande reçue »", async () => {
    const sup = await api("POST", "api/suppliers", { name: "Fournisseur test" });
    const order = await api("POST", "api/orders", { order_date: `${YEAR}-12-20`, supplier_id: sup.id });
    await open(`/bobine/nouvelle?filament_id=${galaxy.id}&order_id=${order.id}`);
    assert.equal(await page.getByLabel("Emplacement", { exact: true }).inputValue(), "COMMANDE");
    for (let i = 0; i < 2; i++) {
      await api("POST", "api/spools", { filament_id: galaxy.id, order_id: order.id, location: "COMMANDE", price_cents: 2000 });
    }
    // page Commandes : la commande non livrée se voit tout de suite, en haut et dans la liste
    await open("/commandes");
    const due = page.locator("section.card.to-receive");
    await due.locator("h2", { hasText: "À recevoir" }).waitFor();
    await due.locator("a", { hasText: "Fournisseur test" }).locator(".receipt-pill.none", { hasText: "Pas livrée" }).waitFor();
    await page.locator(`.spool-groups a[href='#/commande/${order.id}'] .receipt-pill.none`).waitFor();
    await open("/");
    const card = page.locator("section.card.ordered");
    await card.getByText("Fournisseur test").waitFor();
    await card.locator(".ordered-lines", { hasText: "× 2" }).waitFor();
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "accueil-en-commande-390.png") });
    // réception partielle depuis l'accueil : 1 des 2 bobines est arrivée
    await card.locator(".ordered-order", { hasText: "Fournisseur test" }).getByRole("button", { name: /Réception/ }).click();
    const dlg = page.locator("dialog.modal");
    await dlg.getByLabel("Nombre reçu").fill("3");
    await dlg.getByRole("button", { name: "Reçues" }).click();
    await dlg.getByText("Nombre reçu : de 1 à 2").waitFor();
    if (SHOTS) await dlg.screenshot({ path: join(SHOTS, "reception-390.png") });
    await dlg.getByLabel("Nombre reçu").fill("1");
    await dlg.getByRole("button", { name: "Reçues" }).click();
    await page.getByText("1 bobine rangée").waitFor();
    await page.locator("section.card.ordered .ordered-order", { hasText: "Fournisseur test" })
      .locator(".ordered-lines", { hasText: "× 1" }).waitFor();
    await open("/commandes");
    await page.locator("section.card.to-receive a", { hasText: "Fournisseur test" })
      .locator(".receipt-pill.partial", { hasText: "Partielle 1/2" }).waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "commandes-a-recevoir-390.png") });
    await open(`/commande/${order.id}`);
    const spools = page.locator("section.card", { has: page.locator("h2", { hasText: "Bobines" }) });
    await spools.getByText("1 commandée · 1 neuve").waitFor();
    await spools.locator(".state-pill.commandee", { hasText: "Commandée" }).first().waitFor();
    if (SHOTS) await spools.screenshot({ path: join(SHOTS, "commande-a-recevoir-390.png") });
    if (await page.getByRole("button", { name: "Commande reçue" }).count()) {
      await page.getByRole("button", { name: "Commande reçue" }).click();
    } else {
      // bêta : « Tout recevoir » en deux étapes (où ranger, puis récapitulatif à confirmer)
      await page.getByRole("button", { name: /^Tout recevoir/ }).click();
      await page.getByRole("dialog", { name: "Tout recevoir" }).getByRole("button", { name: "Stock", exact: true }).click();
      const recap = page.getByRole("dialog", { name: "Vérifiez avant de ranger" });
      await recap.getByText("passe de « Commandé » à « Stock »").waitFor();
      await recap.getByRole("button", { name: /^Oui, ranger/ }).click();
    }
    await spools.getByText("2 neuves").waitFor();
    assert.equal(await page.getByRole("button", { name: /^(Commande reçue|Tout recevoir)/ }).count(), 0, "bouton encore là");
    await open("/commandes");
    await page.locator("h1", { hasText: "Commandes" }).waitFor();
    assert.equal(await page.locator("section.card.to-receive a", { hasText: "Fournisseur test" }).count(), 0);
    await open("/");
    // les bobines du lot de (h), ajoutées depuis une commande, sont encore « Commandé » : seule celle-ci a disparu
    await page.locator(".page-head").waitFor();
    assert.equal(await page.locator("section.card.ordered", { hasText: "Fournisseur test" }).count(), 0, "commande encore là");
  });

  step("(ai) sauvegarde automatique : sauvegarde du jour listée, choix de l'endroit enregistré", async () => {
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Sauvegarde automatique" }) });
    await card.getByText(`Dossier partagé : /share/${ADDON}`).waitFor();
    await card.getByText(/^Voir les sauvegardes \(1 · .* au total\)$/).click();
    await card.getByText(/Module · /).waitFor();
    await card.getByLabel("Où").selectOption("both");
    await card.getByLabel("Sauvegardes mensuelles gardées").selectOption("12");
    await card.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByText("Paramètres enregistrés").waitFor();
    const s = await api("GET", "api/settings");
    assert.deepEqual([s.auto_backup_target, s.auto_backup_monthly], ["both", "12"]);
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "sauvegarde-auto-390.png") });
  });

  step("(aj) seuil bas retiré : ni encadré sur l'accueil, ni carte « Règles » dans Paramètres", async () => {
    await open("/");
    await page.getByRole("heading", { name: "Accueil" }).waitFor();
    assert.equal(await page.getByText("Alertes de seuil bas").count(), 0);
    await open("/parametres");
    await page.getByRole("heading", { name: "Alertes de stock" }).waitFor();
    assert.equal(await page.getByRole("heading", { name: "Règles" }).count(), 0);
    assert.equal(await page.getByText("Seuil bas").count(), 0);
  });

  step("(ak) bobine terminée : plus d'emplacement ; retour à la liste à la même position ; photo réduite", async () => {
    const order = await api("POST", "api/orders", { order_date: `${YEAR}-12-10` });
    const sp = await api("POST", "api/spools", { filament_id: galaxy.id, order_id: order.id, location: "STOCK" });
    await api("POST", `api/spools/${sp.id}/finish`, {});
    await open(`/commande/${order.id}`);
    const row = page.locator("tbody tr", { has: page.locator(`a[href="#/bobine/${sp.id}"]`) });
    await row.locator(".state-pill.terminee").waitFor();
    assert.equal(await row.locator(".loc-badge").count(), 0, "pas d'emplacement pour une terminée");
    await open(`/bobine/${sp.id}`);
    await page.getByText("Bobine terminée : elle n'est plus rangée nulle part.").waitFor();
    // retour à la liste : même position
    await open("/bobines");
    await page.getByLabel("Tout déplier").check();
    await page.waitForFunction(() => !document.querySelector("details.group:not([open])"));
    await page.waitForTimeout(200); // rendu terminé
    const link = page.locator("a.spool-row").nth(5);
    await link.scrollIntoViewIfNeeded();
    const y = await page.evaluate(() => window.scrollY);
    assert.ok(y > 100, `liste assez longue pour défiler (${y})`);
    await link.click();
    await page.waitForFunction(() => location.hash.startsWith("#/bobine/"));
    await page.goBack();
    await page.locator("a.spool-row").first().waitFor();
    await page.waitForFunction((want) => Math.abs(window.scrollY - want) < 5, y, { timeout: 3000 })
      .catch(async () => assert.fail(`position ${await page.evaluate(() => window.scrollY)} au lieu de ${y}`));
    await page.getByLabel("Tout déplier").uncheck();
    // photo de 4000 × 3000 réduite à 1600 × 1200 avant l'envoi
    const size = await page.evaluate(async () => {
      const { shrinkPhoto } = await import("./static/js/image-resize.js");
      const c = document.createElement("canvas"); c.width = 4000; c.height = 3000;
      c.getContext("2d").fillRect(0, 0, 10, 10);
      const blob = await new Promise((r) => c.toBlob(r, "image/png"));
      const out = await shrinkPhoto(new File([blob], "x.png", { type: "image/png" }));
      const bmp = await createImageBitmap(out);
      return [out.type, bmp.width, bmp.height];
    });
    assert.deepEqual(size, ["image/jpeg", 1600, 1200]);
  });

  step("(al) double confirmation : Annuler à la seconde fenêtre ne supprime rien", async () => {
    const sp = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01` });
    await open(`/bobine/${sp.id}`);
    await page.getByRole("button", { name: "Supprimer", exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Supprimer" }).click();
    const last = page.getByRole("dialog");
    await last.getByText("Dernière vérification").waitFor();
    if (SHOTS) await last.screenshot({ path: join(SHOTS, "double-confirmation-390.png") });
    await last.getByRole("button", { name: "Annuler" }).click();
    assert.equal((await api("GET", `api/spools/${sp.id}`)).id, sp.id); // toujours là
    await page.getByRole("button", { name: "Supprimer", exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Supprimer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, supprimer" }).click();
    await page.getByText("Bobine supprimée").waitFor();
  });

  step("(am) comptabilité repensée : période unique, résumé, par mois, prix au kg, répartition, exports", async () => {
    await open("/compta");
    const card = (title) => page.locator("section.card", { has: page.locator("h2", { hasText: title }) });
    await card("Résumé").getByText("dépensés").first().waitFor();
    await page.getByRole("group", { name: "Période" }).getByRole("button", { name: "Cette année", pressed: true }).waitFor();
    assert.equal(await page.getByText("Dépenses par mois").count(), 0); // ancien tableau retiré
    // coût utilisé en avant : « X CHF utilisés (Y kg) », comme « dépensés »
    assert.match(await card("Résumé").locator(".summary-line", { hasText: "utilisés" }).locator("strong.big").innerText(), /CHF/);
    // graphique : séries à cocher (achats + consommation au départ), CHF ou kg, matière, détail, chiffres
    const chart = card("Graphique");
    await chart.locator("svg.chart").waitFor();
    assert.equal(await page.locator("h2", { hasText: /^Par mois$/ }).count(), 0);
    const series = chart.getByRole("group", { name: "Séries" });
    await series.getByRole("button", { name: "Achats", pressed: true }).waitFor();
    await series.getByRole("button", { name: "Ventes", pressed: false }).waitFor();
    await chart.locator("svg .bar.s1").first().waitFor();
    assert.equal(await chart.locator("svg .bar.s3").count(), 0);
    await series.getByRole("button", { name: "Ventes" }).click();
    await chart.locator("svg .bar.s3").first().waitFor();
    await chart.locator("svg .hit").last().click(); // décembre
    await chart.locator(".chart-detail").getByText(new RegExp(`Déc\\. ${YEAR}`)).waitFor();
    await chart.locator(".chart-detail").getByText(/Achats.*CHF/).waitFor();
    await chart.getByRole("group", { name: "Unité" }).getByRole("button", { name: "kg" }).click();
    await chart.locator(".chart-detail").getByText(/Achats.*kg/).waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "graphique-390.png"), fullPage: false,
      clip: await chart.boundingBox() });
    const chartReq = [];
    const onChartReq = (r) => { if (r.url().includes("/api/stats/")) chartReq.push(new URL(r.url()).pathname); };
    page.on("request", onChartReq);
    await chart.getByLabel("Matière").selectOption({ label: "PETG" });
    await card("Graphique").locator(".chart-filter-note").getByText("PETG").waitFor();
    page.off("request", onChartReq);
    assert.deepEqual(chartReq, ["/api/stats/periods"]); // seul le graphique est rechargé
    await card("Graphique").getByLabel("Matière").selectOption({ label: "Toutes" });
    await card("Graphique").locator(".chart-filter-note").waitFor({ state: "detached" });
    await card("Graphique").getByText("Voir les chiffres").click();
    assert.equal(await card("Graphique").locator("table tbody tr").count(), 12);
    await card("Graphique").getByRole("group", { name: "Unité" }).getByRole("button", { name: "CHF" }).click();
    await card("Prix moyen au kg").getByText(/CHF\/kg/).first().waitFor();
    // les plus consommées : fromage des références, légende à droite (couleur, nom, grammes, part)
    const top = card(/Les plus (consommées|utilisées|utilisés)/);
    await top.locator("svg.pie .slice").first().waitFor();
    const legend = top.locator(".pie-legend li");
    assert.equal(await legend.count(), await top.locator("svg.pie .slice").count());
    assert.match(await legend.first().innerText(), /Galaxy[\s\S]*\d g[\s\S]*%/);
    assert.match(await legend.first().locator("a").getAttribute("href"), /^#\/reference\/\d+$/);
    assert.equal(await top.getByRole("heading", { name: "Bobines" }).count(), 0); // classement des bobines retiré
    if (SHOTS) await top.screenshot({ path: join(SHOTS, "fromage-390.png") });
    const rep = card(/^(Répartition|Dépenses) par/);
    // un seul choix pour les deux cartes, montré dans chacune (elles s'ouvrent séparément)
    assert.equal(await page.getByRole("group", { name: "Regrouper par" }).count(), SHORT_STATS ? 2 : 1);
    const asked = [];
    const onReq = (r) => { if (r.url().includes("/api/stats/")) asked.push(new URL(r.url()).pathname); };
    page.on("request", onReq);
    await page.getByRole("group", { name: "Regrouper par" }).last().getByRole("button", { name: "Matière" }).click();
    await page.getByRole("group", { name: "Regrouper par" }).last().getByRole("button", { name: "Matière", pressed: true }).waitFor();
    await card(/^(Répartition|Dépenses) par/).getByText("PLA").first().waitFor();
    assert.match(await card(/^(Répartition|Dépenses) par/).locator(".row-sub").first().innerText(), /CHF utilisés · .* kg/);
    page.off("request", onReq);
    assert.deepEqual(asked, ["/api/stats/breakdown"]); // seule la répartition est rechargée
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "compta-390.png"), fullPage: true });
    await card(/^(Répartition|Dépenses) par/).locator(".bar-name a").first().click();
    await page.waitForFunction(() => location.hash.startsWith("#/bobines?material_id="));
    await page.locator("a.spool-row, .empty-list").first().waitFor();
    assert.notEqual(await filterValue("Matière"), "");
    await page.locator("nav a[href='#/bobines']").first().click(); // menu Bobines : la sélection du lien s'efface
    await page.waitForFunction(() => location.hash === "#/bobines");
    if (QUALITY) await page.locator(".pills .pill.on").first().waitFor({ state: "detached" });
    else await page.waitForFunction(() => document.querySelector("#" + [...document.querySelectorAll("label")]
      .find((l) => l.textContent === "Matière")?.htmlFor)?.value === "");
    assert.equal(await filterValue("État"), "");
    await open("/compta");
    await page.getByRole("button", { name: "Tout" }).click();
    await card("Résumé").getByText("Période précédente").waitFor({ state: "detached" });
    const href = await card(/^(Exports|Fichiers pour un tableur)$/).getByRole("link", { name: "Commandes" }).getAttribute("href");
    assert.equal((await fetch(`${BASE}/${href}`)).status, 200);
    await page.getByRole("button", { name: "Cette année" }).click();
  });

  step("(an) graphique : un filtre choisi pendant le rechargement de la période est bien appliqué", async () => {
    await open("/compta");
    const chart = page.locator("section.card", { has: page.locator("h2", { hasText: "Graphique" }) });
    await chart.locator("svg.chart").waitFor();
    // la période sans filtre répond lentement ; la matière est choisie pendant ce temps
    await page.route("**/api/stats/periods?*", async (route) => {
      if (!route.request().url().includes("material_id")) await new Promise((r) => setTimeout(r, 1200));
      await route.continue();
    });
    const filtered = page.waitForResponse((r) => r.url().includes("/api/stats/periods") && r.url().includes("material_id"));
    await page.getByRole("group", { name: "Période" }).getByRole("button", { name: "Tout" }).click();
    await chart.getByLabel("Matière").selectOption({ label: "PETG" });
    const data = await (await filtered).json();
    await page.waitForTimeout(1600); // la réponse lente est arrivée
    await page.unroute("**/api/stats/periods?*");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Graphique" }) });
    await card.locator(".chart-filter-note").getByText("PETG").waitFor();
    await card.getByText("Voir les chiffres").click();
    const total = await card.locator("tfoot th").nth(1).innerText();
    const last = await page.evaluate(async () => {
      const r = await fetch(`api/stats/periods?${new URLSearchParams({ material_id: document.querySelector(".chart-card select").value })}`);
      return (await r.json()).totals.total_cents;
    });
    assert.equal(total.replace(/[^0-9.]/g, ""), (last / 100).toFixed(2)); // chiffres filtrés, pas ceux sans filtre
    assert.ok(data.rows.length >= 1);
    await card.getByLabel("Matière").selectOption({ label: "Toutes" });
    await page.getByRole("group", { name: "Période" }).getByRole("button", { name: "Cette année" }).click();
  });

  step("(ao) réglages par gamme : fiche fabricant et buse saisies une fois, reprises par chaque couleur, modifiables", async () => {
    const white = await api("POST", "api/filaments", { brand_id: poly.id, model: "PolyLite", material_id: petg.material_id,
      color_name: "Blanc", color_hex: "#FFFFFF" });
    await open("/reglages");
    await page.locator("h1", { hasText: PLAIN ? "Réglages d'impression" : "Gammes" }).waitFor();
    await page.locator("a.line-row", { hasText: "PolyLite" }).click();
    await page.locator("h1", { hasText: "Polymaker PolyLite" }).waitFor();
    const spec = page.locator("section.card", { has: page.locator("h2", { hasText: "Fiche fabricant" }) });
    await spec.getByRole("button", { name: "Modifier" }).click();
    let dlg = page.locator("dialog.modal");
    await dlg.getByLabel("Buse min (°C)").fill("230");
    await dlg.getByLabel("Buse max (°C)").fill("220");
    await dlg.getByRole("button", { name: "Enregistrer" }).click();
    await dlg.getByText("Buse : le minimum dépasse le maximum").waitFor();
    await dlg.getByLabel("Buse max (°C)").fill("260");
    await dlg.getByLabel("Caisson max (°C)").fill("40");
    await dlg.getByLabel("Lien de la fiche technique").fill("https://exemple.ch/polylite.pdf");
    await dlg.getByRole("button", { name: "Enregistrer" }).click();
    await spec.locator(".spec-item", { hasText: "Buse" }).getByText("230–260 °C").waitFor();
    await spec.locator(".spec-item", { hasText: "Caisson" }).getByText("40 °C max").waitFor();
    const set = page.locator("section.card", { has: page.locator("h2", { hasText: "Réglages par buse" }) });
    await set.getByRole("button", { name: "Saisir" }).first().click();
    dlg = page.locator("dialog.modal");
    await dlg.getByLabel("Température buse (°C)").fill("245");
    await dlg.getByLabel("Facteur K").fill("0,021");
    await dlg.getByRole("button", { name: "Enregistrer" }).click();
    await set.getByText("Buse 245 °C").waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "gamme-390.png"), fullPage: true });
    // couleur Blanc : tout vient de la gamme ; la buse max est changée pour cette couleur seulement
    await open(`/reference/${white.id}`);
    const fspec = page.locator("section.card", { has: page.locator("h2", { hasText: "Fiche fabricant" }) });
    await fspec.locator(".spec-item", { hasText: "Buse" }).locator(".source.gamme").waitFor();
    await fspec.getByRole("button", { name: "Modifier pour cette couleur" }).click();
    dlg = page.locator("dialog.modal");
    assert.equal(await dlg.getByLabel("Buse max (°C)").getAttribute("placeholder"), "260");
    await dlg.getByLabel("Buse max (°C)").fill("250");
    await dlg.getByRole("button", { name: "Enregistrer" }).click();
    await fspec.locator(".spec-item", { hasText: "Buse" }).getByText("230–250 °C").waitFor();
    await fspec.locator(".spec-item", { hasText: "Buse" }).locator(".source.couleur").waitFor();
    const fset = page.locator("section.card", { has: page.locator("h2", { hasText: "Réglages d'impression" }) });
    await fset.locator(".setting-part", { hasText: "Buse 245 °C" }).locator(".source.gamme").waitFor();
    await fset.locator(".setting-part", { hasText: "K 0.021" }).waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "reference-gamme-390.png"), fullPage: true });
    // dupliquer la couleur : ses propres valeurs de fiche suivent
    await open(`/reference/nouvelle?from=${white.id}`);
    await page.getByLabel("Nom de la couleur").fill("Gris");
    await page.getByRole("button", { name: w("Créer la référence") }).click();
    await page.locator("h1", { hasText: "PolyLite PETG Gris" }).waitFor();
    await page.locator("section.card .spec-item", { hasText: "Buse" }).getByText("230–250 °C").waitFor();
    // la couleur Noir ne change pas
    await open(`/reference/${petg.id}`);
    await page.locator("section.card .spec-item", { hasText: "Buse" }).getByText("230–260 °C").waitFor();
    // retour : la gamme liste la couleur Blanc avec ses propres valeurs
    await page.locator(QUALITY ? "a[href^='#/gamme?']" : "a", { hasText: "Polymaker PolyLite" }).first().click();
    await page.locator(".line-color", { hasText: "Blanc" }).getByText(/propres valeurs/).waitFor();
    await page.locator(".line-color", { hasText: "Gris" }).getByText(/propres valeurs/).waitFor();
    // accueil : la bobine dans l'AMS montre buse / plateau / caisson (réglage ou fiche), K et sa réserve
    const free = (await api("GET", "api/dashboard")).groups.flatMap((g) => g.slots).find((x) => !x.spool && x.location.startsWith("AMS"));
    const inAms = await api("POST", "api/spools", { filament_id: white.id, purchase_date: `${YEAR}-12-01`, location: free.location });
    await api("POST", "api/spools", { filament_id: white.id, purchase_date: `${YEAR}-12-01`, location: "STOCK" });
    await open("/");
    const slot = page.locator(`a.slot[href='#/bobine/${inAms.id}']`);
    await slot.locator(".slot-temps").getByText("Buse 245 °C · Caisson 40 °C max").waitFor();
    await slot.locator(".slot-settings").getByText("K 0.021").waitFor();
    await slot.locator(".slot-reserve").getByText("Réserve : 1 neuve").waitFor();
    if (SHOTS) await slot.screenshot({ path: join(SHOTS, "ams-place-390.png") });
  });

  step("(aob) ⇄ d'une place : réglages d'impression et fiche fabricant, sans quitter l'accueil", async () => {
    const slots = async () => (await api("GET", "api/dashboard")).groups.flatMap((g) => g.slots);
    const used = (await slots()).find((x) => x.spool?.label.includes("PolyLite PETG Blanc"));
    await open("/");
    const quick = (slot) => page.getByRole("button", { name: `Changer ou retirer : ${slot.label}`, exact: true });
    await quick(used).click();
    const menu = page.getByRole("dialog", { name: used.label, exact: true });
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "place-menu-390.png") });
    await menu.getByRole("button", { name: "Réglages d'impression" }).click();
    const settings = page.getByRole("dialog", { name: "Réglages d'impression" });
    await settings.getByText(`Buse montée : ${nozzle.label}`).waitFor();
    await settings.locator(".spec-item", { hasText: "Température buse" }).getByText("245 °C").waitFor();
    await settings.locator(".spec-item", { hasText: "Facteur K" }).getByText("0.021").waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "place-reglages-390.png") });
    // « Fermer » revient à la fenêtre de la place
    await settings.getByRole("button", { name: "Fermer" }).click();
    await menu.getByRole("button", { name: "Fiche fabricant" }).click();
    const sheet = page.getByRole("dialog", { name: "Fiche fabricant" });
    await sheet.locator(".spec-item", { hasText: "Buse" }).getByText("230–250 °C").waitFor();
    assert.equal(await sheet.getByRole("link", { name: "Ouvrir la fiche technique" }).getAttribute("href"),
      "https://exemple.ch/polylite.pdf");
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "place-fiche-390.png") });
    // le lien vers la référence ferme les deux fenêtres
    await sheet.getByRole("link", { name: w("Voir la référence") }).click();
    await page.locator("h1", { hasText: "PolyLite PETG Blanc" }).waitFor();
    assert.equal(await page.locator("dialog").count(), 0);
    // rien de renseigné : les deux fenêtres le disent
    const bare = await api("POST", "api/filaments", { brand_id: poly.id, model: "Sans réglage", material_id: pla.id,
      color_name: "Bleu", color_hex: "#0000FF" });
    const free = (await slots()).find((x) => !x.spool);
    const sp = await api("POST", "api/spools", { filament_id: bare.id, purchase_date: `${YEAR}-12-01`, location: free.location });
    await open("/");
    await quick(free).click();
    await page.getByRole("button", { name: "Réglages d'impression" }).click();
    await settings.getByText("Aucun réglage pour cette buse.").waitFor();
    await settings.getByRole("button", { name: "Fermer" }).click();
    await page.getByRole("button", { name: "Fiche fabricant" }).click();
    await sheet.getByText("Rien de renseigné.").waitFor();
    await api("PUT", `api/spools/${sp.id}/location`, { location: "STOCK" }); // place rendue aux étapes suivantes
    await open("/reglages");
  });

  step("(aoc) ⇄ d'une place sans buse montée : la fenêtre des réglages mène à la page Buses", async () => {
    const label = (await api("GET", "api/dashboard")).groups.flatMap((g) => g.slots).find((x) => x.spool).label;
    // accueil sans buse montée : simulé, l'application n'a pas de bouton « Démonter »
    await page.route("**/api/dashboard", async (route) => {
      const r = await route.fetch();
      await route.fulfill({ response: r, json: { ...(await r.json()), mounted_nozzle: null } });
    });
    try {
      await open("/");
      await page.getByRole("button", { name: `Changer ou retirer : ${label}`, exact: true }).click();
      await page.getByRole("button", { name: "Réglages d'impression" }).click();
      await page.getByRole("dialog", { name: "Réglages d'impression" }).getByRole("link", { name: "Choisir la buse montée" }).click();
      await page.locator("h1", { hasText: "Buses" }).waitFor();
      assert.equal(await page.locator("dialog").count(), 0);
    } finally {
      await page.unroute("**/api/dashboard");
    }
  });

  step("(ap) accueil : place vide → mettre une bobine ; ⇄ → ranger", async () => {
    await open("/");
    const empty = page.locator("button.slot.empty").first();
    const sp = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01` });
    const slotName = (await empty.getAttribute("aria-label")).split(" : ")[0];
    await empty.click();
    const sheet = page.getByRole("dialog");
    const search = sheet.getByRole("searchbox", { name: "Rechercher une bobine" });
    if (await search.count()) await search.fill("Galaxy");
    await sheet.locator(".pick-row", { hasText: `n° ${sp.id}` }).click();
    await page.getByText(`: ${slotName}`).first().waitFor();
    const placed = (await api("GET", `api/spools/${sp.id}`)).location;
    assert.notEqual(placed, "STOCK");
    // ⇄ de cette place → Ranger → (si demandé) Stock
    await page.getByRole("button", { name: `Changer ou retirer : ${slotName}` }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Ranger" }).click();
    const ask = page.getByRole("dialog", { name: /Où ranger/ });
    if (await ask.count()) await ask.getByRole("button", { name: "Stock", exact: true }).click();
    await page.getByText(`${slotName} libéré`).waitFor();
    assert.equal((await api("GET", `api/spools/${sp.id}`)).location, "STOCK");
  });

  step("(aq) avis sur une référence : statut, note, commentaire ; visibles dans la liste", async () => {
    await open(`/reference/${galaxy.id}`);
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Mon avis" }) });
    await card.getByRole("radio", { name: "Pas compatible" }).click();
    await card.getByRole("radio", { name: "7 sur 10" }).click();
    await card.getByLabel("Commentaire ou recommandation").fill("Trop cassant pour l'AMS");
    await card.getByRole("button", { name: "Enregistrer l'avis" }).click();
    await page.getByText("Avis enregistré").waitFor();
    const f = await api("GET", `api/filaments/${galaxy.id}`);
    assert.deepEqual([f.rating, f.review, f.usage_status], [7, "Trop cassant pour l'AMS", "incompatible"]);
    await open("/references");
    const row = page.locator("a.row", { hasText: galaxy.label });
    await row.getByText("★ 7").waitFor();
    await row.getByText("Pas compatible").waitFor();
    // remise à zéro : « OK », note effacée (second toucher), commentaire vide
    await api("PUT", `api/filaments/${galaxy.id}/review`, { rating: null, review: "", usage_status: "ok" });
  });

  step("(ar) avertissements : créés dans Paramètres, cochés sur une référence, rappelés à la mise dans l'AMS", async () => {
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: /^Avertissements$/ }) });
    await card.getByRole("textbox").first().fill("Appliquer de la colle");
    await card.getByRole("button", { name: "Ajouter" }).click();
    await card.getByText("Appliquer de la colle", { exact: true }).waitFor();
    await open(`/reference/${galaxy.id}`);
    const box = page.locator("section.card", { has: page.locator("h2", { hasText: /^Avertissements$/ }) });
    await box.getByLabel("Appliquer de la colle").check();
    await box.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByText("Avertissements enregistrés").waitFor();
    const sp = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01` });
    await open("/");
    const empty = page.locator("button.slot.empty").first();
    if (!(await empty.count())) return;
    await empty.click();
    const search = page.getByRole("dialog").getByRole("searchbox", { name: "Rechercher une bobine" });
    if (await search.count()) await search.fill("Galaxy");
    await page.getByRole("dialog").locator(".pick-row", { hasText: `n° ${sp.id}` }).click();
    const reminder = page.getByRole("dialog", { name: /À savoir avant d'imprimer/ });
    await reminder.getByText("Appliquer de la colle").waitFor();
    await reminder.getByRole("button", { name: "Compris" }).click();
    // triangle ⚠ de la place : revoir les avertissements
    await page.locator(".slot-wrap", { has: page.locator(`a.slot[href='#/bobine/${sp.id}']`) })
      .getByRole("button", { name: /^Avertissements :/ }).click();
    await page.getByRole("dialog", { name: "⚠ Avertissements" }).getByText("Appliquer de la colle").waitFor();
    await page.getByRole("dialog").getByRole("button", { name: "Compris" }).click();
    // et dans Références
    await open("/references");
    await page.locator("li", { has: page.locator("a.row", { hasText: galaxy.label }) })
      .getByRole("button", { name: /^Avertissements :/ }).waitFor();
    await api("PUT", `api/spools/${sp.id}/location`, { location: "STOCK" });
    await api("PUT", `api/filaments/${galaxy.id}/warnings`, { ids: [] });
  });

  step("(as) interface en anglais : navigateur en anglais, puis choix dans Apparence", async () => {
    const en = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "en-US" });
    try {
      await en.goto(`${BASE}/#/`);
      await en.waitForSelector(".view");
      await en.getByRole("heading", { name: "Home" }).waitFor();
      await en.getByRole("link", { name: "Spools" }).first().waitFor();
      const placed = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01`, location: "COMMANDE" });
      await en.goto(`${BASE}/#/bobine/${placed.id}`);
      await en.locator(".spool-head", { hasText: "· Ordered" }).waitFor();
      await api("DELETE", `api/spools/${placed.id}`);
      await en.goto(`${BASE}/#/bobine/nouvelle`);
      await en.getByLabel("Purchase price (CHF)").waitFor();
      // choix explicite : Français, même avec un navigateur en anglais
      await en.goto(`${BASE}/#/parametres`);
      await en.getByRole("button", { name: "Appearance", exact: true }).first().click();
      await en.getByRole("radio", { name: "Français" }).click();
      await en.waitForLoadState("load");
      await en.getByRole("heading", { name: "Paramètres" }).waitFor();
    } finally {
      await en.close();
    }
  });

  step("(at) Paramètres repliables : sections fermées, sommaire qui ouvre, lien direct vers une section", async () => {
    await page.goto("about:blank");
    await page.evaluate(() => {}).catch(() => {});
    await page.goto(`${BASE}/#/parametres`);
    await page.waitForSelector(".view");
    const head = page.getByRole("button", { name: "Fournisseurs", exact: true }).last();
    await page.evaluate(() => sessionStorage.clear());
    await page.reload();
    await page.waitForSelector(".fold-head");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: /^Fournisseurs$/ }) });
    assert.equal(await card.getByText("Nouveau fournisseur").isVisible(), false);
    await head.click();
    await card.getByText("Nouveau fournisseur").waitFor();
    // les groupes, et leurs pastilles en haut
    const groups = ["Affichage", "Mes listes", ...(STORAGE ? ["Impressions"] : []), "Sauvegardes"];
    assert.deepEqual(await page.locator(".index-chip").allInnerTexts(), groups);
    assert.deepEqual(await page.locator(".settings-group").allInnerTexts(), groups);
    await page.locator(".index-chip", { hasText: "Sauvegardes" }).click();
    await page.waitForFunction(() => {
      const box = [...document.querySelectorAll(".settings-group")].at(-1).getBoundingClientRect();
      return box.top >= 0 && box.bottom <= window.innerHeight;
    });
    // lien direct depuis une autre page
    await page.evaluate(() => sessionStorage.clear());
    await page.goto(`${BASE}/#/parametres?ouvrir=marques`);
    await page.locator("section.card", { has: page.locator("h2", { hasText: /^Marques$/ }) }).getByText("Nouvelle marque").waitFor();
  });

  step("(au) commande : recevoir une seule bobine et choisir son emplacement", async () => {
    const order = await api("POST", "api/orders", { order_date: `${YEAR}-12-14` });
    const a = await api("POST", "api/spools", { filament_id: galaxy.id, order_id: order.id, purchase_date: `${YEAR}-12-14`, location: "COMMANDE" });
    const b = await api("POST", "api/spools", { filament_id: galaxy.id, order_id: order.id, purchase_date: `${YEAR}-12-14`, location: "COMMANDE" });
    await open(`/commande/${order.id}`);
    const one = page.getByRole("button", { name: `Bobine n° ${a.id} reçue : choisir où la ranger` });
    await one.click();
    await page.getByRole("dialog", { name: `Bobine n° ${a.id} reçue` }).getByRole("button", { name: "Stock", exact: true }).click();
    await page.getByText(`Bobine n° ${a.id} reçue, rangée : Stock`).waitFor();
    assert.equal((await api("GET", `api/spools/${a.id}`)).location, "STOCK");
    assert.equal((await api("GET", `api/spools/${b.id}`)).location, "COMMANDE"); // l'autre attend toujours
    await page.getByText("1 sur 2 reçue").waitFor();
    // « Tout recevoir » : rien ne bouge si on annule au récapitulatif
    await page.getByRole("button", { name: /^Tout recevoir/ }).click();
    await page.getByRole("dialog", { name: "Tout recevoir" }).getByRole("button", { name: "Stock", exact: true }).click();
    await page.getByRole("dialog", { name: "Vérifiez avant de ranger" }).getByRole("button", { name: "Annuler" }).click();
    assert.equal((await api("GET", `api/spools/${b.id}`)).location, "COMMANDE");
  });

  step("(av) vente avec client : recherche, nouveau client créé depuis la vente, page Clients", async () => {
    const sp = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01`, price_cents: 2000 });
    await open(`/bobine/${sp.id}`);
    await page.getByRole("button", { name: w("Sortir du stock") }).click();
    const dlg = page.getByRole("dialog", { name: w("Sortir du stock") });
    const search = dlg.getByRole("searchbox", { name: "Rechercher un client" });
    await search.fill("Léa Rossi");
    await dlg.getByRole("button", { name: /Ajouter « Léa Rossi »/ }).click();
    const nc = page.getByRole("dialog", { name: "Nouveau client" });
    assert.equal(await nc.getByLabel("Prénom").inputValue(), "Léa");
    assert.equal(await nc.getByLabel("Nom", { exact: true }).inputValue(), "Rossi");
    await nc.getByLabel("E-mail").fill("lea@exemple.ch");
    await nc.getByRole("button", { name: "Ajouter le client" }).click();
    await dlg.getByText("Léa Rossi").waitFor();
    await dlg.getByRole("button", { name: QUALITY ? "Enregistrer" : "Sortir du stock" }).click();
    await page.locator(".exit-card").getByRole("link", { name: "Léa Rossi" }).waitFor();
    await page.locator(".spool-head .sold-to").getByRole("link", { name: "Léa Rossi" }).waitFor();
    assert.equal((await api("GET", `api/spools?status=vendue`)).find((x) => x.id === sp.id).sale_customer_name, "Léa Rossi");
    // liste des bobines : « Vendue », la date dessous, puis le nom seul (0.5.7)
    await open("/bobines");
    await chooseFilter("État", "Vendue");
    const bubble = page.locator(".spool-row", { hasText: `n° ${sp.id} ` }).locator(".loc-badge.out");
    await bubble.locator(".buyer").waitFor();
    assert.match(await bubble.innerText(), /^Vendue\n\d\d\.\d\d\.\d{4}\nLéa Rossi$/);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "bulle-vendue-390.png") });
    // vente sans client : « inconnu »
    const sp2 = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01`, price_cents: 2000 });
    await api("POST", `api/spools/${sp2.id}/exit`, { type: "vendue", sale_price_cents: 1000 });
    // sa bulle dans la liste : « Vendue » et la date, sans ligne de client
    await open("/bobines");
    await chooseFilter("État", "Vendue");
    const bubble2 = page.locator(".spool-row", { hasText: `n° ${sp2.id} ` }).locator(".loc-badge.out");
    await bubble2.waitFor();
    assert.match(await bubble2.innerText(), /^Vendue\n\d\d\.\d\d\.\d{4}$/);
    await open(`/bobine/${sp2.id}`);
    await page.locator(".exit-card").getByText("Client : inconnu").waitFor();
    // page Clients : recherche puis fiche avec l'achat
    await open("/clients");
    await page.getByRole("searchbox", { name: "Rechercher un client" }).fill("rossi");
    await page.locator("a.row", { hasText: "Léa Rossi" }).click();
    await page.getByText(`n° ${sp.id}`).waitFor();
    // prix d'achat et bénéfice de chaque bobine vendue (0.5.8)
    const custId = Number(page.url().split("/").pop());
    if ("profit_cents" in (await api("GET", `api/customers/${custId}`)).sales[0]) {
      const sell = async (price, sale, remaining) => {
        const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01`, price_cents: price, initial_net_g: 1000 });
        if (remaining) await api("POST", `api/spools/${s.id}/remaining`, { mode: "net", value: remaining });
        await api("POST", `api/spools/${s.id}/exit`, { type: "vendue", sale_price_cents: sale, customer_id: custId });
        return s.id;
      };
      const [gain, loss, started, unpriced] = [await sell(2000, 2500), await sell(2000, 1500), await sell(2000, 1200, 500), await sell(null, 1000)];
      await page.reload();
      const sale = (id) => page.locator("a.row", { hasText: `n° ${id} ` });
      await sale(gain).getByText("Prix d'achat : 20.00 CHF").waitFor();
      await sale(gain).getByText("Bénéfice : 5.00 CHF").waitFor();
      await sale(loss).locator(".low-text", { hasText: "Bénéfice : -5.00 CHF" }).waitFor();
      await sale(started).getByText("Coût réel du restant : 10.00 CHF").waitFor();
      await sale(started).getByText("Bénéfice : 2.00 CHF").waitFor();
      await sale(unpriced).getByText("Prix d'achat : —").waitFor();
      await sale(unpriced).getByText("Bénéfice : —").waitFor();
      assert.equal(await sale(gain).getByText("Coût réel du restant").count(), 0);
      // bénéfice total : en haut de la fiche et dans la liste des clients (0.5.9)
      const detail = await api("GET", `api/customers/${custId}`);
      const total = `Bénéfice : ${(detail.profit_cents / 100).toFixed(2)} CHF`;
      await page.locator(".customer-head").getByText(total).waitFor();
      await page.locator(".customer-head").getByText("1 sans prix d'achat").waitFor();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "fiche client trop large");
      if (SHOTS) await page.waitForTimeout(600); // fin de l'animation d'ouverture
      if (SHOTS) await page.screenshot({ path: join(SHOTS, "client-benefice-390.png"), fullPage: true });
      await open("/clients");
      await page.locator("a.row", { hasText: "Léa Rossi" }).getByText(total).waitFor();
      if (SHOTS) await page.waitForTimeout(600);
      if (SHOTS) await page.screenshot({ path: join(SHOTS, "clients-benefice-390.png") });
    } else assert.fail("bénéfice par client absent");
  });

  step("(aw) recherche par mots, sans accents, dans Références et Bobines", async () => {
    const f = await api("POST", "api/filaments", { brand_id: poly.id, model: "PolyTerra", material_id: pla.id,
      color_name: "Vert forêt", color_hex: "#0B6623" });
    const s = await api("POST", "api/spools", { filament_id: f.id, purchase_date: `${YEAR}-12-01` });
    await open("/references");
    await page.getByRole("searchbox").fill("foret polymaker");
    await page.getByText(w("1 référence"), { exact: true }).waitFor();
    await open("/bobines");
    await page.getByRole("searchbox").fill(`n° ${s.id}`);
    await page.getByText("1 bobine", { exact: true }).waitFor();
    await open("/bobine/nouvelle");
    await page.getByRole("searchbox", { name: w("Rechercher une référence") }).fill("foret polymaker");
    await page.locator(".ref-result", { hasText: "Vert forêt" }).waitFor();
  });

  if (ONE_FORM) step("(da) bobine d'un nouveau filament : un seul formulaire, référence créée ou reprise", async () => {
    const count = async () => (await api("GET", "api/filaments")).length;
    const before = await count();
    const fill = async (color) => {
      await open("/bobine/nouvelle");
      await page.$$eval(".more-details", (all) => all.forEach((d) => { d.open = false; }));
      await page.getByRole("tab", { name: "Nouveau filament" }).click();
      assert.equal(await page.getByRole("combobox", { name: w("Référence"), exact: true }).count(), 0);
      await page.getByLabel("Marque", { exact: true }).selectOption({ label: "Polymaker" });
      await page.getByLabel("Matière", { exact: true }).selectOption({ label: "PETG" });
      await page.getByRole("group", { name: "Palette" }).getByRole("button", { name: "Violet", exact: true }).click();
      if (color) await page.getByLabel("Nom de la couleur").fill(color);
      await page.getByLabel("Prix d'achat (CHF)").fill("18");
    };
    const create = async () => {
      await page.getByRole("button", { name: "Créer la bobine" }).click();
      await page.waitForFunction(() => /^#\/bobine\/\d+$/.test(location.hash));
      return api("GET", `api/spools/${page.url().split("/").pop()}`);
    };
    await fill();
    assert.equal(await page.getByLabel("Commande", { exact: true }).isVisible(), false); // replié
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "nouvelle-bobine-390.png"), fullPage: true });
    const first = await create();
    assert.match(first.label, /Polymaker PETG Violet/);
    assert.equal(first.price_cents, 1800);
    assert.equal(await count(), before + 1);
    // la même, tapée autrement : référence reprise
    await fill("violet");
    await api("PUT", `api/filaments/${first.filament_id}`, { ...(await api("GET", `api/filaments/${first.filament_id}`)), nominal_net_g: 250 });
    const second = await create();
    await page.getByText("Bobine créée : vous aviez déjà ce filament").waitFor();
    assert.equal(second.filament_id, first.filament_id);
    assert.equal(second.initial_net_g, 1000); // le poids annoncé par le formulaire, pas celui de la référence reprise
    assert.equal(await count(), before + 1);
    // la bobine est refusée après la création de la référence : un nouvel essai n'en crée pas une seconde
    await fill("Prune");
    await page.route("**/api/spools", (r) => r.fulfill({ status: 500, json: { detail: "Essai raté" } }), { times: 1 });
    await page.getByRole("button", { name: "Créer la bobine" }).click();
    await page.getByText("Essai raté").waitFor();
    const third = await create();
    assert.equal(await count(), before + 2);
    // un champ replié est faux : il se montre
    await fill();
    await page.$$eval(".more-details", (all) => all.forEach((d) => { d.open = true; }));
    await page.getByLabel("Filament au départ (g)").fill("abc");
    await page.$$eval(".more-details", (all) => all.forEach((d) => { d.open = false; }));
    await page.getByRole("button", { name: "Créer la bobine" }).click();
    await page.getByText("Filament au départ : nombre invalide").waitFor();
    assert.equal(await page.getByLabel("Filament au départ (g)").isVisible(), true);
    // ce que le serveur refuserait est dit avant de créer la référence
    await page.getByLabel("Nom de la couleur").fill("Jamais créée");
    for (const [label, value, error] of [["Filament au départ (g)", "0", "Filament au départ : plus que 0 g attendu"], ["Prix d'achat (CHF)", "-5", "Prix d'achat : 0 ou plus attendu"],
      ["Poids de la bobine vide (g)", "-3", "Poids de la bobine vide : 0 g ou plus attendu"], ["Date d'achat", "", "Indiquez la date d'achat"]]) {
      await page.getByLabel(label).fill(value);
      await page.getByLabel(label).press("Enter"); // le message d'erreur précédent peut couvrir le bouton
      await page.getByText(error).waitFor();
      if (label !== "Date d'achat") await page.getByLabel(label).fill("");
    }
    assert.equal(await count(), before + 2);
    for (const s of [first, second, third]) await api("DELETE", `api/spools/${s.id}`);
    for (const id of [first.filament_id, third.filament_id]) await api("DELETE", `api/filaments/${id}`);
  });

  step("(ax) « −50 g » : un double toucher ne part qu'une fois", async () => {
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01`, initial_net_g: 1000 });
    await open(`/bobine/${s.id}`);
    let sent = 0;
    const saved = QUICK ? "**/api/prints" : `**/api/spools/${s.id}/remaining`;
    await page.route(saved, async (r) => {
      sent += 1;
      await new Promise((done) => setTimeout(done, 300));
      await r.continue();
    });
    await page.getByRole("button", { name: "Retirer 50 g" }).dblclick();
    await page.getByText("950 g / 1 000 g").waitFor();
    await page.unroute(saved);
    assert.equal(sent, 1);
  });

  if (QUICK) step("(ct) « −50 g » compté comme une impression : ratée ou annulée aussitôt, puis dans l'historique", async () => {
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01`, initial_net_g: 1000 });
    const mine = async () => (await api("GET", `api/prints/by-spool/${s.id}`)).prints;
    await open(`/bobine/${s.id}`);
    const box = page.locator(QUALITY ? ".quick-note" : ".quick-print");
    assert.equal(await box.count(), 0);
    await page.getByRole("button", { name: "Retirer 50 g" }).click();
    await box.getByText("50 g retirés, notés dans vos impressions").waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "moins-50-390.png") });
    await box.getByLabel("Résultat").selectOption("Test");
    await page.getByText("Résultat noté : Test").waitFor();
    assert.equal(await box.getByLabel("Résultat").inputValue(), "test");
    assert.deepEqual((await mine()).map((p) => [p.grams, p.result]), [[50, "test"]]);
    if (SHOTS) await box.screenshot({ path: join(SHOTS, "moins-50-resultat-390.png") });
    // annulée : les grammes reviennent, rien ne reste
    await box.getByRole("button", { name: "Annuler" }).click();
    await page.getByText("1 000 g / 1 000 g").waitFor();
    assert.equal(await box.count(), 0);
    assert.deepEqual(await mine(), []);
    // plus que le restant : seulement ce qui restait
    await api("POST", `api/spools/${s.id}/remaining`, { mode: "net", value: 30 });
    await open(`/bobine/${s.id}`);
    await page.getByRole("button", { name: "Retirer 100 g" }).click();
    await box.getByText("30 g retirés, notés dans vos impressions").waitFor();
    // restant corrigé : ce n'est pas une impression, et l'encadré n'a plus lieu d'être
    await page.getByRole("textbox", { name: "Nouveau restant" }).fill("50");
    await page.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByText("500 g / 1 000 g").waitFor();
    assert.equal(await box.count(), 0);
    assert.equal((await mine()).length, 1);
    // bobine finie juste après : plus rien à annuler
    await page.getByRole("button", { name: "Retirer 250 g" }).click();
    await box.waitFor();
    await page.getByRole("button", { name: QUALITY ? "Bobine finie" : "Terminer", exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: QUALITY ? "Oui, elle est finie" : "Terminer", exact: true }).click();
    await page.locator(".status-terminee").waitFor();
    assert.equal(await box.count(), 0);
    await open("/impressions");
    const row = page.locator(".print-history").first();
    assert.match(await row.innerText(), /Notée à la main.*250 g/s);
    await api("DELETE", `api/spools/${s.id}`);
  });

  step("(ay) lien de retour en haut des fiches ; bobine vendue : bénéfice sur sa fiche", async () => {
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01`, price_cents: 2000, initial_net_g: 1000 });
    await api("POST", `api/spools/${s.id}/exit`, { type: "vendue", sale_price_cents: 2500 });
    const order = await api("POST", "api/orders", { order_date: `${YEAR}-12-01` });
    for (const [hash, label] of [[`/bobine/${s.id}`, "Bobines"], [`/reference/${galaxy.id}`, w("Références")], [`/commande/${order.id}`, "Commandes"]]) {
      await open(hash);
      await page.locator(".back-link", { hasText: label }).click();
      await page.getByRole("heading", { level: 1, name: label, exact: true }).waitFor();
    }
    await api("DELETE", `api/orders/${order.id}`);
    // recherche dans « Actives » : la bobine vendue est signalée, un toucher l'affiche
    await open("/bobines");
    await page.getByRole("searchbox").fill(`#${s.id}`);
    await page.getByRole("button", { name: "Afficher 1 bobine terminée ou sortie du stock" }).click();
    await page.locator(".spool-row", { hasText: `n° ${s.id} ` }).click();
    await page.locator(".exit-card").getByText("Bénéfice : 5.00 CHF").waitFor();
    // retour à la liste telle qu'on l'a quittée, même ouverte depuis un lien de l'accueil
    await open(`/bobines?material_id=${pla.id}`);
    await page.locator(".group-brand > summary").first().click();
    await navigate(`/bobine/${s.id}`, ".back-link");
    await page.locator(".back-link").click();
    await page.waitForFunction((h) => location.hash === h, `#/bobines?material_id=${pla.id}`);
    const unpriced = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01` });
    await open(`/bobine/${unpriced.id}`);
    await page.getByRole("button", { name: w("Sortir du stock") }).click();
    await page.getByRole("dialog").getByText("Bénéfice inconnu : cette bobine n'a pas de prix d'achat.").waitFor();
  });

  step("(az) marque, matière et fournisseur créés sans quitter le formulaire", async () => {
    const add = async (button, name) => {
      await page.getByRole("button", { name: button, exact: true }).click();
      const dlg = page.getByRole("dialog");
      await dlg.getByLabel("Nom").fill(name);
      await dlg.getByRole("button", { name: "Ajouter", exact: true }).click();
      await dlg.waitFor({ state: "detached" });
    };
    await open("/reference/nouvelle");
    await page.getByLabel("Modèle").fill("Brouillon gardé");
    await add("Nouvelle marque", "Prusament");
    assert.equal(await page.getByLabel("Marque", { exact: true }).locator("option:checked").innerText(), "Prusament");
    await add("Nouvelle matière", "PCTG");
    assert.equal(await page.getByLabel("Matière", { exact: true }).locator("option:checked").innerText(), "PCTG");
    assert.equal(await page.getByLabel("Modèle").inputValue(), "Brouillon gardé");
    await open("/commande/nouvelle");
    await add("Nouveau fournisseur", "Boutique test");
    assert.equal(await page.getByLabel("Fournisseur", { exact: true }).locator("option:checked").innerText(), "Boutique test");
  });

  step("(ba) application vide : les premiers pas sur l'accueil", async () => {
    const dash = await api("GET", "api/dashboard");
    await page.route("**/api/dashboard", (r) => r.fulfill({ json: { ...dash, has_spools: false } }));
    try {
      await open("/");
      const card = page.locator("section.card", { has: page.getByRole("heading", { name: "Pour commencer" }) });
      assert.equal(await card.getByRole("link").count(), ONE_FORM ? 2 : 3);
    } finally {
      await page.unroute("**/api/dashboard");
    }
    await open("/");
    assert.equal(await page.getByRole("heading", { name: "Pour commencer" }).count(), 0);
  });

  step("(bb) devise : celle de la sauvegarde restaurée s'affiche aussitôt", async () => {
    const { currency } = await api("GET", "api/settings");
    await api("PUT", "api/settings", { currency: "EUR" });
    const zip = Buffer.from(await (await fetch(`${BASE}/api/backup`)).arrayBuffer());
    await api("PUT", "api/settings", { currency });
    await open("/parametres");
    await page.locator('input[type="file"][accept*="zip"]').setInputFiles({ name: "s.zip", mimeType: "application/zip", buffer: zip });
    await page.getByRole("dialog").getByRole("button", { name: "Restaurer", exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, restaurer" }).click();
    await page.getByText("Sauvegarde restaurée").waitFor();
    await navigate("/", ".hero");
    assert.match(await page.locator(".hero .big").innerText(), /€$/);
    await api("PUT", "api/settings", { currency });
  });

  step("(bc) étiquette : image lue par le lecteur de l'application, planche PDF, fiche ouverte", async () => {
    const s = (await api("GET", "api/spools"))[0];
    await open(`/bobine/${s.id}`);
    await page.getByRole("button", { name: "Étiquette", exact: true }).click();
    const dlg = page.getByRole("dialog", { name: `Étiquette de la bobine n° ${s.id}` });
    await page.waitForFunction(() => document.querySelector(".label-preview")?.naturalWidth > 0);
    // le vrai fichier, passé au vrai lecteur, puis la vraie suite donnée au code
    const code = await page.evaluate(async (id) => {
      const { scanImage } = await import("/static/js/barcode.js");
      return scanImage(await (await fetch(`api/spools/${id}/label.png`)).blob());
    }, s.id);
    assert.equal(code, `filotheque:bobine:${s.id}`);
    await dlg.getByRole("link", { name: "Planche de plusieurs" }).click();
    await page.getByText("1 étiquette · 1 page A4").waitFor();
    await page.getByRole("button", { name: "Tout décocher" }).click();
    await page.getByText("Cochez les bobines à étiqueter.").waitFor();
    await page.getByRole("button", { name: "Tout cocher" }).click();
    const pdf = await page.getByRole("link", { name: "Enregistrer la planche (PDF)" }).getAttribute("href");
    assert.equal((await fetch(`${BASE}/${pdf}`)).status, 200);
    await page.evaluate(async (c) => (await import("/static/js/barcode.js")).openCode(c), code);
    await page.waitForFunction((id) => location.hash === `#/bobine/${id}`, s.id);
    await page.evaluate(async () => (await import("/static/js/barcode.js")).openCode("filotheque:bobine:99999"));
    await page.getByText("Bobine n° 99999 introuvable").waitFor();
  });

  step("(bd) comptabilité : ventes par mois, une seule fois les ventes à l'écran", async () => {
    await open("/compta");
    await page.getByRole("group", { name: "Période" }).getByRole("button", { name: "Tout", exact: true }).click();
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Ventes par mois" }) });
    await card.locator("tbody tr").first().waitFor();
    const sold = (await api("GET", "api/stats/exits")).filter((x) => x.type === "vendue");
    const counts = await card.locator("tbody tr:not(.total) td:nth-child(2)").allInnerTexts();
    assert.equal(counts.reduce((t, n) => t + Number(n), 0), sold.length);
    const summary = page.locator("section.card", { has: page.locator("h2", { hasText: "Résumé" }) });
    assert.equal(await summary.locator("dt", { hasText: "Ventes" }).count(), 0);
  });

  step("(be) sauvegarde automatique restaurée en un bouton ; données du module normal copiées (bêta)", async () => {
    const kept = await api("GET", "api/backup/auto");
    assert.ok(kept.backups.length);
    // un « module normal » arrêté, dont la sauvegarde est dans le dossier partagé
    await api("POST", "api/brands", { name: "Marque du normal" });
    mkdirSync(join(shareDir, "filament_manager"), { recursive: true });
    if (BETA) writeFileSync(join(shareDir, "filament_manager", `auto-${YEAR}-12-20.zip`),
      Buffer.from(await (await fetch(`${BASE}/api/backup`)).arrayBuffer()));
    const names = async () => (await api("GET", "api/brands")).map((b) => b.name);
    await open("/parametres?ouvrir=sauvegarde-automatique");
    const auto = page.locator("section.card", { has: page.locator("h2", { hasText: "Sauvegarde automatique" }) });
    await auto.getByText(/Voir les sauvegardes/).click();
    await auto.getByRole("button", { name: /^Restaurer la sauvegarde/ }).first().click();
    await page.getByRole("dialog").getByRole("button", { name: "Restaurer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, restaurer" }).click();
    await page.getByText("Sauvegarde restaurée").waitFor();
    assert.ok(!(await names()).includes("Marque du normal"));
    if (!BETA) { // le module normal ne se copie pas lui-même : pas de carte
      await open("/parametres");
      await page.getByRole("heading", { name: "Sauvegarde automatique" }).waitFor();
      assert.equal(await page.getByRole("heading", { name: "Données du module normal" }).count(), 0);
      // la copie de sécurité remet les données d'avant la restauration
      const [copy] = await api("GET", "api/backup/safety-copies");
      await api("POST", `api/backup/safety-copies/${copy.name}/restore`);
      assert.ok((await names()).includes("Marque du normal"));
      return;
    }
    await open("/parametres?ouvrir=donnees-du-module-normal");
    await page.getByText(`Le module normal est arrêté : sa sauvegarde du 20.12.${YEAR} sera copiée.`).waitFor();
    await page.getByRole("button", { name: "Copier les données dans la bêta" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Copier" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, copier" }).click();
    await page.getByText("Données copiées").waitFor();
    assert.ok((await names()).includes("Marque du normal"));
  });

  step("(bf) alertes : sans Home Assistant, le choix reste possible et la page le dit", async () => {
    await open("/parametres?ouvrir=alertes-de-stock");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Alertes de stock" }) });
    await card.getByText(/Home Assistant ne répond pas/).waitFor();
    assert.equal(await card.getByRole("button", { name: "Envoyer un essai" }).isVisible(), false);
    await card.getByLabel("Me prévenir par un message").selectOption("persistent");
    await page.getByText("Paramètres enregistrés").waitFor();
    assert.equal((await api("GET", "api/settings")).notify_target, "persistent");
    await card.getByRole("button", { name: "Envoyer un essai" }).click();
    await page.getByText("Home Assistant n'est pas joignable depuis ce module").waitFor();
    await api("PUT", "api/settings", { notify_target: "off" });
  });

  step("(bg) référence sans modèle : la matière en tient lieu dans la fiche, la gamme et la liste", async () => {
    await open("/reference/nouvelle");
    await page.getByLabel("Marque").selectOption({ label: "Bambu Lab" });
    await page.getByLabel("Matière").selectOption({ label: "ASA" });
    await page.getByRole("group", { name: "Palette" }).getByRole("button", { name: "Noir", exact: true }).click();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "reference-sans-modele-390.png") });
    await page.getByRole("button", { name: w("Créer la référence") }).click();
    await page.locator(".spool-head h1", { hasText: "Bambu Lab ASA Noir" }).waitFor();
    const id = Number(page.url().split("/").pop());
    await page.getByRole("link", { name: QUALITY ? "Bambu Lab ASA" : "Gamme Bambu Lab ASA", exact: true }).first().click();
    await page.getByRole("heading", { name: "Bambu Lab ASA", exact: true }).waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "gamme-sans-modele-390.png") });
    await open("/reglages");
    assert.equal((await page.locator(`a.line-row[href*="model=&"] .row-title, a.line-row[href$="model="] .row-title`)
      .innerText()).trim(), "ASA");
    await api("POST", "api/spools", { filament_id: id, purchase_date: `${YEAR}-01-01` });
    await open("/bobines");
    assert.equal(await page.locator(`a.ref-title[href="#/reference/${id}"]`).textContent(), "ASA");
  });

  step("(bh) référence modifiée : retour en haut de la fiche, nouveau nom visible, « translucide » écrit une fois", async () => {
    const pc = (await api("GET", "api/materials")).find((m) => m.name === "PC");
    const f = await api("POST", "api/filaments", { brand_id: poly.id, model: "PolyLite PC", material_id: pc.id,
      color_name: "Translucide", color_hex: "#E8DFC8", translucent: true });
    await api("POST", "api/spools", { filament_id: f.id, purchase_date: `${YEAR}-01-01` });
    await open(`/reference/${f.id}`);
    await page.getByRole("heading", { name: w("Modifier la référence") }).click();
    await page.getByLabel("Modèle").fill("");
    await page.locator(".edit-card").getByRole("button", { name: "Enregistrer", exact: true }).click();
    const title = page.getByRole("heading", { name: "Polymaker PC Translucide", exact: true });
    await title.waitFor();
    await page.waitForFunction(() => window.scrollY === 0);
    await open("/bobines");
    assert.equal(await page.getByText(/translucide translucide/i).count(), 0);
  });

  step("(bi) références en cascade : au choix, ouvertes de base, repliables, choix gardé", async () => {
    await open("/references");
    const box = page.getByLabel("Regrouper par marque");
    assert.equal(await box.isChecked(), false);
    assert.equal(await page.locator(".ref-groups details").count(), 0); // liste actuelle inchangée
    const total = await page.locator("#main a.row[href^='#/reference/']").count();
    await box.check();
    const groups = page.locator(".ref-groups");
    const bambu = groups.locator("details.group-brand", { has: page.locator("summary", { hasText: "Bambu Lab" }) });
    const vert = bambu.locator(`a.row[href="#/reference/${galaxy.id}"]`);
    await vert.waitFor();
    assert.equal(await groups.locator("a.row").count(), total); // aucune référence perdue
    assert.equal(await groups.locator("details:not([open])").count(), 0);
    assert.equal((await vert.locator(".row-title").innerText()).trim(), "Vert"); // la couleur seule
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "references-cascade-390.png") });
    // modèle, puis marque repliés
    await bambu.locator("details.group-model > summary", { hasText: "PLA Galaxy" }).click();
    await vert.waitFor({ state: "hidden" });
    // la page Références porte aussi .spool-groups : attendre vraiment la page Bobines
    await navigate("/bobines", ".spool-groups:not(.ref-groups)");
    await navigate("/references", ".ref-groups"); // choix et groupe replié gardés
    await bambu.waitFor();
    assert.equal(await vert.isVisible(), false);
    await page.getByLabel(w("Rechercher une référence")).fill("galaxy"); // la recherche ouvre tout
    await vert.waitFor();
    await page.getByLabel(w("Rechercher une référence")).fill("");
    await bambu.locator(":scope > summary").click();
    assert.equal(await bambu.locator("details.group-material").first().isVisible(), false);
    await page.getByLabel("Regrouper par marque").uncheck();
    await page.locator("#main a.row", { hasText: "Bambu Lab PLA Galaxy Vert" }).waitFor();
    await page.waitForLoadState("networkidle");
    assert.equal((await api("GET", "api/settings")).references_view, "liste");
  });

  step("(bj) références : « 2 en commande » sous le stock, dans la liste et en cascade", async () => {
    const asa = (await api("GET", "api/materials")).find((m) => m.name === "ASA");
    const add = (color_name) => api("POST", "api/filaments", { brand_id: poly.id, model: "", material_id: asa.id, color_name });
    const [none, waiting, both] = [await add("Gris"), await add("Bleu"), await add("Vert")];
    const spool = (f, location) => api("POST", "api/spools",
      { filament_id: f.id, purchase_date: `${YEAR}-12-01`, ...(location && { location }) });
    for (const args of [[waiting, "COMMANDE"], [waiting, "COMMANDE"], [both], [both, "COMMANDE"]]) await spool(...args);
    const pills = (f) => page.locator(`a.row[href="#/reference/${f.id}"] .stock-pill`).allInnerTexts();
    await open("/references");
    for (const grouped of [false, true]) {
      await page.getByLabel("Regrouper par marque").setChecked(grouped);
      await page.locator(grouped ? ".ref-groups" : "#main .list").first().waitFor();
      assert.deepEqual(await pills(none), ["aucune"]);
      assert.deepEqual(await pills(waiting), ["aucune", "2 en commande"]);
      assert.deepEqual(await pills(both), ["1 en stock", "1 en commande"]);
    }
    await page.getByLabel("Regrouper par marque").uncheck();
    await page.waitForLoadState("networkidle");
  });

  step("(bk) Paramètres : chaque onglet replié dit à quoi il sert, en français et en anglais", async () => {
    await open("/");
    await page.evaluate(() => sessionStorage.clear());
    await page.goto("about:blank");
    await page.goto(`${BASE}/#/parametres`);
    const cards = page.locator(".fold-card");
    await cards.first().waitFor();
    const count = await cards.count();
    const french = await page.locator(".fold-card:not(.open) > .fold-about").allInnerTexts();
    assert.equal(french.length, count);
    for (let i = 0; i < count; i++) assert.ok(await cards.nth(i).locator(".fold-about").isVisible());
    assert.ok(french.every((t) => t.length > 20) && new Set(french).size === count);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "parametres-390.png"), fullPage: true });
    // toucher la phrase ouvre aussi l'onglet
    await page.locator("#section-types-de-buse > .fold-about").click();
    await page.getByLabel("Nouveau type de buse").waitFor();
    const en = await browser.newPage({ locale: "en-GB" });
    try {
      await en.goto(`${BASE}/#/parametres`);
      await en.locator(".fold-card").first().waitFor();
      await en.waitForFunction(() => document.documentElement.lang === "en");
      const english = (await en.locator(".fold-about").allInnerTexts());
      assert.deepEqual(english.filter((t) => french.includes(t)), []); // tout est traduit
    } finally { await en.close(); }
  });

  step("(bl) accueil : raccourcis sans « Nouvelle bobine », toujours sur la page Bobines", async () => {
    await open("/");
    const quick = page.getByRole("navigation", { name: "Raccourcis" });
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "raccourcis-390.png") });
    assert.deepEqual((await quick.locator(".quick").allInnerTexts()).map((t) => t.trim()), ["Scanner", "Impression", "Commande", "Compta"]);
    // le dernier bouton touche le bord droit : pas de colonne vide à la place du bouton retiré
    const bar = await quick.boundingBox();
    const last = await quick.locator(".quick").last().boundingBox();
    assert.ok(Math.abs(bar.x + bar.width - last.x - last.width) < 1);
    await open("/bobines");
    await page.locator(".page-head").getByRole("link", { name: "Nouvelle bobine" }).click();
    await page.locator("h1", { hasText: "Nouvelle bobine" }).waitFor();
  });

  step("(bm) code-barres associé à une référence translucide : elle le reste, le reste non plus ne change pas", async () => {
    const f = await api("POST", "api/filaments", { brand_id: poly.id, model: "PolyLite PC", material_id: pla.id,
      color_name: "Ambre", color_hex: "#FFB300", translucent: true, note: "gardée", barcodes: ["4006381333931"] });
    await open("/references");
    const linked = page.evaluate(async () => (await import("/static/js/barcode.js")).openCode("4006381333948"));
    await page.getByRole("button", { name: w("Associer à une référence existante") }).click();
    await page.locator("dialog").getByLabel(w("Rechercher une référence")).fill("ambre");
    await page.locator("dialog .picker-row").click();
    await linked;
    await page.getByRole("heading", { name: "Polymaker PolyLite PC PLA Ambre translucide", exact: true }).waitFor();
    assert.deepEqual(await api("GET", `api/filaments/${f.id}`), { ...f, barcodes: ["4006381333931", "4006381333948"] });
  });

  step("(bn) « Corail » et « corail » : une seule couleur dans les menus, les liens et « Mettre une bobine »", async () => {
    const abs = (await api("GET", "api/materials")).find((m) => m.name === "ABS");
    const ids = [];
    for (const [b, color_name] of [[brand, "Corail"], [poly, "corail"], [poly, "Gris"]]) {
      const f = await api("POST", "api/filaments", { brand_id: b.id, model: "ABS", material_id: abs.id, color_name });
      ids.push((await api("POST", "api/spools", { filament_id: f.id, purchase_date: `${YEAR}-01-01` })).id);
    }
    await open(`/bobines?material_id=${abs.id}&color=CORAIL`);
    for (const id of ids.slice(0, 2)) await page.locator(`a.spool-row[href="#/bobine/${id}"]`).waitFor();
    assert.equal(await page.locator(`a.spool-row[href="#/bobine/${ids[2]}"]`).count(), 0);
    assert.equal((await filterValue("Couleur")).toLowerCase(), "corail");
    assert.equal((await filterOptions("Couleur")).filter((t) => /^corail$/i.test(t)).length, 1);
    await open("/");
    await page.locator("button.slot.empty").first().click();
    const chip = page.locator("dialog .facet-chip", { hasText: /^corail$/i });
    await chip.first().waitFor();
    assert.equal(await chip.count(), 1);
    await chip.click();
    assert.equal(await page.locator("dialog .pick-row").count(), 2);
    await page.locator("dialog").getByRole("button", { name: "Fermer" }).click();
  });

  step("(bz) poids exact retiré : au-delà du restant, refusé", async () => {
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01`, initial_net_g: 200 });
    await open(`/bobine/${s.id}`);
    const box = page.locator(".quick-minus");
    await box.getByLabel("Autre poids (g)").fill("300");
    await box.getByRole("button", { name: "Retirer", exact: true }).click();
    await page.getByText("Il ne reste que 200 g").waitFor();
    await box.getByLabel("Autre poids (g)").fill("0");
    await box.getByRole("button", { name: "Retirer", exact: true }).click();
    await page.getByText("Indiquez un poids en grammes").waitFor();
    await box.getByLabel("Autre poids (g)").fill("36,6");
    await page.keyboard.press("Enter");
    await page.locator("#toast", { hasText: "−37 g" }).waitFor(); // pas la ligne de l'historique, qui arrive juste après
    assert.equal((await api("GET", `api/spools/${s.id}`)).remaining_g, 163);
    // même champ dans la fenêtre rapide de l'accueil
    const [ams] = await api("GET", "api/ams-units");
    await api("PUT", `api/spools/${s.id}/location`, { location: `AMS${ams.number}-1` });
    await open("/");
    await page.getByRole("button", { name: `Changer ou retirer : ${ams.name} · 1` }).click();
    const sheet = page.getByRole("dialog");
    if (SHOTS) await sheet.screenshot({ path: join(SHOTS, "fenetre-rapide-poids-390.png") });
    await sheet.getByLabel("Autre poids (g)").fill("500");
    await sheet.getByRole("button", { name: "Retirer", exact: true }).click();
    await sheet.getByText("Il ne reste que 163 g").waitFor(); // dans la fenêtre : pas caché derrière elle
    await sheet.getByLabel("Autre poids (g)").fill("13");
    await sheet.getByRole("button", { name: "Retirer", exact: true }).click();
    await sheet.waitFor({ state: "detached" });
    assert.equal((await api("GET", `api/spools/${s.id}`)).remaining_g, 150);
    await api("DELETE", `api/spools/${s.id}`);
  });

  step("(ca) impression terminée : corriger, choisir la bobine, retirer ; ignorer", async () => {
    const add = (extra) => api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01`, ...extra });
    const a = await add({}), b = await add({ initial_net_g: 5 }), c = await add({ note: "à choisir" });
    // propositions écrites comme le fait le suivi (services/print_log), sans Home Assistant
    const propose = (name, completed, total, lines) => execFileSync(PY, ["-c", `
import json, sqlite3, sys
name, completed, total, lines = json.loads(sys.argv[2])
c = sqlite3.connect(sys.argv[1])
i = c.execute("INSERT INTO prints(name, ended_at, completed, total_g) VALUES (?, '${YEAR}-02-03T14:05:00', ?, ?)", (name, completed, total)).lastrowid
c.executemany("INSERT INTO print_lines(print_id, place, spool_id, grams, left_g) VALUES (?, ?, ?, ?, ?)", [(i, *l) for l in lines])
c.commit()`, join(dataDir, "data", "filaments.db"), JSON.stringify([name, completed, total, lines])]);
    propose("Neuve", 0, 12, [["AMS 1 · 1", a.id, 12, 990]]);
    propose("Support casque", 1, 58, [["AMS 1 · 2", a.id, 42, 1000], ["AMS 1 · 4", b.id, 8, 5], ["AMS 9 Tray 1", null, 8, null]]);
    await open("/");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: /Impressions terminées|à valider/ }) });
    const blocks = card.locator(".print-block");
    assert.equal(await blocks.count(), 2);
    const block = blocks.first();
    assert.match(await block.innerText(), /Support casque/);
    assert.match(await block.innerText(), /Il n'en reste que 5 g/); // dépasse : prévient avant
    const remove = block.locator("button.primary");
    assert.equal(await remove.innerText(), "Retirer 58 g");
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "impression-terminee-390.png") });
    await remove.click(); // la troisième ligne n'a pas de bobine
    await block.getByText("Choisissez la bobine de AMS 9 Tray 1, ou mettez 0 g").waitFor();
    await block.getByLabel("Bobine de AMS 9 Tray 1").selectOption(String(c.id));
    await block.getByLabel("Grammes, AMS 1 · 2").fill("abc");
    await remove.click();
    await block.getByText("Grammes : nombre invalide").waitFor();
    await block.getByLabel("Grammes, AMS 1 · 2").fill("40");
    assert.equal(await remove.innerText(), "Retirer 56 g");
    await remove.click();
    await page.getByText("−56 g").waitFor();
    await page.waitForFunction(() => document.querySelectorAll(".print-block").length === 1);
    const left = async (s) => (await api("GET", `api/spools/${s.id}`)).remaining_g;
    assert.deepEqual([await left(a), await left(b), await left(c)], [960, 0, 992]);
    // arrêtée en route : estimée ; « Ignorer » ne retire rien
    assert.match(await blocks.first().innerText(), /Restant déjà modifié depuis cette impression/); // 990 g attendus
    assert.match(await blocks.first().innerText(), /Impression arrêtée.*estimé/s);
    await blocks.first().getByRole("button", { name: w("Ignorer") }).click();
    await page.waitForFunction(() => !document.querySelector(".print-block"));
    assert.equal(await left(a), 960);
    assert.deepEqual((await api("GET", "api/prints")).pending, []);
    // historique : annuler le retrait remet les grammes, l'impression redevient à valider
    await open("/impressions");
    const row = page.locator(".print-history", { hasText: "Support casque" });
    await row.locator("summary").click();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "impressions-390.png"), fullPage: true });
    await row.getByRole("button", { name: "Annuler le retrait" }).click();
    await page.getByText(/Grammes remis/).waitFor();
    assert.deepEqual([await left(a), await left(b), await left(c)], [1000, 5, 1000]);
    await page.locator(".print-block").getByRole("button", { name: w("Ignorer") }).click();
    await page.waitForFunction(() => !document.querySelector(".print-block"));
    for (const s of [a, b, c]) await api("DELETE", `api/spools/${s.id}`);
  });

  if (DONE) step("(ej) fin d'impression : grammes déjà retirés, seule la pièce reste à juger ; corriger plus tard", async () => {
    const add = (extra) => api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01`, ...extra });
    const s = await add({}), low = await add({ initial_net_g: 10 });
    // retirée toute seule, comme le fait le suivi (services/print_log)
    const now = new Date(), at = new Date(now - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 19);
    const ended = async (name, completed, ...lines) => {
      const { id } = await api("POST", "api/prints", { name, printer_id: null, lines: lines.map(([x, grams]) => ({ spool_id: x.id, grams })) });
      execFileSync(PY, ["-c", `
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute("UPDATE prints SET auto = 1, manual = 0, completed = ?, ended_at = ? WHERE id = ?", sys.argv[2:])
c.commit()`, join(dataDir, "data", "filaments.db"), String(completed), at, String(id)]);
      return id;
    };
    const left = async (x) => (await api("GET", `api/spools/${x.id}`)).remaining_g;
    await ended("Roulettes", 1, [s, 4]);
    await open("/");
    const card = page.locator("section.card.prints"), block = (name) => card.locator(".print-done", { hasText: name });
    assert.equal(await card.locator("h2").innerText(), "Impression terminée");
    const text = await block("Roulettes").innerText();
    assert.match(text, /4\sg déjà retirés de/);
    assert.match(text, /Comment est la pièce/);
    assert.doesNotMatch(text, /Retirer/); // rien ne laisse croire qu'il reste à retirer
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "fin-impression-390.png") });
    for (const b of await block("Roulettes").locator(".print-answers button").all()) assert.ok((await b.boundingBox()).height >= 40);
    // répondre range le message et ne retire rien de plus
    await block("Roulettes").getByRole("button", { name: "Avec défauts" }).click();
    await card.waitFor({ state: "detached" });
    assert.equal(await left(s), 996);
    const roulettes = (await api("GET", "api/prints/history")).prints.find((p) => p.name === "Roulettes");
    assert.equal(roulettes.result, "defauts");
    // arrêtée, bobine à 0 g : estimée, à vérifier ; OK suffit
    await ended("Vase", 0, [low, 25]);
    await open("/");
    assert.match(await block("Vase").innerText(), /Environ 10\sg déjà retirés de/);
    assert.match(await block("Vase").innerText(), /comptée comme ratée/);
    await block("Vase").getByRole("link", { name: "vérifier la bobine" }).waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "fin-impression-arretee-390.png"), fullPage: true });
    await block("Vase").getByRole("button", { name: "OK" }).click();
    await block("Vase").waitFor({ state: "detached" });
    assert.equal((await api("GET", `api/spools/${low.id}`)).status === "terminee", false);
    // corriger les grammes, puis annuler : le stock suit
    await ended("Crochet", 1, [s, 30]);
    await open("/");
    const before = await left(s);
    await block("Crochet").getByText("Corriger", { exact: true }).click();
    if (SHOTS) await block("Crochet").screenshot({ path: join(SHOTS, "fin-impression-corriger-390.png") });
    for (const b of await block("Crochet").locator(".fold button").all()) assert.ok((await b.boundingBox()).height >= 40);
    await block("Crochet").getByRole("button", { name: "Corriger les grammes" }).click();
    const sheet = page.getByRole("dialog");
    await sheet.getByRole("button", { name: "Enregistrer" }).click();
    await sheet.getByText("Changez au moins un poids").waitFor();
    await sheet.locator("input").fill("12");
    if (SHOTS) await sheet.screenshot({ path: join(SHOTS, "corriger-grammes-390.png") });
    await sheet.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByText("Grammes corrigés").waitFor();
    assert.equal(await left(s), before + 18);
    await block("Crochet").getByText(/12\sg déjà retirés/).waitFor();
    await block("Crochet").getByText("Corriger", { exact: true }).click();
    await block("Crochet").getByRole("button", { name: "Annuler le retrait" }).click();
    await card.getByText("Rien n'est encore retiré du stock.").waitFor();
    assert.equal(await left(s), before + 30);
    await card.getByRole("button", { name: "Modifier" }).click();
    await card.getByRole("button", { name: w("Ignorer") }).click();
    await page.waitForFunction(() => ![...document.querySelectorAll(".print-name")].some((x) => x.textContent === "Crochet"));
    // l'historique offre les mêmes corrections, même plus tard
    await open("/impressions");
    const row = page.locator(".print-history", { hasText: "Roulettes" });
    await row.locator("summary").click();
    await row.getByRole("button", { name: "Corriger les grammes" }).waitFor();
    if (SHOTS) await row.screenshot({ path: join(SHOTS, "historique-corriger-390.png") });
    for (const x of [s, low]) await api("DELETE", `api/spools/${x.id}`);
    // les chiffres des parcours suivants ne les comptent pas
    execFileSync(PY, ["-c", `
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute("PRAGMA foreign_keys = ON")
c.execute("DELETE FROM prints WHERE name IN ('Roulettes', 'Vase', 'Crochet')")
c.commit()`, join(dataDir, "data", "filaments.db")]);
  });

  if (NOTES) step("(ek) notes d'une impression : texte et étoile ; trois questions de fin au plus, sans réponse = terminée", async () => {
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const now = new Date(), at = new Date(now - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 19);
    const db = (code, ...args) => execFileSync(PY, ["-c", `
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute("PRAGMA foreign_keys = ON")
${code}
c.commit()`, join(dataDir, "data", "filaments.db"), ...args]);
    for (const name of ["Pièce une", "Pièce deux", "Pièce trois", "Pièce quatre"]) {
      const { id } = await api("POST", "api/prints", { name, printer_id: null, lines: [{ spool_id: s.id, grams: 4 }] });
      db(`c.execute("UPDATE prints SET auto = 1, manual = 0, ended_at = ? WHERE id = ?", sys.argv[2:])
c.execute("INSERT INTO unanswered_prints VALUES (?)", sys.argv[3:])`, at, String(id));
    }
    await open("/");
    const card = page.locator("section.card.prints"), blocks = card.locator(".print-done");
    assert.deepEqual(await blocks.locator("h3").allInnerTexts(), ["Pièce quatre", "Pièce trois", "Pièce deux"]);
    const last = blocks.first(), sheet = page.getByRole("dialog");
    await last.getByRole("button", { name: "Notes" }).click();
    await sheet.getByLabel("Votre texte (facultatif)").fill("Un peu de fils\nà 220 °C");
    await sheet.getByRole("radio", { name: "8 sur 10" }).click();
    for (const b of await sheet.getByRole("radio").all()) assert.ok((await b.boundingBox()).height >= 40);
    if (SHOTS) await sheet.screenshot({ path: join(SHOTS, "notes-impression-390.png") });
    await sheet.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByText("Notes enregistrées").waitFor();
    await last.getByRole("img", { name: "Évaluation : 8 sur 10" }).waitFor(); // sur place : la question reste
    await last.getByText("Un peu de fils").waitFor();
    assert.equal(await blocks.count(), 3);
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "notes-accueil-390.png") });
    // historique : icône et étoile dans la ligne repliée, « Terminée » sans être réussie
    await open("/impressions");
    const row = page.locator(".print-history", { hasText: "Pièce quatre" }), summary = row.locator("summary");
    assert.match(await summary.innerText(), /Terminée/);
    await summary.getByRole("img", { name: "Note écrite" }).waitFor();
    assert.equal(await summary.locator(".score-mark text").textContent(), "8");
    assert.equal(await page.locator(".print-history", { hasText: "Pièce une" }).locator(".score-mark").count(), 0);
    await page.locator(".print-totals").getByText("Sans réponse").waitFor();
    await summary.click();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "notes-historique-390.png"), fullPage: true });
    // répondre plus tard ; vider les notes les enlève
    await row.getByLabel("Résultat").selectOption("Réussie");
    await page.getByText("Résultat noté : Réussie").waitFor();
    await row.getByRole("button", { name: "Notes" }).click();
    await sheet.getByLabel("Votre texte (facultatif)").fill("");
    await sheet.getByRole("radio", { name: "8 sur 10" }).click(); // même chiffre : effacé
    await sheet.getByRole("button", { name: "Enregistrer" }).click();
    await sheet.waitFor({ state: "detached" });
    assert.equal(await summary.locator(".print-marks").isVisible(), false);
    assert.equal((await api("GET", "api/prints/history")).prints.find((p) => p.name === "Pièce quatre").result, "reussie");
    // fiche de la bobine
    await open(`/bobine/${s.id}`);
    await page.getByText(/Voir les impressions/).click();
    await page.locator(".print-results .item-row").first().getByRole("button", { name: "Notes" }).waitFor();
    if (SHOTS) await page.locator(".print-results").screenshot({ path: join(SHOTS, "notes-bobine-390.png") });
    await api("DELETE", `api/spools/${s.id}`);
    db(`c.execute("DELETE FROM prints WHERE name LIKE 'Pièce %'")`);
  });

  if (PLAIN) step("(cy) accueil : impression sûre à valider sur une ligne, « Modifier » l'ouvre ; places avant « À racheter »", async () => {
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const again = async (name) => {
      const { id } = await api("POST", "api/prints", { name, printer_id: null, lines: [{ spool_id: s.id, grams: 42 }] });
      await api("POST", `api/prints/${id}/undo`);
    };
    const left = async () => (await api("GET", `api/spools/${s.id}`)).remaining_g;
    await again("Porte-clés");
    const alert = await api("POST", "api/stock-alerts", { filament_id: petg.id, unit: "neuves", threshold: 50 });
    await open("/");
    const card = page.locator("section.card.prints");
    assert.equal(await card.locator("h2").innerText(), "1 impression à valider");
    assert.equal(await card.locator(".print-block").isVisible(), false);
    const order = await page.$$eval(".slot-group, .restock", (all) => all.map((e) => e.classList.contains("restock")));
    assert.deepEqual(order, [...order].sort((a, b) => a - b)); // « À racheter » en dernier
    assert.ok(order.at(-1));
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "accueil-court-390.png"), fullPage: true });
    await card.getByRole("button", { name: "Retirer 42 g" }).click();
    await card.waitFor({ state: "detached" });
    assert.equal(await left(), 958);
    // corriger d'abord
    await again("Patère");
    await open("/");
    await card.getByRole("button", { name: "Modifier" }).click();
    await card.locator(".print-grams input").fill("50");
    await card.getByRole("button", { name: "Retirer 50 g" }).click();
    await card.waitFor({ state: "detached" });
    assert.equal(await left(), 908);
    // une autre validée d'un toucher pendant qu'on en corrige une : ce qui est tapé reste
    await again("Bague");
    await again("Clip");
    await open("/");
    const mine = card.locator(".print-block", { hasText: "Bague" });
    await card.locator(".print-plain", { hasText: "Bague" }).getByRole("button", { name: "Modifier" }).click();
    await mine.locator(".print-grams input").fill("7");
    await card.locator(".print-plain", { hasText: "Clip" }).getByRole("button", { name: "Retirer 42 g" }).click();
    await card.locator("h2", { hasText: "1 impression à valider" }).waitFor();
    assert.equal(await card.getByText("Clip").count(), 0);
    await mine.getByRole("button", { name: "Retirer 7 g" }).click();
    await card.waitFor({ state: "detached" });
    assert.equal(await left(), 859);
    await api("DELETE", `api/stock-alerts/${alert.id}`);
    await api("DELETE", `api/spools/${s.id}`);
  });

  if (PLAIN) step("(cz) barre du bas : les impressions à un toucher ; les cinq cases tiennent ; mots simples", async () => {
    await open("/");
    const shown = () => page.$$eval(".nav-item", (all) => all.filter((e) => e.offsetWidth).map((e) => ({ text: e.innerText.trim(), cut: e.scrollWidth > e.clientWidth })));
    assert.deepEqual((await shown()).map((x) => x.text), ["Accueil", "Bobines", "Impressions", w("Références"), "Plus"]);
    for (const width of [390, 320]) {
      await page.setViewportSize({ width, height: 844 });
      assert.deepEqual((await shown()).filter((x) => x.cut), [], `${width} px`);
      if (SHOTS) await page.screenshot({ path: join(SHOTS, `barre-${width}.png`) });
    }
    await page.setViewportSize({ width: 390, height: 844 });
    await page.locator(".nav-items").getByText("Impressions").click();
    await page.locator("h1", { hasText: "Impressions" }).waitFor();
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-02-01`, tare_g: 250 });
    await open(`/bobine/${s.id}`);
    await page.getByRole("tab", { name: "Balance" }).click();
    await page.getByRole("tab", { name: "Grammes" }).waitFor();
    const text = await page.locator("#main").evaluate((e) => e.textContent);
    for (const word of ["g net", "Poids brut", "Quote-part", "Poids net"]) assert.ok(!text.includes(word), word);
    await api("DELETE", `api/spools/${s.id}`);
  });

  if (SHORT_STATS) step("(dc) Comptabilité courte : résumé, impressions, graphique ; le reste replié, gardé ouvert au retour", async () => {
    await page.goto("about:blank");
    await page.goto(`${BASE}/#/compta`);
    await page.locator("svg.chart").waitFor();
    const heads = page.locator("#main .fold-head");
    const titles = await heads.allInnerTexts();
    for (const t of ["Prix moyen au kg", "Dépenses par marque", w("Les plus utilisées"), "Ventes, dons et pertes", "Fichiers pour un tableur"]) assert.ok(titles.includes(t), t);
    assert.equal(await page.locator("#main .fold-head[aria-expanded='true']").count(), 0);
    assert.equal(await page.getByLabel("Du", { exact: true }).isVisible(), false);
    assert.equal(await page.getByLabel("Marque", { exact: true }).isVisible(), false);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "compta-courte-390.png"), fullPage: true });
    // autre regroupement : la carte ouverte le reste, l'autre reste fermée ; un aller-retour aussi
    const split = page.locator("section.card", { has: page.locator("h2", { hasText: /^Dépenses par/ }) });
    await heads.filter({ hasText: "Dépenses par marque" }).click();
    await split.getByRole("button", { name: "Matière" }).click();
    await heads.filter({ hasText: "Dépenses par matière" }).waitFor();
    assert.deepEqual(await page.locator("#main .fold-head[aria-expanded='true']").allInnerTexts(), ["Dépenses par matière"]);
    await page.evaluate(() => { location.hash = "#/"; });
    await page.locator("h1", { hasText: "Accueil" }).waitFor();
    await page.evaluate(() => { location.hash = "#/compta"; });
    await split.getByRole("button", { name: "Matière", pressed: true }).waitFor();
    // filtre du graphique et dates : ouverts d'un toucher, et tant qu'ils servent
    await page.getByText("Filtrer (matière, marque)").click();
    await page.locator(".chart-card").getByLabel("Marque", { exact: true }).selectOption({ label: "Polymaker" });
    await page.locator(".chart-filter-note").waitFor();
    assert.equal(await page.locator(".chart-card").getByLabel("Marque", { exact: true }).isVisible(), true);
    await page.getByText("Choisir les dates").click();
    await page.getByLabel("Du", { exact: true }).waitFor();
  });

  if (USE_CHART) step("(dd) fiche de la bobine : courbe du consommé, un point par relevé ; aucun relevé, pas de courbe", async () => {
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-01-01`, initial_net_g: 1000 });
    await open(`/bobine/${s.id}`);
    await page.getByText("Aucun relevé pour l'instant.").waitFor();
    assert.equal(await page.locator(".use-chart").count(), 0);
    for (const [at, value] of [["01-02T10:00", 900], ["01-05T18:30", 600], ["01-06T09:15", 675]]) {
      await api("POST", `api/spools/${s.id}/remaining`, { mode: "net", value, at: `${YEAR}-${at}` });
    }
    await page.reload();
    const chart = page.locator(".use-chart");
    await chart.getByText(`06.01.${YEAR} 09:15 · 325 g · 32.5 %`).waitFor();
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.equal(await chart.locator(".use-dot").count(), 3);
    await chart.scrollIntoViewIfNeeded();
    const first = await chart.locator(".use-dot").first().boundingBox();
    // toucher : un clic sans passage de souris avant
    await chart.locator("svg").dispatchEvent("click", { clientX: first.x + 3, clientY: first.y + 3 });
    await chart.getByText(`02.01.${YEAR} 10:00 · 100 g · 10 %`).waitFor();
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "courbe-consomme-390.png"), fullPage: true });
    await api("DELETE", `api/spools/${s.id}`);
  });

  step("(cb) réglage « Suivi des impressions » : imprimante de toute marque, coupé au départ", async () => {
    await open("/parametres?ouvrir=suivi-des-impressions");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Suivi des impressions" }) });
    await card.getByText(/Home Assistant ne répond pas/).waitFor();
    const [printer] = await api("GET", "api/printers");
    assert.equal(printer.watch, null);
    let printers = [];
    await page.route("**/api/printers/found", (r) => r.fulfill({ json: { available: true, printers } }));
    await open("/parametres?ouvrir=suivi-des-impressions");
    await card.getByText(/Aucune imprimante 3D trouvée/).waitFor();
    const bambu = "c".repeat(32), voron = "d".repeat(32);
    printers = [{ id: bambu, name: "X2D", bambu: true, sensors: { state: "sensor.x", progress: null, job: null, filament: null }, choices: [] },
      { id: voron, name: "Voron", bambu: false, sensors: { state: "sensor.v_etat", progress: null, job: null, filament: null },
        choices: [{ entity: "sensor.v_etat", name: "État Voron", roles: ["state"] }, { entity: "sensor.v_fil", name: "Filament Voron", roles: ["filament"] }] }];
    await open("/parametres?ouvrir=suivi-des-impressions");
    const device = card.getByLabel(printer.name);
    await device.selectOption(bambu);
    await card.getByText("Donne le poids de chaque bobine.").waitFor();
    await page.getByText("Paramètres enregistrés").waitFor();
    await device.selectOption(voron);
    await card.getByText(/vous tapez les grammes/).waitFor(); // pas de capteur de filament reconnu
    await card.getByText("Capteurs lus").click();
    await card.getByLabel("Filament utilisé").selectOption("sensor.v_fil");
    await card.getByText(/converti en grammes/).waitFor();
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "reglage-suivi-390.png") });
    const { watch } = (await api("GET", "api/printers"))[0];
    assert.equal(watch.device, voron);
    assert.equal(watch.sensors.filament, "sensor.v_fil");
    const end = card.getByLabel("À la fin d'une impression");
    if (DONE) assert.equal(await end.inputValue(), "auto"); // personne n'a choisi : tout seul
    await end.selectOption("proposer");
    await page.waitForFunction(async () => (await (await fetch("api/settings")).json()).print_mode === "proposer");
    await end.selectOption("auto");
    await page.waitForFunction(async () => (await (await fetch("api/settings")).json()).print_mode === "auto");
    await device.selectOption("");
    await page.waitForFunction(async () => (await (await fetch("api/printers")).json())[0].watch === null);
    await page.unroute("**/api/printers/found");
    await api("PUT", "api/settings", { print_mode: "proposer" });
  });

  step("(cc) noter une impression d'après son fichier, sans Home Assistant", async () => {
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    await open("/");
    await page.locator(".quick", { hasText: "Impression" }).click();
    const sheet = page.getByRole("dialog");
    await sheet.locator('input[type="file"]').setInputFiles({ name: "photo.gcode", mimeType: "text/plain", buffer: Buffer.from("G1 X0\n") });
    await sheet.locator(".error-box:visible").first().waitFor(); // rien à lire : le dit
    await sheet.locator('input[type="file"]').setInputFiles({ name: "Vase.gcode", mimeType: "text/plain",
      buffer: Buffer.from("G1 X0\n; filament used [mm] = 8000.0\n; filament used [g] = 23.9\n; filament_type = PETG\n; filament_colour = #112233\n") });
    await page.waitForFunction(() => document.querySelector("dialog .print-grams input")?.value === "24");
    assert.equal(await sheet.getByLabel("Nom (facultatif)").inputValue(), "Vase");
    await sheet.locator(".print-line select").selectOption(String(s.id));
    if (SHOTS) await sheet.screenshot({ path: join(SHOTS, "noter-impression-390.png") });
    await sheet.getByRole("button", { name: "Retirer du stock" }).click();
    await page.getByText("Impression notée").waitFor();
    await page.locator(".print-history", { hasText: "Vase" }).getByText(/Notée à la main/).waitFor();
    assert.equal((await api("GET", `api/spools/${s.id}`)).remaining_g, 976);
    await api("DELETE", `api/spools/${s.id}`);
  });

  if (CORRECT) step("(cx) historique : filtres, puis changer la bobine d'une impression", async () => {
    const brown = await api("POST", "api/filaments", { brand_id: petg.brand_id, model: "Essai filtre", material_id: petg.material_id, color_name: "Marron", color_hex: "#6B4226" });
    const [a, b] = [await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` }),
      await api("POST", "api/spools", { filament_id: brown.id, purchase_date: `${YEAR}-02-01` })];
    const note = (name, s, g, result = "reussie") => api("POST", "api/prints", { name, printer_id: null, result, lines: [{ spool_id: s.id, grams: g }] });
    await note("Boîte marron", b, 20);
    await note("Boîte ratée", b, 5, "ratee");
    await note("Crochet", a, 30);
    await new Promise((r) => setTimeout(r, 1100)); // relevé d'une seconde plus récente que l'impression
    await api("POST", `api/spools/${b.id}/remaining`, { mode: "net", value: 900 });
    await open("/impressions");
    const rows = page.locator(".print-history"), names = () => rows.locator("summary .row-title").allTextContents();
    const only = async (...wanted) => {
      await page.waitForFunction((n) => document.querySelectorAll(".print-history").length === n, wanted.length);
      assert.deepEqual(await names(), wanted);
    };
    // un bouton par filtre : ouvre ses choix, se colore une fois choisi, et sa croix l'enlève
    const filters = page.locator(".print-filters"), panel = page.locator(".pill-panel");
    const open1 = (label) => filters.locator(".pill-open", { hasText: label }).click();
    const pick = async (label, choice) => { await open1(label); await panel.getByRole("button", { name: choice, exact: true }).click(); };
    const drop = (label) => filters.getByRole("button", { name: new RegExp(`^Enlever ${label}`) }).click();
    await open1("Couleur");
    assert.equal(await panel.getByRole("button", { name: "Marron" }).locator(".swatch").evaluate((e) => getComputedStyle(e).backgroundColor), "rgb(107, 66, 38)");
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "historique-couleurs-390.png"), fullPage: true });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.keyboard.press("Escape");
    assert.ok(await panel.isHidden());
    await pick("Couleur", "Marron");
    assert.ok(await panel.isHidden());
    await only("Boîte ratée", "Boîte marron");
    assert.equal(await filters.locator(".pill.on").count(), 1);
    await page.getByText("2 impressions · 25 g").waitFor();
    await open1(w("Référence"));
    assert.deepEqual(await panel.getByRole("button").allTextContents(), [b.label]);
    await open1(w("Référence"));
    assert.ok(await panel.isHidden());
    const figures = page.locator(".print-totals .bar-row"), title = page.getByRole("heading", { name: "Impressions faites" });
    assert.deepEqual((await figures.allTextContents()).map((t) => t.replace(/\s/g, " ")),
      ["Réussies1 impression · prix inconnu20 g80 %", "Ratées1 impression · prix inconnu5 g20 %"]);
    // les totaux dans leur cadre, puis la liste sous son titre
    const gap = await page.evaluate(() => {
      const [box, head, first] = [".print-totals", ".print-list-title", ".print-history"].map((s) => document.querySelector(s).getBoundingClientRect());
      return [head.top - box.bottom, first.top - head.bottom];
    });
    assert.ok(gap[0] >= 16 && gap[1] >= 0, `écart ${gap}`);
    await pick("Résultat", "Avec défauts");
    await page.getByText("Aucune impression ne correspond.").waitFor();
    assert.ok(await title.isHidden());
    await pick("Résultat", "Ratées");
    await only("Boîte ratée");
    assert.ok(await title.isVisible());
    assert.match((await figures.allTextContents()).join("|"), /^Ratées[^|]*20\s%$/); // sa part de l'ensemble
    // un résultat changé met les chiffres à jour ; la période s'ajoute aux autres choix
    await pick("Période", "Aujourd'hui");
    await only("Boîte ratée");
    await rows.locator("summary").click();
    await rows.locator(".result-select").selectOption("reussie");
    await page.getByText("Aucune impression ne correspond.").waitFor();
    await rows.locator(".result-select").selectOption("ratee");
    await page.getByText("1 impression · 5 g").waitFor();
    await rows.locator("summary").click();
    const clear = page.getByRole("button", { name: "Effacer les filtres" });
    await clear.click();
    await page.waitForFunction(() => document.querySelectorAll(".print-history").length >= 3);
    assert.ok(await clear.isHidden());
    assert.equal(await filters.locator(".pill.on").count(), 0);
    assert.deepEqual(await filters.locator(".pill-open").allTextContents(), ["Période", "Matière", "Couleur", w("Référence"), "Résultat"]);
    // la croix n'enlève que son filtre
    await pick("Couleur", "Marron");
    await pick("Résultat", "Ratées");
    await only("Boîte ratée");
    await drop("Résultat");
    await only("Boîte ratée", "Boîte marron");
    await drop("Couleur");
    await page.waitForFunction(() => document.querySelectorAll(".print-history").length >= 3);
    // même bouton sur Bobines et Références, recherche comprise
    for (const path of ["/bobines", "/references"]) {
      await open(path);
      assert.ok(await clear.isHidden());
      await chooseFilter("Couleur", "Marron");
      await page.locator(".searchbar input").fill("zzz");
      await page.locator(".empty-list").waitFor();
      await clear.click();
      await page.locator(".empty-list").waitFor({ state: "detached" });
      assert.equal(await page.locator(".searchbar input").inputValue() + await filterValue("Couleur"), "");
      assert.ok(await clear.isHidden());
      if (SHOTS) { await page.locator(".searchbar input").fill("PETG"); await clear.waitFor(); await page.screenshot({ path: join(SHOTS, `effacer${path.replace("/", "-")}-390.png`) }); await clear.click(); }
    }
    await open("/impressions");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "historique-filtre-390.png"), fullPage: true });
    // filtre gardé sur une référence qui n'a plus d'impression : oublié, l'historique reste affiché
    await pick(w("Référence"), b.label);
    await only("Boîte ratée", "Boîte marron");
    await page.route("**/api/prints/history?*filament_id=*", async (route) => {
      const got = await (await route.fetch()).json();
      await route.fulfill({ json: { ...got, prints: [], references: got.references.filter((r) => r.filament_id !== brown.id) } });
    });
    await page.evaluate(() => { location.hash = "#/bobines"; });
    await page.getByRole("heading", { name: "Bobines" }).waitFor();
    await page.evaluate(() => { location.hash = "#/impressions"; });
    await page.waitForFunction(() => document.querySelectorAll(".print-history").length >= 3);
    assert.equal(await filters.locator(".pill.on").count(), 0);
    await page.unroute("**/api/prints/history?*filament_id=*");
    // une autre bobine avait servi
    const row = rows.filter({ hasText: "Crochet" });
    await row.locator("summary").click();
    await row.getByRole("button", { name: "Changer la bobine" }).click();
    const sheet = page.getByRole("dialog");
    await sheet.getByLabel("Bobine qui a vraiment servi").selectOption(String(b.id));
    await sheet.getByText("970 g → 1 000 g").waitFor();
    await sheet.getByText("reste à 900 g").waitFor(); // pesée depuis
    await sheet.getByLabel("Corriger aussi le restant noté depuis").check();
    await sheet.getByText("900 g → 870 g").waitFor();
    assert.ok(!(await sheet.textContent()).includes("null"));
    assert.ok(await sheet.getByLabel("Corriger aussi le restant noté depuis").evaluate((e) => e === document.activeElement));
    assert.equal((await api("GET", `api/spools/${b.id}`)).remaining_g, 900); // rien avant de valider
    if (SHOTS) await sheet.screenshot({ path: join(SHOTS, "changer-bobine-390.png") });
    await sheet.getByRole("button", { name: "Changer la bobine" }).click();
    await page.getByText("Bobine changée").waitFor();
    assert.deepEqual([(await api("GET", `api/spools/${a.id}`)).remaining_g, (await api("GET", `api/spools/${b.id}`)).remaining_g], [1000, 870]);
    await row.locator("summary").click();
    await row.getByRole("link", { name: b.label }).waitFor();
    // une sortie du stock : refusé, la fenêtre dit quoi faire
    await api("POST", `api/spools/${b.id}/exit`, { type: "jetee" });
    await row.getByRole("button", { name: "Changer la bobine" }).click();
    await sheet.getByLabel("Bobine qui a vraiment servi").selectOption(String(a.id));
    await sheet.getByText(/annulez d'abord sa sortie/).waitFor();
    await sheet.getByRole("button", { name: "Fermer" }).click();
    await api("DELETE", `api/spools/${a.id}`);
    await api("DELETE", `api/spools/${b.id}`);
    await api("DELETE", `api/filaments/${brown.id}`);
  });

  if (FAILED) step("(cs) résultat d'une impression : à la validation, à la main, puis sur la fiche ; chiffres dans la Comptabilité", async () => {
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01`, price_cents: 2000 });
    // notée à la main, ratée
    await open("/impressions?noter=1");
    const sheet = page.getByRole("dialog");
    await sheet.getByLabel("Nom (facultatif)").fill("Vase raté");
    await sheet.locator(".print-line select").selectOption(String(s.id));
    await sheet.locator(".print-grams input").fill("50");
    await sheet.getByLabel("Ratée").check();
    if (SHOTS) await sheet.screenshot({ path: join(SHOTS, "noter-ratee-390.png") });
    await sheet.getByRole("button", { name: "Retirer du stock" }).click();
    const row = page.locator(".print-history", { hasText: "Vase raté" });
    await row.locator("summary").getByText("Ratée", { exact: true }).waitFor();
    // de nouveau à valider : le choix est gardé, et peut changer
    await row.locator("summary").click();
    await row.getByRole("button", { name: "Annuler le retrait" }).click();
    const block = page.locator(".print-block", { hasText: "Vase raté" });
    assert.equal(await block.getByLabel("Ratée").isChecked(), true);
    if (SHOTS) await block.screenshot({ path: join(SHOTS, "valider-ratee-390.png") });
    await block.getByLabel("Réussie").check();
    await block.getByRole("button", { name: "Retirer 50 g" }).click();
    await row.waitFor();
    assert.equal(await row.locator("summary").getByText("Ratée", { exact: true }).count(), 0);
    // marquer dans l'historique garde la page : lignes chargées par « Voir plus », poids tapé dans une impression à valider
    const { id } = await api("POST", "api/prints", { name: "Encore à valider", printer_id: null, lines: [{ spool_id: s.id, grams: 5 }] });
    await api("POST", `api/prints/${id}/undo`);
    const extra = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    for (let i = 0; i < 30; i++) await api("POST", "api/prints", { name: `Pièce ${i}`, printer_id: null, lines: [{ spool_id: extra.id, grams: 1 }] });
    await open("/impressions");
    const typed = page.locator(".print-block", { hasText: "Encore à valider" }).locator(".print-grams input");
    await typed.fill("7");
    await page.getByRole("button", { name: "Voir plus" }).click();
    await row.locator("summary").click();
    const result = (el) => el.getByLabel("Résultat");
    const failedOf = async () => (await api("GET", "api/prints/history")).months.reduce((t, m) => t + m.failed, 0);
    const before = await failedOf();
    await result(row).selectOption("Ratée");
    await row.locator("summary").getByText("Ratée", { exact: true }).waitFor();
    assert.equal(await failedOf(), before + 1);
    await page.locator(".row-sub", { hasText: before ? `${before + 1} ratées` : "1 ratée" }).waitFor();
    assert.equal(await typed.inputValue(), "7");
    await result(row).selectOption("Avec défauts");
    await row.locator("summary").getByText("Avec défauts").waitFor();
    assert.equal(await failedOf(), before); // ne compte pas comme ratée
    if (SHOTS) await row.screenshot({ path: join(SHOTS, "historique-defauts-390.png") });
    await api("POST", `api/prints/${id}/ignore`);
    await api("DELETE", `api/spools/${extra.id}`);
    // sur la fiche de la bobine
    await api("POST", "api/prints", { name: "Boîte", printer_id: null, lines: [{ spool_id: s.id, grams: 150 }] });
    await open(`/bobine/${s.id}`);
    const card = page.locator("section.card.print-results");
    await card.getByText("Voir les impressions (2)").click();
    await card.locator("li.row", { hasText: "Vase raté" }).getByLabel("Résultat").selectOption("Ratée");
    await page.getByText("Résultat noté : Ratée").waitFor();
    await card.locator(".bar-row", { hasText: "Ratées" }).getByText("25 %").waitFor();
    assert.equal((await api("GET", `api/spools/${s.id}`)).remaining_g, 800); // le stock ne bouge pas
    await result(card).first().waitFor(); // liste toujours dépliée
    await api("POST", "api/prints", { name: "Calibrage", printer_id: null, result: "test", lines: [{ spool_id: s.id, grams: 50 }] });
    await open(`/bobine/${s.id}`);
    await card.locator(".bar-row", { hasText: "Tests" }).getByText("20 %").waitFor();
    assert.equal(await card.locator(".bar-row", { hasText: "Avec défauts" }).count(), 0); // aucune : pas de ligne
    await card.getByText("Voir les impressions (3)").click();
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "fiche-ratees-390.png") });
    // Comptabilité
    await open("/compta");
    const stats = page.locator("section.card", { has: page.locator("h2", { hasText: "Résultat des impressions" }) });
    await stats.getByText(/Détail par bobine/).click();
    const mine = stats.locator("li.row", { hasText: `n° ${s.id})` });
    assert.match(await mine.innerText(), /1 ratée sur 3 impressions.*250 g.*50 g de test.*Réussi.*150 g.*60 %.*Raté.*50 g.*20 %/s);
    const head = stats.locator(".spool-results-head"); // titres écrits une fois, juste au-dessus de leur colonne
    assert.equal(await head.count(), 1);
    for (const [i, title] of ["Réussi", "Raté"].entries()) {
      const [a, b] = [await head.getByText(title, { exact: true }).boundingBox(), await mine.locator(".spool-result").nth(i).boundingBox()];
      assert.ok(Math.abs(a.x + a.width - b.x - b.width) < 1, `${title} : ${a.x + a.width} / ${b.x + b.width}`);
    }
    const never = stats.locator("li.row", { hasText: "aucune ratée" }).first(); // rien de raté : un tiret
    assert.equal((await never.locator(".spool-result").nth(1).innerText()).replace("Raté", "").trim(), "–");
    if (SHOTS) await stats.screenshot({ path: join(SHOTS, "compta-ratees-390.png") });
    // graphique : barre affichée au départ, à cacher
    const chart = page.locator("section.chart-card");
    await chart.locator("svg .bar.sfail").first().waitFor();
    await chart.locator("svg .bar.sgood").first().waitFor();
    await chart.locator(".chart-detail").getByText(/Réussies.*CHF.*g/).waitFor();
    if (SHOTS) await chart.screenshot({ path: join(SHOTS, "graphique-resultats-390.png") });
    await chart.locator(".chart-detail").getByText(/Ratées.*CHF.*50\sg/).waitFor();
    await chart.getByRole("button", { name: "Ratées" }).click();
    assert.equal(await chart.locator("svg .bar.sfail").count(), 0);
    await chart.getByText("Voir les chiffres").click(); // tableau large : la page ne déborde pas
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
    await api("DELETE", `api/spools/${s.id}`);
  });

  step("(cd) ajouter une imprimante sans AMS, puis la retirer", async () => {
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Mon installation" }) });
    await card.getByRole("button", { name: "Ajouter une imprimante" }).click();
    await page.getByRole("dialog").getByLabel("Nom").fill("Ender 3");
    await page.getByRole("dialog").locator("button[type=submit]").click(); // tout le reste convient déjà : une bobine, pas d'AMS
    await page.getByText("Imprimante ajoutée").waitFor();
    const added = (await api("GET", "api/printers")).find((p) => p.name === "Ender 3");
    assert.deepEqual([added.external, added.ams4, added.ams1], [1, 0, 0]);
    await open("/");
    await page.getByText("Ender 3").first().waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "accueil-sans-ams-390.png"), fullPage: true });
    await open("/parametres");
    await card.locator("li", { hasText: "Ender 3" }).getByRole("button", { name: "Retirer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Retirer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, retirer" }).click();
    await page.getByText("Imprimante retirée").waitFor();
    assert.equal((await api("GET", "api/printers")).length, 1);
  });

  step("(ce) ce que l'imprimante voit : sur chaque place, bobine proposée ; bouton Impression pendant une impression", async () => {
    const taken = (await api("GET", "api/spools")).map((x) => x.location); // des parcours précédents ont rempli des places
    const { code: at, label: where } = (await api("GET", "api/locations")).find((l) => l.kind === "ams" && !taken.includes(l.code));
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const t = { empty: false, type: "PETG", color: "#112233", percent: 62, grams: null };
    const live = { printer_id: 1, printer: "X2D", status: "printing", name: "Roulettes", progress: 12, active: at, short: [],
      doubts: [{ key: "k", kind: "absente", place: "AMS HT 1" }], trays: { [at]: t }, uses: [{ place: where, spool_id: s.id, label: s.label, color_hex: "#112233", translucent: false, grams: 45 }] };
    await page.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    await page.route("**/api/prints/matches*", (r) => r.fulfill({ json: [s.id] }));
    await open("/");
    await page.getByText(/L'imprimante a aussi\s:\sAMS HT 1/).waitFor();
    await page.locator(".live-uses", { hasText: "45 g prévus" }).waitFor();
    const place = page.locator(`button[data-place="${at}"]`);
    assert.match(await place.innerText(), /PETG · 62 %\s*Choisir la bobine/);
    assert.match(await place.getAttribute("aria-label"), /PETG · 62\s%, choisir la bobine/);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "places-vues-390.png"), fullPage: true });
    await place.click();
    const sheet = page.getByRole("dialog");
    await sheet.getByText("L'imprimante y voit").waitFor();
    if (SHOTS) await sheet.screenshot({ path: join(SHOTS, "bobine-proposee-390.png") });
    assert.match(await sheet.locator(".pick-title").first().innerText(), /^correspondent \(1\)$/i);
    await sheet.locator(".pick-row").first().click();
    await page.locator(`.slot-wrap[data-place="${at}"]`, { hasText: "PETG · 62 %" }).waitFor();
    assert.equal((await api("GET", `api/spools/${s.id}`)).location, at);
    // « Impression » : celle en cours, pas une fenêtre vide
    await page.locator(".quick", { hasText: "Impression" }).click();
    await page.getByText("Roulettes").waitFor();
    assert.equal(await page.locator("dialog[open]").count(), 0);
    await page.getByRole("button", { name: "Noter une impression" }).click();
    await page.getByText(/celle en cours est déjà suivie/).waitFor();
    await page.unroute("**/api/prints/live");
    await page.unroute("**/api/prints/matches*");
    await api("DELETE", `api/spools/${s.id}`);
  });

  step("(cf) page laissée ouverte : tout se met à jour, rien ne tourne après l'avoir quittée", async () => {
    const own = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "fr-FR" });
    own.setDefaultTimeout(5000);
    const units = await api("GET", "api/ams-units"), full = `AMS${units.at(-1).number}`;
    const live = { printer_id: 1, printer: "X2D", status: "idle", name: null, progress: null, active: null, short: [], doubts: [], trays: {}, uses: [] };
    const ended = (id) => ({ id, name: `Pièce ${id}`, printer: "X2D", status: "a_valider", ended_at: `${YEAR}-01-02T10:00:00`, completed: true, manual: false,
      auto: false, reason: null, can_undo: false, removed_g: 0, cost_cents: null, lines: [{ id, place: null, grams: 5, removed_g: 0, spool_id: null, label: null, color_hex: null }] });
    let pending = [ended(901)], asked = 0;
    await own.route("**/api/prints/live", (r) => { asked++; return r.fulfill({ json: [live] }); });
    await own.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending, recent: [] } }));
    await own.route("**/api/prints/90*/ignore", (r) => { pending = []; return r.fulfill({ json: { ok: true } }); });
    await own.clock.install();
    const tick = async () => { await own.clock.runFor(31_000); await own.waitForTimeout(200); };
    try {
      await own.goto(`${BASE}/#/`);
      const link = own.locator(".quick-print");
      assert.equal(await link.getAttribute("href"), "#/impressions?noter=1");
      Object.assign(live, { status: "printing", name: "Roulettes", progress: 3,
        trays: { [`${full}-1`]: { empty: false, type: "PLA", color: "#112233", percent: null, grams: null } } });
      await tick();
      await own.getByText("En ce moment").waitFor();
      assert.equal(await link.getAttribute("href"), "#/impressions");
      const group = own.locator(".slot-group", { has: own.locator(`[data-place="${full}-1"]`) });
      assert.match(await group.locator(".slot-count").innerText(), /^\d\/\d$/); // pas « vide » au-dessus d'une place occupée
      // Impressions : une correction tapée puis l'impression ignorée, la suivante arrive quand même
      await own.evaluate(() => { location.hash = "#/impressions"; });
      await own.getByText(QUALITY ? "Rien à noter : cette impression" : "Déjà suivie").waitFor();
      await own.locator(".print-block input").first().fill("7");
      await own.locator(".print-block").getByRole("button", { name: w("Ignorer") }).click();
      await own.locator(".print-block").waitFor({ state: "detached" });
      pending = [ended(902)];
      Object.assign(live, { status: "idle", name: null, trays: {} });
      await own.evaluate(() => document.activeElement?.blur());
      await tick();
      await own.getByText("Pièce 902").first().waitFor();
      assert.equal(await own.getByText(QUALITY ? "Rien à noter : cette impression" : "Déjà suivie").count(), 0);
      // ailleurs : au plus un dernier tour, puis plus aucune demande
      await own.evaluate(() => { location.hash = "#/bobines"; });
      await own.locator("h1", { hasText: "Bobines" }).waitFor();
      await tick();
      asked = 0;
      await tick();
      assert.equal(asked, 0);
    } finally { await own.close(); }
  });

  step("(cg) bobine reconnue par sa puce : notée pendant que l'accueil est ouvert, désaccord, fiche (bêta)", async () => {
    if (!CHIPS) return;
    const taken = (await api("GET", "api/spools")).map((x) => x.location);
    const { code: at, label: where } = (await api("GET", "api/locations")).find((l) => l.kind === "ams" && !taken.includes(l.code));
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const own = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "fr-FR" });
    own.setDefaultTimeout(5000);
    const tray = { empty: false, type: "PETG", color: "#112233", percent: 62, grams: null };
    const live = { printer_id: 1, printer: "X2D", status: "idle", name: null, progress: null, active: null, short: [], doubts: [],
      trays: { [at]: tray }, uses: [], spools: {} };
    let answered = null;
    await own.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    await own.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending: [], recent: [] } }));
    await own.route("**/api/prints/doubts/ok", (r) => { answered = r.request().postDataJSON().key; live.doubts = []; return r.fulfill({ json: { ok: true } }); });
    await own.clock.install();
    const tick = async () => { await own.clock.runFor(31_000); await own.waitForTimeout(200); };
    try {
      await own.goto(`${BASE}/#/`);
      await own.locator(`button[data-place="${at}"]`).waitFor();
      await api("PUT", `api/spools/${s.id}/location`, { location: at }); // ce que fait le module quand l'AMS la reconnaît
      Object.assign(live, { trays: { [at]: { ...tray, known: true } }, spools: { [at]: s.id } });
      await tick();
      await own.locator(`.slot-wrap[data-place="${at}"]`, { hasText: "PETG · 62 % · reconnue" }).waitFor();
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "bobine-reconnue-390.png"), fullPage: true });
      live.trays = { [at]: tray };
      live.doubts = [{ key: "k", kind: "puce", place: where, label: s.label, spool_id: s.id, recognised: "Bambu Lab PLA Basic Noir" }];
      await tick();
      const warning = own.locator(".live-warning", { hasText: "l'AMS reconnaît" });
      await warning.waitFor();
      if (SHOTS) await own.locator(".live").screenshot({ path: join(SHOTS, "puce-desaccord-390.png") });
      await warning.getByRole("button", { name: "C'est bien elle" }).click();
      await own.getByText("Noté : l'AMS la reconnaîtra").waitFor();
      assert.equal(answered, "k");
      await warning.waitFor({ state: "detached" });
      await own.route(`**/api/spools/${s.id}`, async (r) => { const a = await r.fetch(); await r.fulfill({ json: { ...(await a.json()), chip: true } }); });
      await own.evaluate((id) => { location.hash = `#/bobine/${id}`; }, s.id);
      await own.getByText("Reconnue par l'AMS").waitFor();
    } finally { await own.close(); }
    await api("DELETE", `api/spools/${s.id}`);
  });

  step("(dj) reste lu par l'AMS sur la fiche : corriger, attendre, ou rien (bêta)", async () => {
    if (!existsSync(join(ROOT, ADDON, "app/static/js/print-estimate.js"))) return;
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const own = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, locale: "fr-FR" });
    own.setDefaultTimeout(5000);
    let answer = { grams: 480, can_correct: true, wait: false, never_noted: true }, sent = null;
    await own.route(`**/api/prints/estimate/${s.id}`, async (r) => {
      if (r.request().method() === "GET") return r.fulfill({ json: answer });
      sent = r.request().postDataJSON();
      await api("POST", `api/spools/${s.id}/remaining`, { mode: "net", value: sent.grams });
      answer = { grams: 480, can_correct: false, wait: false, never_noted: false };
      return r.fulfill({ json: {} });
    });
    const line = own.locator(".ams-estimate"), fix = line.getByRole("button", { name: "Corriger" });
    const card = own.locator(".card", { has: own.locator(".remaining-big") });
    try {
      await own.goto(`${BASE}/#/bobine/${s.id}`);
      await line.getByText("L'AMS estime environ 480 g").waitFor();
      await line.getByText("Jamais notée : l'application la compte pleine.").waitFor();
      assert.ok((await fix.boundingBox()).height >= 40);
      assert.ok(await own.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      if (SHOTS) await card.screenshot({ path: join(SHOTS, "reste-ams-390.png") });
      await fix.click();
      await own.getByText("Restant enregistré").waitFor();
      await line.getByText("Le calcul de l'application est en général plus juste.").waitFor();
      assert.deepEqual([sent, await fix.count()], [{ grams: 480 }, 0]);
      await own.locator(".remaining-big", { hasText: "480 g" }).waitFor();
      answer = { grams: 300, can_correct: false, wait: true, never_noted: false };
      await own.emulateMedia({ colorScheme: "dark" });
      await own.reload();
      await line.getByText("attendez que l'impression soit finie").waitFor();
      assert.equal(await fix.count(), 0);
      if (SHOTS) await card.screenshot({ path: join(SHOTS, "reste-ams-attente-390.png") });
      answer = { grams: 300, can_correct: true, wait: false, never_noted: false };
      await own.setViewportSize({ width: 1280, height: 900 });
      await own.reload();
      await fix.waitFor();
      if (SHOTS) await card.screenshot({ path: join(SHOTS, "reste-ams-pc.png") });
      answer = null;
      await own.reload();
      await own.locator(".remaining-big").waitFor();
      assert.equal(await line.count(), 0);
      await own.route(`**/api/prints/estimate/${s.id}`, (r) => r.fulfill({ status: 500, json: { detail: "panne" } }));
      await own.reload();
      await own.locator(".remaining-big").waitFor(); // l'estimation manque, la fiche reste
    } finally { await own.close(); }
    await api("DELETE", `api/spools/${s.id}`);
  });

  step("(cq) 0 g selon l'appli : à vérifier, il en reste, puis finie en changeant de bobine", async () => {
    if (!existsSync(join(ROOT, ADDON, "app/static/js/empty-check.js"))) return;
    const [ams] = await api("GET", "api/ams-units");
    const at = `AMS${ams.number}-1`;
    const add = (note) => api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01`, note });
    const s = await add("à vérifier"), next = await add("la suivante");
    await api("PUT", `api/spools/${s.id}/location`, { location: at });
    await api("POST", `api/spools/${s.id}/remaining`, { mode: "net", value: 0 });
    const slot = page.locator(`[data-place="${at}"]`);
    const sheet = page.getByRole("dialog");
    await open("/");
    await slot.getByText("À vérifier : vide ?").waitFor();
    if (SHOTS) await slot.screenshot({ path: join(SHOTS, "a-verifier-place-390.png") });
    await slot.locator(".slot-quick").click();
    await sheet.getByText("0 g selon l'appli : est-elle vraiment vide ?").waitFor();
    if (SHOTS) await sheet.screenshot({ path: join(SHOTS, "a-verifier-fenetre-390.png") });
    await sheet.getByRole("button", { name: "Noter" }).click();
    await sheet.getByText("Indiquez un poids en grammes").waitFor();
    await sheet.getByLabel("Restant approximatif (g)").fill("150");
    await sheet.getByRole("button", { name: "Noter" }).click();
    await sheet.waitFor({ state: "detached" });
    await slot.getByText("150 g").waitFor();
    assert.equal(await slot.locator(".slot-check").count(), 0);
    await api("POST", `api/spools/${s.id}/remaining`, { mode: "net", value: 0 });
    await open(`/bobine/${s.id}`);
    await page.locator(".empty-check").waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "a-verifier-fiche-390.png") });
    await open("/");
    await slot.locator(".slot-quick").click();
    await sheet.getByRole("button", { name: "Changer de bobine" }).click();
    await sheet.locator(".pick-row", { hasText: `n° ${next.id}` }).click();
    await page.getByRole("button", { name: "Elle est finie" }).click();
    await page.getByText("l'ancienne est terminée").waitFor();
    const [old, now] = [await api("GET", `api/spools/${s.id}`), await api("GET", `api/spools/${next.id}`)];
    assert.deepEqual([old.status, now.location], ["terminee", at]);
    for (const x of [s, next]) await api("DELETE", `api/spools/${x.id}`);
  });

  step("(ch) image du modèle, humidité de chaque AMS, caméra sur la page Impressions seulement", async () => {
    if (!PICTURES) return; // bêta
    const own = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "fr-FR" });
    own.setDefaultTimeout(5000);
    const svg = (color) => ({ contentType: "image/svg+xml",
      body: `<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90"><circle cx="80" cy="45" r="30" fill="${color}"/></svg>` });
    const live = { printer_id: 1, printer: "X2D", status: "printing", name: "Casque de moto", progress: 34, active: null, short: [], doubts: [], trays: {}, uses: [],
      humidity: { "AMS1-1": 18 }, picture: "api/prints/live/1/picture?v=1", camera: "api/prints/live/1/camera" };
    const pending = [{ id: 901, name: "Support casque", printer: "X2D", status: "attente", ended_at: `${YEAR}-01-02T10:00:00`, completed: true, manual: false,
      auto: false, reason: null, can_undo: false, removed_g: 0, cost_cents: null, total_g: 5, picture: "api/prints/901/picture?v=1",
      lines: [{ id: 1, place: null, grams: 5, removed_g: 0, spool_id: null, label: null, color_hex: null }] }];
    let shots = 0, works = true;
    await own.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    await own.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending, recent: [] } }));
    await own.route("**/api/prints/live/1/picture*", (r) => r.fulfill(svg("#d32f2f")));
    await own.route("**/api/prints/901/picture*", (r) => r.fulfill(svg("#1e60d0")));
    await own.route("**/api/prints/live/1/camera*", (r) => { shots++; return works ? r.fulfill(svg("#888")) : r.fulfill({ status: 404 }); });
    await own.clock.install();
    const tick = async (ms) => { await own.clock.runFor(ms); await own.waitForTimeout(200); };
    const shown = (sel) => own.locator(sel).evaluate((i) => i.naturalWidth > 0 && i.getBoundingClientRect().width > 0);
    try {
      await own.goto(`${BASE}/#/`);
      await own.locator(".live .print-picture").waitFor();
      assert.ok(await shown(".live .print-picture") && await shown(".print-block .print-picture"));
      const group = own.locator(".slot-group", { has: own.locator('[data-place="AMS1-1"]') });
      assert.match(await group.locator("h2 .slot-humidity").innerText(), /^18\s%$/);
      assert.equal(await own.locator(".slot-humidity").count(), 1);
      assert.equal(await own.locator(".live-camera").count() + shots, 0); // l'accueil reste léger
      assert.ok(await own.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "image-humidite-390.png"), fullPage: true });
      // plus d'humidité ni d'image : plus rien à leur place
      Object.assign(live, { humidity: {}, picture: null });
      await tick(31_000);
      await own.locator(".live .print-picture").waitFor({ state: "detached" });
      assert.equal(await own.locator(".slot-humidity").count(), 0);
      // page Impressions : la caméra, tenue à jour
      await own.evaluate(() => { location.hash = "#/impressions"; });
      await own.locator("h1", { hasText: "Impressions" }).waitFor();
      await tick(100);
      await own.locator(".live-camera img").waitFor();
      assert.ok(await shown(".live-camera img"));
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "camera-390.png"), fullPage: true });
      const before = shots;
      await tick(11_000);
      assert.equal(shots, before + 1);
      works = false; // une image arrêtée ferait croire que tout va bien
      await tick(11_000);
      await own.getByText("La caméra ne répond pas pour l'instant.").waitFor();
      assert.equal(await own.locator(".live-camera img").isVisible(), false);
      works = true;
      await tick(31_000);
      await own.locator(".live-camera img").waitFor();
      // page quittée : plus aucune demande
      await own.evaluate(() => { location.hash = "#/bobines"; });
      await own.locator("h1", { hasText: "Bobines" }).waitFor();
      await tick(31_000);
      shots = 0;
      await tick(61_000);
      assert.equal(shots, 0);
    } finally { await own.close(); }
  });

  step("(dh) caméra : le direct en la touchant, arrêté en la touchant de nouveau ou en quittant la page", async () => {
    if (!CAMERA_LIVE) return; // bêta
    const own = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "fr-FR" });
    own.setDefaultTimeout(8000);
    const live = { printer_id: 1, printer: "X2D", status: "printing", name: "Casque de moto", progress: 34, active: null, short: [], doubts: [], trays: {}, uses: [],
      humidity: {}, picture: null, camera: "api/prints/live/1/camera" };
    let shots = 0, videos = 0, asked = 0, stream = true;
    await own.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    await own.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending: [], recent: [] } }));
    await own.route("**/api/prints/live/1/camera?*", (r) => { shots++; return r.fulfill({ contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90"><rect width="160" height="90" fill="#888"/></svg>' }); });
    await own.route("**/api/prints/live/1/camera/webrtc", (r) => r.fulfill({ status: 404, json: { detail: "non" } })); // go2rtc absent
    await own.route("**/api/prints/live/1/camera/stream", (r) => { asked++; return stream ? r.fulfill({ json: { url: "api/prints/live/1/camera/stream/playlist.m3u8" } }) : r.fulfill({ status: 404, json: { detail: "non" } }); });
    await own.route("**/api/prints/live/1/camera/stream/*", (r) => { videos++; return r.fulfill({ path: join(ROOT, "tests/e2e/live-video", new URL(r.request().url()).pathname.split("/").pop()) }); });
    const view = own.getByRole("button", { name: /Voir en direct|En direct|Images rapprochées|Connexion/ });
    const time = () => own.locator(".camera-view video").evaluate((v) => v.currentTime);
    try {
      await own.goto(`${BASE}/#/impressions`);
      await own.getByRole("button", { name: "Voir en direct" }).waitFor();
      assert.deepEqual([asked, videos], [0, 0]); // rien tant qu'on ne le demande pas
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "camera-repos-390.png") });
      await view.click();
      await own.getByRole("button", { name: "En direct", exact: true }).waitFor();
      const from = await time();
      await own.waitForTimeout(700);
      assert.ok(await time() > from && videos > 1);
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "camera-direct-390.png") });
      await view.click();
      await own.getByRole("button", { name: "Voir en direct" }).waitFor();
      await own.waitForTimeout(300);
      const after = videos;
      await own.waitForTimeout(2500);
      assert.equal(videos, after); // plus rien n'est demandé
      // page quittée pendant le direct
      await view.click();
      await own.getByRole("button", { name: "En direct", exact: true }).waitFor();
      await own.evaluate(() => { location.hash = "#/bobines"; });
      await own.locator("h1", { hasText: "Bobines" }).waitFor();
      await own.waitForTimeout(1300);
      const left = videos;
      await own.waitForTimeout(2500);
      assert.equal(videos, left);
      // caméra sans flux : des images rapprochées, annoncées comme telles
      stream = false;
      await own.evaluate(() => { location.hash = "#/impressions"; });
      await own.getByRole("button", { name: "Voir en direct" }).click();
      await own.getByText(/Le direct ne marche pas avec cette caméra/).waitFor();
      const before = shots;
      await own.waitForTimeout(2600);
      assert.ok(shots >= before + 2);
      assert.ok(await own.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await view.click();
      await own.getByRole("button", { name: "Voir en direct" }).waitFor();
      assert.equal(await own.getByText(/Le direct ne marche pas/).isVisible(), false);
    } finally { await own.close(); }
  });

  step("(dl) caméra : le direct de Home Assistant (WebRTC), son compteur, et une image arrêtée annoncée comme telle", async () => {
    if (!CAMERA_WEBRTC) return; // bêta
    const own = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "fr-FR" });
    own.setDefaultTimeout(12_000);
    const live = { printer_id: 1, printer: "X2D", status: "printing", name: "Casque de moto", progress: 34, active: null, short: [], doubts: [], trays: {}, uses: [],
      humidity: {}, picture: null, camera: "api/prints/live/1/camera" };
    let hls = 0, offers = 0, closed = 0, answers = true, late = null;
    await own.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    await own.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending: [], recent: [] } }));
    await own.route("**/api/prints/live/1/camera?*", (r) => r.fulfill({ contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90"><rect width="160" height="90" fill="#888"/></svg>' }));
    await own.route("**/api/prints/live/1/camera/stream", (r) => { hls++; return r.fulfill({ status: 404, json: { detail: "non" } }); });
    await own.route("**/api/prints/live/1/camera/webrtc", async (r) => {
      if (r.request().method() === "GET") return r.fulfill({ json: { configuration: {} } });
      offers++;
      if (late) { await late; late = null; return r.fulfill({ status: 404, json: { detail: "non" } }); }
      if (!answers) return r.fulfill({ status: 404, json: { detail: "non" } });
      // l'autre bout : une image qui bouge, donnée par la page elle-même
      const answer = await own.evaluate(async (sdp) => {
        const canvas = Object.assign(document.createElement("canvas"), { width: 160, height: 90 }), draw = canvas.getContext("2d");
        setInterval(() => { draw.fillStyle = `hsl(${Date.now() / 10 % 360} 80% 50%)`; draw.fillRect(0, 0, 160, 90); }, 50);
        draw.fillRect(0, 0, 160, 90);
        const far = new RTCPeerConnection(), [track] = canvas.captureStream().getTracks(), sender = far.addTrack(track);
        window.send = (on) => sender.replaceTrack(on ? track : null);
        await far.setRemoteDescription({ type: "offer", sdp });
        await far.setLocalDescription(await far.createAnswer());
        await new Promise((done) => { if (far.iceGatheringState === "complete") done(); else far.onicegatheringstatechange = () => far.iceGatheringState === "complete" && done(); });
        return far.localDescription.sdp;
      }, r.request().postDataJSON().offer);
      return r.fulfill({ json: { session: "abc", answer, candidates: [] } });
    });
    await own.route("**/api/prints/live/1/camera/webrtc/abc", (r) => {
      if (r.request().method() === "DELETE") { closed++; return r.fulfill({ status: 204 }); }
      return r.fulfill({ json: { candidates: [] } });
    });
    const badge = own.locator(".camera-badge");
    const shows = async (text) => { await badge.filter({ hasText: text }).waitFor(); };
    try {
      await own.goto(`${BASE}/#/impressions`);
      await own.getByRole("button", { name: "Voir en direct" }).click();
      await shows(/^En direct\s*0:0[2-4]$/); // il avance avec l'image
      assert.deepEqual([offers, hls], [1, 0]);
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "camera-webrtc-390.png") });
      await own.evaluate(() => { return window.send(false); });
      await shows(/^Image arrêtée/);
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "camera-arretee-390.png") });
      await own.evaluate(() => { return window.send(true); });
      await shows(/^En direct/); // repart seule
      assert.equal(offers, 1);
      await badge.click();
      await own.getByRole("button", { name: "Voir en direct" }).waitFor();
      for (let i = 0; closed === 0 && i < 50; i++) await own.waitForTimeout(50);
      assert.equal(closed, 1);
      // un premier essai, arrêté, qui n'est refusé qu'ensuite : le suivant n'en souffre pas
      let refuse;
      late = new Promise((r) => { refuse = r; });
      await badge.click();
      await shows(/^Connexion/);
      for (let i = 0; offers < 2 && i < 60; i++) await own.waitForTimeout(50);
      const waiting = late;
      late = null;
      await badge.click();
      await badge.click();
      await shows(/^En direct/);
      refuse(); await waiting;
      await own.waitForTimeout(1500);
      const drawn = () => own.locator(".camera-view video").evaluate((v) => v.getVideoPlaybackQuality().totalVideoFrames);
      const from = await drawn();
      await own.waitForTimeout(500);
      assert.ok(await drawn() > from);
      assert.deepEqual([offers, hls], [3, 0]);
      // une vidéo qui se fige après une seconde n'est pas redemandée sans fin : le flux, puis des images
      await own.evaluate(() => window.send(false));
      await badge.filter({ hasText: /^Images rapprochées/ }).waitFor({ timeout: 25_000 });
      assert.deepEqual([offers, hls], [3, 1]);
      await badge.click();
      // Home Assistant ne donne pas de réponse
      answers = false;
      await badge.click();
      await shows(/^Images rapprochées/);
      assert.deepEqual([offers, hls], [4, 2]);
    } finally { await own.close(); }
  });

  step("(dq) plein écran : image du modèle, photo de fin et caméra, qui continue sans se reconnecter", async () => {
    if (!FULL) return; // bêta
    const context = await browser.newContext({ viewport: { width: 390, height: 844 }, locale: "fr-FR", hasTouch: true, isMobile: true });
    const own = await context.newPage();
    own.setDefaultTimeout(8000);
    const svg = (w, h_, color) => ({ contentType: "image/svg+xml",
      body: `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h_}"><rect x="10%" y="10%" width="80%" height="80%" fill="${color}"/></svg>` });
    const live = { printer_id: 1, printer: "X2D", status: "printing", name: "Casque de moto", progress: 34, active: null, short: [], doubts: [], trays: {}, uses: [],
      humidity: {}, picture: "api/prints/live/1/picture?v=1", camera: "api/prints/live/1/camera" };
    const old = { id: 903, name: "Couvercle", printer: "X2D", status: "retiree", ended_at: `${YEAR}-01-02T10:00:00`, completed: true, manual: false, auto: false,
      can_undo: true, removed_g: 5, cost_cents: null, result: "reussie", picture: "api/prints/903/picture?v=1", photo: "api/prints/903/photo?v=1", conditions: null,
      lines: [{ id: 1, place: null, grams: 5, removed_g: 5, spool_id: null, label: null, color_hex: null }] };
    let asked = 0;
    await own.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    await own.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending: [], recent: [] } }));
    await own.route("**/api/prints/history*", async (r) => {
      const json = await (await r.fetch()).json();
      return r.fulfill({ json: { ...json, prints: [old] } });
    });
    await own.route("**/picture?*", (r) => r.fulfill(svg(300, 300, "#d32f2f")));
    await own.route("**/photo?*", (r) => r.fulfill(svg(960, 540, "#1e60d0")));
    await own.route("**/api/prints/live/1/camera?*", (r) => r.fulfill(svg(960, 540, "#888")));
    await own.route("**/api/prints/live/1/camera/webrtc", (r) => r.fulfill({ status: 404, json: { detail: "non" } }));
    await own.route("**/api/prints/live/1/camera/stream", (r) => { asked++; return r.fulfill({ json: { url: "api/prints/live/1/camera/stream/playlist.m3u8" } }); });
    await own.route("**/api/prints/live/1/camera/stream/*", (r) => r.fulfill({ path: join(ROOT, "tests/e2e/live-video", new URL(r.request().url()).pathname.split("/").pop()) }));
    const viewer = own.locator("dialog.viewer"), shut = viewer.getByRole("button", { name: "Fermer" });
    const real = () => own.evaluate(() => Boolean(document.fullscreenElement));
    const closed = async () => { await viewer.waitFor({ state: "detached" }); await own.waitForFunction(() => !document.fullscreenElement); };
    const size = async (sel) => { const b = await viewer.locator(sel).boundingBox(); return [Math.round(b.width), Math.round(b.height)]; };
    const shot = async (name) => { if (SHOTS) await own.screenshot({ path: join(SHOTS, `plein-ecran-${name}.png`) }); };
    try {
      // accueil : l'image s'ouvre, sans suivre le lien de la carte
      await own.goto(`${BASE}/#/`);
      await own.locator(".live .print-picture").waitFor();
      await shot("accueil");
      await own.locator(".live").getByRole("button", { name: "Voir l'image en plein écran" }).click();
      await own.waitForFunction(() => document.fullscreenElement);
      assert.match(own.url(), /#\/$/);
      assert.equal((await size("img"))[0], await own.evaluate(() => innerWidth));
      await shot("dessin");
      await shut.click();
      await closed();
      // Impressions : photo en largeur, tournée sur un téléphone tenu droit, droite s'il est couché
      await own.goto(`${BASE}/#/impressions`);
      const row = own.locator(".print-history", { hasText: "Couvercle" });
      await row.locator("summary").click();
      await row.getByRole("button", { name: "Voir l'image en plein écran" }).waitFor();
      await own.waitForFunction(() => document.querySelector(".end-photo img").naturalWidth > 0);
      await row.locator(".end-photo").scrollIntoViewIfNeeded();
      await shot("historique");
      await row.getByRole("button", { name: "Agrandir la photo de la pièce" }).click();
      await viewer.locator(".viewer-stage.wide").waitFor();
      const turned = () => viewer.locator(".viewer-media").evaluate((m) => getComputedStyle(m).transform !== "none");
      assert.equal(await turned(), true);
      assert.ok((await size(".viewer-media"))[1] > 700);
      await shot("photo");
      await own.setViewportSize({ width: 844, height: 390 });
      await own.waitForFunction(() => getComputedStyle(document.querySelector(".viewer-media")).transform === "none");
      await own.setViewportSize({ width: 390, height: 844 });
      await own.evaluate(() => document.exitFullscreen()); // « retour » d'Android
      await closed();
      // caméra : le même direct, dans la page puis en plein écran, et retour
      await own.getByRole("button", { name: "Voir en direct" }).click();
      await own.getByRole("button", { name: /^En direct/ }).waitFor();
      const video = await own.locator(".camera-view video").elementHandle();
      const holds = await own.locator(".live-holder").evaluate((e) => e.offsetHeight);
      await own.getByRole("button", { name: "Voir la caméra en plein écran" }).click();
      await viewer.locator(".camera-view video").waitFor();
      assert.equal(await own.locator(".live-holder").evaluate((e) => e.offsetHeight), holds); // la page ne bouge pas derrière
      const from = await video.evaluate((v) => v.currentTime);
      await own.waitForFunction(([v, t]) => v.currentTime > t + 0.3 && !v.paused, [video, from]);
      assert.equal(await turned(), true);
      assert.deepEqual(await size(".camera-frame"), await size(".viewer-stage")); // rien de coupé, badge compris
      await own.waitForTimeout(400); // apparition finie
      await shot("camera");
      await shut.click();
      await closed();
      await own.locator(".live-holder .camera-view video").waitFor();
      await own.waitForFunction(() => document.activeElement.className === "camera-full");
      await own.waitForFunction(([v, t]) => v.isConnected && !v.paused && v.currentTime > t + 0.6, [video, from]);
      assert.equal(asked, 1);
      // page quittée en plein écran : fenêtre fermée
      await own.getByRole("button", { name: "Voir la caméra en plein écran" }).click();
      await viewer.waitFor();
      await own.evaluate(() => { location.hash = "#/bobines"; });
      await closed();
      await own.locator("h1", { hasText: "Bobines" }).waitFor();
      // sans le plein écran du navigateur (iPhone) : toute la fenêtre
      await own.evaluate(() => { Element.prototype.requestFullscreen = undefined; location.hash = "#/impressions"; });
      await own.getByRole("button", { name: "Voir la caméra en plein écran" }).click();
      await viewer.waitFor();
      assert.equal(await real(), false);
      assert.deepEqual(await size(".viewer-stage"), await own.evaluate(() => [innerWidth, innerHeight]));
      await own.keyboard.press("Escape");
      await closed();
      assert.ok(await own.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    } finally { await context.close(); }
  });

  step("(dr) caméra en plein écran : la page relue derrière ne la reprend pas, une caméra muette est dite", async () => {
    if (!FULL) return; // bêta
    const own = await browser.newPage({ viewport: { width: 1280, height: 800 }, locale: "fr-FR" });
    own.setDefaultTimeout(5000);
    const live = { printer_id: 1, printer: "X2D", status: "printing", name: "Casque de moto", progress: 34, active: null, short: [], doubts: [], trays: {}, uses: [],
      humidity: {}, picture: null, camera: "api/prints/live/1/camera" };
    let works = true;
    await own.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    await own.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending: [], recent: [] } }));
    await own.route("**/api/prints/live/1/camera?*", (r) => (works ? r.fulfill({ contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540"><rect width="960" height="540" fill="#888"/></svg>' }) : r.fulfill({ status: 404 })));
    await own.clock.install();
    const tick = async (ms) => { await own.clock.runFor(ms); await own.waitForTimeout(200); };
    const viewer = own.locator("dialog.viewer");
    try {
      await own.goto(`${BASE}/#/impressions`);
      await own.locator("h1", { hasText: "Impressions" }).waitFor();
      await tick(100);
      await own.getByRole("button", { name: "Voir la caméra en plein écran" }).click();
      await viewer.locator(".camera-view img").waitFor();
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "plein-ecran-camera-pc.png") });
      live.progress = 50;
      await tick(31_000);
      assert.equal(await viewer.locator(".camera-view img").isVisible(), true);
      works = false;
      await tick(11_000);
      await viewer.getByText("La caméra ne répond pas pour l'instant.").waitFor();
      await viewer.getByRole("button", { name: "Fermer" }).click();
      await viewer.waitFor({ state: "detached" });
      await tick(31_000);
      assert.match(await own.locator(".live-percent").innerText(), /^50/); // la page reprend
      assert.equal(await own.locator(".live-camera").count(), 1);
      // page déjà en train d'être relue quand la caméra s'ouvre : après une réponse, puis pour une impression finie
      works = true;
      await tick(31_000);
      const full = own.getByRole("button", { name: "Voir la caméra en plein écran" }), camera = await own.locator(".live-camera").elementHandle();
      const back = async () => {
        assert.equal(await viewer.locator(".camera-view").isVisible(), true);
        await viewer.getByRole("button", { name: "Fermer" }).click();
        await viewer.waitFor({ state: "detached" });
        await tick(100);
      };
      let release;
      live.doubts = [{ key: "a", kind: "matiere", code: "AMS1-1", place: "AMS 1 · 1", label: "PLA", seen_type: "PETG" }];
      await tick(31_000);
      await own.route("**/api/prints/doubts/ok", (r) => r.fulfill({ json: { ok: true } }));
      await own.route("**/api/prints/live", async (r) => { await new Promise((done) => { release = done; }); return r.fulfill({ json: [live] }); });
      await own.getByRole("button", { name: "C'est normal" }).click();
      for (let i = 0; !release && i < 50; i++) await own.waitForTimeout(50);
      await full.click();
      live.doubts = [];
      release();
      await own.waitForTimeout(300);
      await back();
      assert.equal(await camera.evaluate((e) => e.isConnected), true);
      assert.equal(await own.getByRole("button", { name: "C'est normal" }).count(), 0); // relue à la fermeture
      await own.unroute("**/api/prints/live");
      await own.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
      release = null;
      await own.route("**/api/prints/history*", async (r) => { await new Promise((done) => { release = done; }); return r.continue(); }, { times: 1 });
      await own.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending: [], recent: [{ id: 999, status: "retiree" }] } }));
      await tick(31_000);
      for (let i = 0; !release && i < 50; i++) await own.waitForTimeout(50);
      await full.click();
      release();
      await own.waitForTimeout(300);
      await back();
      await own.locator(".live-camera .camera-view").waitFor();
      assert.equal(await own.locator(".live-camera").count(), 1);
      // fermée et rouverte aussitôt : la sortie de la première ne ferme pas la seconde
      await full.click();
      await own.waitForFunction(() => document.fullscreenElement);
      await own.evaluate(() => { document.querySelector(".viewer-close").click(); document.querySelector(".camera-full").click(); });
      await own.waitForTimeout(500);
      await back();
    } finally { await own.close(); }
  });

  step("(cv) impression en cours : l'essentiel sur l'accueil, le détail sur la page Impressions", async () => {
    if (!FIGURES) return; // bêta
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const own = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "fr-FR" });
    own.setDefaultTimeout(5000);
    const live = { printer_id: 1, printer: "X2D", status: "printing", name: "Casque de moto", progress: 34, active: null, short: [], doubts: [], trays: {}, spools: {},
      humidity: {}, picture: null, camera: null,
      uses: [{ place: "Bambu Lab X2D du garage · Externe 2", spool_id: s.id, label: s.label, color_hex: "#112233", translucent: false, grams: 412, k: 0.025, k_noted: true }],
      figures: { temps: { nozzle: [218, 220], left: [218, 220], right: [41, null], bed: [60, 60], chamber: [38, null] }, layer: [120, 353], speed: "standard",
        end: new Date(Date.now() + 161 * 60_000).toISOString() }, start: new Date(Date.now() - 83 * 60_000).toISOString(), total_g: 412 };
    await own.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    const fits = async () => { // rien ne dépasse, ni ne passe sous les grammes
      assert.ok(await own.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      const g = await own.locator(".live-uses .num").boundingBox();
      for (const el of await own.locator(".live-uses .row-sub span").all()) {
        const k = await el.boundingBox();
        assert.ok(k.x + k.width <= g.x || k.y >= g.y + g.height, await el.innerText());
      }
    };
    try {
      await own.goto(`${BASE}/#/`);
      const line = own.locator(".live-figures");
      await line.first().waitFor();
      assert.match((await line.locator("span").allInnerTexts()).join("|"),
        /^Début (hier )?\d\d:\d\d\|Fin (demain )?vers \d\d:\d\d\|Reste ≈ 2 h 4[01]\|Buse 218\s°C\|Plateau 60\s°C\|Caisson 38\s°C$/);
      assert.match(await own.locator(".live-uses .num").innerText(), /^≈ 140 \/ 412\sg$/);
      assert.equal(await own.locator(".live-details").count(), 0); // l'accueil reste léger
      for (const width of [390, 320]) { await own.setViewportSize({ width, height: 844 }); await fits(); }
      const wide = await own.addStyleTag({ content: "* { letter-spacing: 0.08em; }" }); // police du système plus large
      await fits();
      await wide.evaluate((el) => el.remove());
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "reglages-accueil-320.png") });
      await own.evaluate(() => { location.hash = "#/impressions"; });
      await own.locator(".live-details").waitFor();
      assert.deepEqual((await own.locator(".live-details .stat").allInnerTexts()).map((t) => t.replace(/\s+/g, " ")), ["Temps d'impression 1 h 23", "Buse gauche 218 °C réglée : 220 °C",
        "Buse droite 41 °C", "Plateau 60 °C réglé : 60 °C", "Caisson 38 °C", "Couche 120 / 353", "Vitesse Standard"]);
      await fits();
      Object.assign(live, { figures: null, uses: [], start: null, total_g: null }); // autre marque : rien, et pas de vide
      await own.reload();
      await own.locator(".live-head").waitFor();
      assert.equal(await own.locator(".live-details, .live-figures").count(), 0);
    } finally { await own.close(); await api("DELETE", `api/spools/${s.id}`); }
  });

  step("(cr) carte « En ce moment » de l'accueil : ouvre Impressions, sauf sur un filament ou un bouton", async () => {
    if (!PICTURES) return; // bêta
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const use = (more) => ({ place: "AMS 1 · 2", spool_id: s.id, label: s.label, color_hex: "#112233", translucent: false, grams: 45, ...more });
    const live = { printer_id: 1, printer: "X2D", status: "printing", name: "Roulettes", progress: 12, active: null, short: [], trays: {}, spools: {}, humidity: {}, picture: null,
      camera: null, doubts: [{ key: "k", kind: "absente", place: "AMS HT 1" }], uses: [use(), use({ place: "AMS 1 · 3", spool_id: null, label: null, grams: 5 })] };
    let accepted = 0;
    await page.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    await page.route("**/api/prints/doubts/ok", (r) => { accepted++; live.doubts = []; return r.fulfill({ json: { ok: true } }); });
    const at = () => page.evaluate(() => location.hash);
    const middle = async (sel) => { // un vrai clic à cet endroit, quel que soit l'élément dessus
      const b = await page.locator(sel).first().boundingBox();
      await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
      await page.waitForTimeout(150);
    };
    try {
      for (const sel of [".live .bar", ".live-head strong", ".live-uses li:nth-child(2)", ".live h2"]) { // la bobine non notée n'a pas de fiche
        await open("/");
        await middle(sel);
        assert.equal(await at(), "#/impressions", sel);
      }
      // toute la ligne du filament ouvre sa fiche, pas seulement son nom
      for (const sel of [".live-uses li:nth-child(1) a", ".live-uses li:nth-child(1) .num"]) {
        await open("/");
        await middle(sel);
        assert.equal(await at(), `#/bobine/${s.id}`, sel);
      }
      await open("/");
      await page.addStyleTag({ content: ".live-warning a { max-width: 110px; letter-spacing: 2px } .live-warning > span { max-width: 130px }" }); // sur plusieurs lignes
      await middle(".live-warning a");
      assert.match(await at(), /^#\/parametres/);
      await open("/");
      await middle(".live-warning .btn");
      await page.locator(".live-warning").waitFor({ state: "detached" });
      assert.deepEqual([accepted, await at()], [1, "#/"]);
      await page.getByRole("link", { name: "En ce moment", exact: true }).focus(); // et au clavier
      await page.keyboard.press("Enter");
      await page.locator("h1", { hasText: "Impressions" }).waitFor();
      assert.equal(await page.locator(".live h2 a").count(), 0); // déjà sur la page : pas de lien
      Object.assign(live, { status: "idle", name: null, progress: null, uses: [], doubts: [{ key: "k", kind: "absente", place: "AMS HT 1" }] });
      await open("/"); // sans impression, rien à ouvrir
      await page.locator(".live h2", { hasText: "À vérifier" }).waitFor();
      assert.equal(await page.locator(".live h2 a").count(), 0);
    } finally {
      await page.unroute("**/api/prints/live");
      await page.unroute("**/api/prints/doubts/ok");
      await api("DELETE", `api/spools/${s.id}`);
    }
  });

  step("(cw) réglages gardés avec chaque impression : historique et fiche de la bobine", async () => {
    if (!TRACE) return; // bêta
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    await api("POST", "api/prints", { name: "Essai à 235", lines: [{ spool_id: s.id, grams: 12 }] });
    const own = await browser.newPage({ viewport: { width: 390, height: 844 }, locale: "fr-FR" });
    own.setDefaultTimeout(5000);
    const conditions = { nozzles: [{ side: "left", temp: 235, mm: 0.4 }, { side: "right", temp: 250, mm: 0.4 }], bed: 70, chamber: 38, chamber_set: false,
      speed: "sport", speed_pct: 124, layers: 353 };
    const settings = { k: null, noted: { k_factor: 0.025, flow_ratio: 0.98, nozzle_temp_c: 240 } };
    let known = true; // l'imprimante n'est pas là : ce qu'elle aurait donné
    for (const path of ["history*", `by-spool/${s.id}`]) await own.route(`**/api/prints/${path}`, async (r) => {
      const json = await (await r.fetch()).json();
      for (const p of json.prints.filter((x) => x.name === "Essai à 235")) {
        Object.assign(p, { start: known ? `${YEAR}-01-02T14:10:00` : null, minutes: known ? 160 : null, conditions: known ? conditions : null, settings: known ? settings : null });
        for (const l of p.lines || []) l.settings = known ? settings : null;
      }
      return r.fulfill({ json });
    });
    const text = async (el) => (await el.innerText()).replace(/\s+/g, " ");
    const fits = async () => assert.ok(await own.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    try {
      await own.goto(`${BASE}/#/impressions`);
      const row = own.locator(".print-history", { hasText: "Essai à 235" });
      await row.locator("summary").click();
      assert.deepEqual((await row.locator(".stat").allInnerTexts()).map((t) => t.replace(/\s+/g, " ")), [`Début 02.01.${YEAR} 14:10`, "Durée 2 h 40", "Buse gauche 235 °C 0.4 mm", "Buse droite 250 °C 0.4 mm",
        "Plateau 70 °C", "Caisson 38 °C mesuré", "Vitesse max Sport 124 %", "Couches 353"]);
      assert.match(await text(row), /Réglages notés : K 0.025 · Débit 0.98/);
      for (const width of [320, 390]) { await own.setViewportSize({ width, height: 844 }); await fits(); }
      if (SHOTS) await row.screenshot({ path: join(SHOTS, "reglages-historique-390.png") });
      const mounted = (await api("GET", "api/nozzles")).find((n) => n.mounted);
      const before = (await api("GET", `api/filaments/${petg.id}/settings`)).find((x) => x.nozzle_id === mounted.id);
      await row.getByRole("button", { name: "Reprendre ces réglages" }).click();
      const dialog = own.getByRole("dialog");
      assert.equal(await dialog.getByLabel("Température plateau").inputValue(), "70");
      assert.equal(await dialog.getByLabel("Facteur K").inputValue(), "0.025");
      assert.equal(await dialog.getByLabel("Température caisson").inputValue(), String(before?.own_values?.chamber_temp_c ?? ""));
      if (SHOTS) await own.screenshot({ path: join(SHOTS, "reglages-repris-390.png") });
      await dialog.locator("button[type=submit]").click();
      await own.getByText("Réglages enregistrés").waitFor();
      const after = (await api("GET", `api/filaments/${petg.id}/settings`)).find((x) => x.nozzle_id === mounted.id);
      assert.deepEqual([after.bed_temp_c, after.k_factor, after.flow_ratio], [70, 0.025, 0.98]);
      if (before?.own) await api("PUT", `api/filaments/${petg.id}/settings/${mounted.id}`, before.own_values);
      else await api("DELETE", `api/filaments/${petg.id}/settings/${mounted.id}`);
      await own.goto(`${BASE}/#/bobine/${s.id}`);
      const list = own.locator(".print-results");
      await list.getByText(/Voir les impressions/).click();
      assert.deepEqual((await list.locator(".live-figures span").allInnerTexts()).map((t) => t.replace(/\s/g, " ")),
        ["Buses 235 / 250 °C", "Plateau 70 °C", "Caisson 38 °C", "K 0.025", "Sport", "2 h 40"]);
      for (const width of [320, 390]) { await own.setViewportSize({ width, height: 844 }); await fits(); }
      if (SHOTS) await list.screenshot({ path: join(SHOTS, "reglages-fiche-390.png") });
      known = false; // impression d'avant : rien, et pas de vide
      await own.reload();
      await own.goto(`${BASE}/#/impressions`);
      await row.locator("summary").click();
      assert.equal(await row.locator(".stat").count(), 0);
      assert.doesNotMatch(await text(row), /Réglages notés/);
      assert.equal(await row.getByRole("button", { name: "Reprendre ces réglages" }).count(), 0);
    } finally { await own.close(); await api("DELETE", `api/spools/${s.id}`); }
  });

  step("(dk) photo de fin : à valider et dans l'historique, agrandie d'un toucher ; valeur K à noter", async () => {
    if (!END_PHOTO) return; // bêta
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const nozzle = (await api("GET", "api/nozzles")).find((n) => n.mounted);
    const before = (await api("GET", `api/filaments/${petg.id}/settings`)).find((x) => x.nozzle_id === nozzle?.id);
    const { id } = await api("POST", "api/prints", { name: "Couvercle", lines: [{ spool_id: s.id, grams: 4 }] });
    const conditions = { nozzles: [{ side: null, temp: 235, mm: 0.4 }], bed: 35, chamber: null, chamber_set: false, speed: "standard", speed_pct: 100, layers: null };
    const photo = `api/prints/${id}/photo?v=1`;
    let noted = null;
    const svg = { contentType: "image/svg+xml", body: '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540"><rect width="960" height="540" fill="#456"/><rect x="380" y="260" width="200" height="140" fill="#1e60d0"/></svg>' };
    await page.route("**/api/prints/history*", async (r) => {
      const json = await (await r.fetch()).json();
      for (const p of json.prints.filter((x) => x.id === id)) {
        Object.assign(p, { photo, conditions });
        p.lines[0].settings = noted && { k: null, noted: { k_factor: noted } };
      }
      return r.fulfill({ json });
    });
    await page.route("**/api/prints/*/photo*", (r) => r.fulfill(svg));
    await page.route(`**/api/prints/${id}/lines/*/k`, (r) => { noted = r.request().postDataJSON().k; return r.fulfill({ json: { ok: true } }); });
    const pending = { id: 902, name: "Support", printer: "X2D", status: "attente", ended_at: `${YEAR}-01-02T10:00:00`, completed: true, manual: false, auto: false, reason: null,
      can_undo: false, removed_g: 0, cost_cents: null, total_g: 5, picture: null, photo, lines: [{ id: 1, place: null, grams: 5, removed_g: 0, spool_id: null, label: null, color_hex: null }] };
    const fits = async () => assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    try {
      await open("/impressions");
      const row = page.locator(".print-history", { hasText: "Couvercle" });
      assert.equal(await row.locator(".print-thumb .print-picture").getAttribute("src"), photo); // pas d'image du modèle
      await row.locator("summary").click();
      const button = row.getByRole("button", { name: "Agrandir la photo de la pièce" });
      await button.scrollIntoViewIfNeeded();
      await page.waitForFunction(() => document.querySelector(".end-photo img").naturalWidth > 0);
      await fits();
      if (SHOTS) await page.screenshot({ path: join(SHOTS, "photo-fin-historique-390.png"), fullPage: true });
      await button.click();
      const box = await page.getByRole("dialog", { name: "Couvercle" }).locator("img").boundingBox();
      assert.ok(box.width > 300);
      await page.getByRole("button", { name: "Fermer" }).click();
      await row.getByRole("button", { name: /^Noter la valeur K/ }).click();
      const dialog = page.getByRole("dialog", { name: "Valeur K" });
      await dialog.getByLabel("Valeur K").fill("5");
      await dialog.getByRole("button", { name: "Enregistrer" }).click();
      await dialog.getByText("un nombre entre 0 et 2 attendu").waitFor();
      await dialog.getByLabel("Valeur K").fill("0,022");
      if (SHOTS) await page.screenshot({ path: join(SHOTS, "valeur-k-390.png") });
      await dialog.getByRole("button", { name: "Enregistrer" }).click();
      await dialog.waitFor({ state: "detached" });
      assert.equal(noted, 0.022);
      await row.locator("summary").click();
      await row.getByText("K 0.022").waitFor();
      assert.equal(await row.locator(".k-link").count(), 0);
      await page.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending: [pending], recent: [], several: false } }));
      await open("/");
      await page.locator(".print-block .end-photo img").waitFor();
      await fits();
      if (SHOTS) await page.screenshot({ path: join(SHOTS, "photo-fin-valider-390.png"), fullPage: true });
      if (DONE) { // déjà retirée : la photo aide à dire comment est la pièce
        await page.unroute("**/api/prints");
        const line = { ...pending.lines[0], removed_g: 5, spool_id: s.id, label: s.label, color_hex: "#112233", remaining_g: 700, ran_out: false };
        const done = { ...pending, status: "retiree", auto: true, removed_g: 5, can_undo: true, result: "reussie", lines: [line] };
        await page.route("**/api/prints", (r) => r.fulfill({ json: { watching: true, pending: [], recent: [done], several: false } }));
        await open("/");
        await page.locator(".print-done .end-photo img").waitFor();
        await fits();
        if (SHOTS) await page.screenshot({ path: join(SHOTS, "photo-fin-question-390.png"), fullPage: true });
      }
    } finally {
      for (const url of ["**/api/prints/history*", "**/api/prints/*/photo*", `**/api/prints/${id}/lines/*/k`, "**/api/prints"]) await page.unroute(url);
      await api("DELETE", `api/prints/${id}`);
      await api("DELETE", `api/spools/${s.id}`);
      assert.deepEqual((await api("GET", `api/filaments/${petg.id}/settings`)).find((x) => x.nozzle_id === nozzle?.id), before);
    }
  });

  step("(cu) image de la pièce dans l'historique et sur la fiche de la bobine", async () => {
    if (!PICTURES) return; // bêta
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    for (const name of ["Vase", "Crochet"]) await api("POST", "api/prints", { name, lines: [{ spool_id: s.id, grams: 4 }] });
    const add = async (r) => { // seul le vase a une image ; celle du crochet a disparu entre-temps
      const json = await (await r.fetch()).json();
      for (const p of json.prints) p.picture = ["Vase", "Crochet"].includes(p.name) ? `api/prints/${p.id}/picture?v=${p.name}` : null;
      return r.fulfill({ json });
    };
    await page.route("**/api/prints/history*", add);
    await page.route("**/api/prints/by-spool/*", add);
    await page.route("**/api/prints/*/picture*", (r) => (r.request().url().endsWith("Vase") ? r.fulfill({ contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="90" height="90"><circle cx="45" cy="45" r="30" fill="#1e60d0"/></svg>' }) : r.fulfill({ status: 404 })));
    try {
      await open("/impressions");
      const row = (name) => page.locator(".print-history", { hasText: name }).first();
      await row("Vase").locator(".print-thumb .print-picture").waitFor();
      assert.ok(await row("Vase").locator(".print-dots .swatch").isVisible()); // la couleur reste visible
      await row("Crochet").locator(".print-thumb .print-picture").waitFor({ state: "detached" });
      assert.ok(await row("Crochet").locator(".print-dots .swatch").isVisible());
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await open(`/bobine/${s.id}`);
      await page.getByText("Voir les impressions (2)").click();
      await page.locator(".print-results li", { hasText: "Vase" }).locator(".print-picture").waitFor();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    } finally {
      for (const u of ["**/api/prints/history*", "**/api/prints/by-spool/*", "**/api/prints/*/picture*"]) await page.unroute(u);
    }
  });

  step("(dg) Paramètres : règle des images, vider les images, durée de l'historique", async () => {
    if (!STORAGE) return; // bêta
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    await api("POST", "api/prints", { name: "Vase", lines: [{ spool_id: s.id, grams: 4 }] });
    const p = (await api("GET", "api/prints/history")).prints[0];
    const folder = join(dataDir, "data", "prints");
    mkdirSync(folder, { recursive: true });
    const file = join(folder, `${p.id}-${p.ended_at.replace(/\D/g, "")}.png`);
    writeFileSync(file, Buffer.alloc(2048));
    const total = (await api("GET", "api/prints/storage")).prints.count;
    await open("/parametres?ouvrir=historique-et-images");
    const card = page.locator("section.card.storage");
    await card.getByText("1 image", { exact: true }).waitFor();
    // sans rien à effacer : enregistré tout de suite, et le second choix apparaît
    await card.getByLabel("Les effacer").selectOption("bobines");
    await card.getByText("Les 10 dernières bobines finies gardent leurs images").waitFor(); // d'abord ce qui efface le moins
    await card.getByLabel("Bobines finies gardées").selectOption("5");
    await card.getByText("Les 5 dernières bobines finies gardent leurs images").waitFor();
    assert.equal((await api("GET", "api/prints/storage")).pictures, "bobines-5");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (SHOTS) await card.screenshot({ path: join(SHOTS, "historique-et-images-390.png") });
    // vider : refusé puis accepté
    const dialog = page.getByRole("dialog");
    await card.getByRole("button", { name: "Vider les images · 2.0 Ko" }).click();
    await dialog.getByRole("button", { name: "Annuler" }).click();
    assert.ok(existsSync(file));
    await card.getByRole("button", { name: "Vider les images · 2.0 Ko" }).click();
    await dialog.getByRole("button", { name: "Vider les images" }).click();
    await dialog.getByRole("button", { name: "Oui, vider les images" }).click();
    await card.getByText("0 images", { exact: true }).waitFor();
    assert.ok(!existsSync(file) && await card.getByRole("button", { name: "Vider les images" }).isDisabled());
    // durée de l'historique : prévenu, et l'ancien choix revient si on annule
    await page.route("**/api/prints/storage", async (r) => {
      const json = await (await r.fetch()).json();
      return r.fulfill({ json: { ...json, history_erases: { ...json.history_erases, 1: 3 } } });
    });
    try {
      await open("/");
      await open("/parametres?ouvrir=historique-et-images");
      await card.getByLabel("Garder", { exact: true }).selectOption("1");
      await dialog.getByText("Ce choix efface maintenant 3 impressions de l'historique").waitFor();
      await dialog.getByRole("button", { name: "Annuler" }).click();
      await card.getByText("Rien n'est effacé.").waitFor();
      assert.equal(await card.getByLabel("Garder", { exact: true }).inputValue(), "tout");
    } finally {
      await page.unroute("**/api/prints/storage");
    }
    const after = await api("PUT", "api/prints/storage", { pictures: "auto" });
    assert.deepEqual([after.history, after.prints.count], ["tout", total]);
    await api("DELETE", `api/spools/${s.id}`);
  });

  // ---------- contrôle qualité (0.7.31) : écrans allégés, mots simples ----------
  const raw = async (hash) => { // la page telle quelle, sans les parties ouvertes par open()
    await page.goto("about:blank");
    await page.goto(`${BASE}/#${hash}`);
  };
  if (QUALITY) step("(ea) fiche d'une bobine : restant à corriger replié, seulement ce qui est renseigné, « Modifier » mène au formulaire", async () => {
    const s = await api("POST", "api/spools", { filament_id: galaxy.id, purchase_date: `${YEAR}-12-01`, initial_net_g: 1000 });
    await raw(`/bobine/${s.id}`);
    const fix = page.locator(".fix-remaining");
    await fix.waitFor();
    assert.equal(await fix.evaluate((d) => d.open), false);
    await fix.locator("summary").click();
    await page.getByRole("tab", { name: "Grammes" }).click();
    await fix.locator("input").fill("700");
    await fix.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByText("700 g / 1 000 g").waitFor();
    assert.equal(await fix.evaluate((d) => d.open), true); // reste ouvert après l'enregistrement
    const info = page.locator("dl.info");
    assert.ok(!(await info.locator("dd").allInnerTexts()).some((t) => /^(—|inconnu|Non renseigné|Sans commande)$/.test(t.trim())));
    assert.equal(await info.getByText("Part des frais").count(), 0); // pas de frais : pas de ligne
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "bobine-allegee-390.png"), fullPage: true });
    await page.getByRole("button", { name: "Modifier la fiche" }).click();
    assert.equal(await page.locator("details.edit-card").evaluate((d) => d.open), true);
    // 0 g sans être finie : à vérifier, donc déjà ouvert
    await fix.locator("input").fill("0");
    await fix.getByRole("button", { name: "Enregistrer" }).click();
    await page.getByText("0 g / 1 000 g", { exact: true }).waitFor();
    await raw(`/bobine/${s.id}`);
    await fix.waitFor();
    assert.equal(await fix.evaluate((d) => d.open), true);
    await api("DELETE", `api/spools/${s.id}`);
  });

  if (QUALITY) step("(eb) rien d'enregistré : une phrase dit quoi faire, sans recherche ni filtres vides", async () => {
    for (const [path, urls, text] of [["/bobines", ["filaments/summary"], /Ajoutez la première/], ["/references", ["filaments"], /avec votre première bobine/], ["/clients", ["customers"], /Aucun client/]]) {
      for (const u of urls) await page.route(new RegExp(`/api/${u}(\\?.*)?$`), (r) => r.fulfill({ json: [] }));
      await raw(path);
      await page.locator("#main .empty-state, #main .empty").filter({ hasText: text }).first().waitFor();
      assert.equal(await page.locator(".pills:visible, .searchbar:visible").count(), 0, path);
      for (const u of urls) await page.unroute(new RegExp(`/api/${u}(\\?.*)?$`));
    }
  });

  if (QUALITY) step("(ec) commande : l'essentiel d'abord, le reste replié et rouvert sur une erreur, pas de frais à zéro", async () => {
    await raw("/commande/nouvelle");
    const more = page.locator(".more-details");
    await more.waitFor();
    assert.equal(await more.evaluate((d) => d.open), false);
    await more.locator("summary").click();
    await page.getByLabel(/^Taxes/).fill("abc");
    await more.locator(":scope > summary").click();
    await page.getByLabel(/^Frais de port/).fill("9");
    await page.getByRole("button", { name: "Créer la commande" }).click();
    await page.getByText(/Taxes\s?: nombre invalide/).waitFor();
    assert.equal(await more.evaluate((d) => d.open), true);
    await page.getByLabel(/^Taxes/).fill("");
    await page.getByLabel("Lien de la commande").fill("pas un lien"); // refusé par le module, pas par la page
    await more.locator(":scope > summary").click();
    await page.getByLabel(/^Frais de port/).press("Enter");
    await page.waitForFunction(() => document.querySelector(".more-details").open);
    await page.getByLabel("Lien de la commande").fill("");
    await page.getByLabel(/^Taxes/).press("Enter");
    await page.waitForFunction(() => /^#\/commande\/\d+$/.test(location.hash));
    await page.getByText("Frais de port").first().waitFor();
    assert.equal(await page.locator("#main td").filter({ hasText: /^(Douane|Taxes|Autres frais|Total des frais)/ }).count(), 0);
    await api("DELETE", `api/orders/${(await page.evaluate(() => location.hash)).split("/").pop()}`);
  });

  if (QUALITY) step("(ee) couleur différente : les deux couleurs, « Corriger » avec leurs codes, seule la pastille change", async () => {
    const all = await api("GET", "api/filaments"), old = all.find((f) => f.id === petg.id);
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const free = (await api("GET", "api/dashboard")).groups.flatMap((g) => g.slots).find((x) => !x.spool);
    await api("PUT", `api/spools/${s.id}/location`, { location: free.location });
    const doubt = { key: "k", kind: "couleur", code: free.location, place: free.label, seen_type: "PETG", seen_color: "#5B9BDC", noted_color: old.color_hex, chip: false,
      filament_id: petg.id, spool_id: s.id, label: s.label, recognised: null };
    const live = { printer_id: 1, printer: "X2D", status: "idle", name: null, progress: null, active: null, short: [], doubts: [doubt], trays: {}, uses: [], spools: {} };
    await page.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    let settled = null;
    await page.route("**/api/prints/doubts/ok", (r) => { settled = r.request().postDataJSON().key; return r.fulfill({ json: { ok: true } }); });
    try {
      await open("/");
      const warning = page.locator(".live-warning", { hasText: "couleur à vérifier" });
      assert.match((await warning.innerText()).replace(/\s+/g, " "), /Notée Imprimante C'est normal Corriger la couleur C'est une autre bobine$/);
      assert.equal(await warning.locator(".swatch").count(), 2);
      if (SHOTS) await page.locator(".live").screenshot({ path: join(SHOTS, "couleur-a-verifier-390.png") });
      await warning.getByRole("button", { name: "Corriger la couleur" }).click();
      const dlg = page.getByRole("dialog", { name: "Corriger la couleur" });
      await dlg.getByText(old.color_hex.toUpperCase()).waitFor();
      await dlg.getByText("#5B9BDC").waitFor();
      await dlg.getByText(/approximative/).waitFor();
      if (SHOTS) { await page.waitForTimeout(400); await page.screenshot({ path: join(SHOTS, "corriger-couleur-390.png") }); }
      // une autre bobine : la fenêtre « Changer » de la place
      await dlg.getByRole("button", { name: "Annuler" }).click();
      await warning.getByRole("button", { name: "C'est une autre bobine" }).click();
      await page.getByRole("dialog", { name: `Changer : ${free.label}` }).getByRole("button", { name: "Fermer" }).click();
      assert.equal((await api("GET", `api/filaments/${petg.id}`)).color_hex, old.color_hex); // rien n'a changé sans valider
      await warning.getByRole("button", { name: "Corriger la couleur" }).click();
      live.doubts = [];
      await dlg.getByRole("button", { name: "Prendre la couleur de l'imprimante" }).click();
      await page.getByText("Couleur corrigée").waitFor();
      assert.equal(settled, "k"); // l'impression en cours ne le retiendra plus
      await warning.waitFor({ state: "detached" });
      const now = await api("GET", `api/filaments/${petg.id}`);
      assert.deepEqual([now.color_hex, now.color_name, now.model], ["#5B9BDC", old.color_name, old.model]);
      await page.locator(`.slot-wrap[data-place="${free.location}"]`).waitFor();
    } finally { await page.unroute("**/api/prints/live"); await page.unroute("**/api/prints/doubts/ok"); }
    await api("PUT", `api/filaments/${petg.id}/color`, { color_hex: old.color_hex });
    await api("DELETE", `api/spools/${s.id}`);
  });

  if (STORE_DOUBT) step("(ef) place vue vide : « Ranger la bobine » demande où, libère la place ; déjà déplacée, elle ne bouge pas", async () => {
    const s = await api("POST", "api/spools", { filament_id: petg.id, purchase_date: `${YEAR}-02-01` });
    const slots = (await api("GET", "api/dashboard")).groups.flatMap((g) => g.slots).filter((x) => !x.spool);
    const [free, other] = slots;
    const { id: shelfId } = await api("POST", "api/storage-locations", { name: "Étagère test" });
    const shelf = (await api("GET", "api/locations")).find((l) => l.label === "Étagère test");
    await api("PUT", `api/spools/${s.id}/location`, { location: free.location });
    const doubt = { key: "k", kind: "vide", code: free.location, place: free.label, spool_id: s.id, label: s.label };
    const live = { printer_id: 1, printer: "X2D", status: "idle", name: null, progress: null, active: null, short: [], doubts: [doubt], trays: {}, uses: [], spools: {} };
    await page.route("**/api/prints/live", (r) => r.fulfill({ json: [live] }));
    const where = async () => (await api("GET", `api/spools/${s.id}`)).location;
    try {
      await open("/");
      const warning = page.locator(".live-warning", { hasText: "voit la place vide" }), store = warning.getByRole("button", { name: "Ranger la bobine" });
      await store.waitFor();
      assert.deepEqual(await warning.getByRole("button").allInnerTexts(), ["Ranger la bobine", "C'est normal"]);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      const text = await warning.locator("> span").first().boundingBox();
      assert.ok(text.width > 200, `phrase écrasée : ${text.width}`);
      if (SHOTS) {
        const size = page.viewportSize();
        await page.locator(".live").screenshot({ path: join(SHOTS, "ranger-alerte-390.png") });
        await page.setViewportSize({ width: 1280, height: 800 });
        await page.locator(".live").screenshot({ path: join(SHOTS, "ranger-alerte-pc.png") });
        await page.setViewportSize(size);
      }
      // fermée sans répondre : rien ne change
      await store.click();
      const ask = page.getByRole("dialog", { name: `Où ranger ${s.label} ?` });
      await ask.getByRole("button", { name: "Fermer" }).click();
      assert.equal(await where(), free.location);
      await page.waitForFunction(() => document.activeElement?.textContent === "Ranger la bobine", null, { timeout: 3000 }); // au clavier, on reste au même endroit
      // déplacée entre-temps sur un autre appareil : elle reste où elle est
      await api("PUT", `api/spools/${s.id}/location`, { location: other.location });
      await store.click();
      await page.getByText(`${s.label} n'est plus dans ${free.label}`).waitFor();
      assert.equal(await page.locator("dialog[open]").count(), 0);
      assert.equal(await where(), other.location);
      await api("PUT", `api/spools/${s.id}/location`, { location: free.location });
      await store.click();
      live.doubts = [];
      await ask.getByRole("button", { name: shelf.label, exact: true }).click();
      await page.getByText(`${free.label} libéré : bobine rangée (${shelf.label})`).waitFor();
      await warning.waitFor({ state: "detached" });
      assert.equal(await where(), shelf.code);
      await page.locator(`button.slot.empty[data-place="${free.location}"], [data-place="${free.location}"] button.slot.empty, .slot.empty[data-place="${free.location}"]`).first().waitFor();
    } finally { await page.unroute("**/api/prints/live"); }
    await api("DELETE", `api/spools/${s.id}`);
    await api("DELETE", `api/storage-locations/${shelfId}`);
  });

  if (QUALITY) step("(ed) mêmes mots partout ; raccourcis de l'accueil tous pareils ; explications repliées en Comptabilité", async () => {
    for (const path of ["/", "/bobines", "/references", `/reference/${galaxy.id}`, "/reference/nouvelle", "/bobine/nouvelle", "/impressions", "/commandes", "/clients", "/buses", "/gamme", "/compta", "/parametres"]) {
      await raw(path);
      await page.locator("#main h1").first().waitFor();
      await page.waitForLoadState("networkidle");
      assert.doesNotMatch(await page.locator("#main").innerText(), /référence|gamme/i, path);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), path);
    }
    await raw("/compta");
    await page.locator(".explain").first().waitFor();
    assert.ok(!(await page.locator(".explain").evaluateAll((all) => all.some((d) => d.open))));
    await raw("/");
    await page.locator(".quick").first().waitFor();
    const looks = await page.locator(".quick").evaluateAll((all) => all.map((e) => { const c = getComputedStyle(e); return [c.backgroundColor, c.padding, c.margin, Math.round(e.getBoundingClientRect().top)].join(); }));
    assert.equal(new Set(looks).size, 1, looks.join(" | "));
  });

  if (PICK_FILTERS) step("(eg) « Mettre une bobine » : les filtres se réduisent entre eux, le modèle suit la marque", async () => {
    const mat = await api("POST", "api/materials", { name: "PETG-Filtre" });
    const made = [];
    for (const [b, model, color_name] of [[brand, "Mat", "Filtre rouge"], [brand, "Brillant", "Filtre vert"], [poly, "Autre", "Filtre bleu"]]) {
      const f = await api("POST", "api/filaments", { brand_id: b.id, model, material_id: mat.id, color_name });
      made.push(await api("POST", "api/spools", { filament_id: f.id, purchase_date: `${YEAR}-01-01` }));
    }
    await api("POST", `api/spools/${made[0].id}/remaining`, { mode: "net", value: 400 });
    await open("/");
    await page.locator("button.slot.empty").first().click();
    const sheet = page.locator("dialog");
    const group = (name) => sheet.getByRole("group", { name, exact: true });
    const chips = async (name) => (await group(name).locator(".facet-chip:visible").allInnerTexts()).map((t) => t.trim());
    const pick = (name, chip) => group(name).getByRole("button", { name: chip, exact: true }).click();
    await group("Marque").waitFor();
    assert.equal(await sheet.locator(".facet-label:visible").first().innerText(), "État");
    assert.deepEqual(await chips("État"), ["Toutes", "Entamées", "Neuves"]);
    assert.equal(await group("Modèle").count(), 0); // pas de marque choisie
    await pick("Matière", "PETG-Filtre");
    assert.deepEqual(await chips("Couleur"), ["Filtre bleu", "Filtre rouge", "Filtre vert"]);
    await pick("Marque", brand.name);
    assert.deepEqual(await chips("Modèle"), ["Brillant", "Mat"]);
    assert.deepEqual(await chips("Couleur"), ["Filtre rouge", "Filtre vert"]);
    await pick("État", "Entamées");
    assert.deepEqual(await chips("Modèle"), ["Mat"]);
    assert.equal(await sheet.locator(".pick-row").count(), 1);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "choix-bobine-filtres.png") });
    await pick("État", "Toutes");
    await pick("Modèle", "Brillant");
    assert.deepEqual(await chips("Couleur"), ["Filtre vert"]);
    await pick("Marque", brand.name); // marque enlevée : son modèle aussi
    assert.equal(await group("Modèle").count(), 0);
    assert.equal(await sheet.locator(".pick-row").count(), 3);
    await sheet.getByRole("button", { name: "Fermer" }).click();
    for (const s of made) await api("DELETE", `api/spools/${s.id}`);
  });

  step("(o) retirer l'AMS 2 et les supports externes : disparaissent du tableau de bord", async () => {
    await open("/");
    await page.locator("h2", { hasText: "AMS 2" }).waitFor();
    if (SHOTS) await page.screenshot({ path: join(SHOTS, "tableau-de-bord-390.png"), fullPage: true });
    await open("/parametres");
    const card = page.locator("section.card", { has: page.locator("h2", { hasText: "Mon installation" }) });
    await card.locator("li", { hasText: "AMS 2" }).getByRole("button", { name: "Retirer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Retirer" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Oui, retirer" }).click(); // double confirmation
    await page.getByText("AMS retiré").waitFor();
    await card.locator("li", { hasText: "Mon imprimante" }).first().getByRole("button", { name: "Modifier" }).click();
    await page.getByRole("dialog").getByLabel("Bobines posées sur l'imprimante").selectOption("0");
    await page.getByRole("dialog").locator("button[type=submit]").click();
    await page.getByText("Imprimante enregistrée").waitFor();
    await open("/");
    await page.locator("h2", { hasText: "AMS 1" }).waitFor();
    assert.equal(await page.locator("h2", { hasText: "AMS 2" }).count(), 0);
    assert.equal(await page.locator("h2", { hasText: /Supports externes|Sur l'imprimante/ }).count(), 0);
  });

  // ONLY="(cc),(cd)" : seulement ces parcours, pour chercher un défaut
  const only = (process.env.ONLY || "").split(",").filter(Boolean);
  for (const [name, fn] of steps.filter(([n]) => !only.length || only.some((o) => n.startsWith(o)))) {
    try {
      await fn();
      console.log(`ok   ${name}`);
    } catch (e) {
      failed++;
      console.log(`FAIL ${name}\n     ${String(e.message).split("\n").slice(0, 6).join("\n     ")}`);
    }
  }
  if (pageErrors.length) {
    failed++;
    console.log(`FAIL erreurs JavaScript : ${pageErrors.join(" | ")}`);
  }
} finally {
  await browser?.close();
  server.kill();
  rmSync(dataDir, { recursive: true, force: true });
}
console.log(failed ? `${failed} échec(s)` : `${steps.length} parcours OK`);
process.exit(failed ? 1 : 0);
