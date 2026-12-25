// Refait les captures d'écran du README (docs/images) avec des données d'exemple, sur une base vide.
// Usage : node scripts/captures.mjs   (CHROME = navigateur, PYTHON = interpréteur si pas de .venv, OUT = autre dossier)
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = process.env.OUT || join(ROOT, "docs/images");
const PY = process.env.PYTHON || join(ROOT, ".venv/bin/python");
const CHROME = process.env.CHROME || ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"].find((p) => existsSync(p));
const TZ = "Europe/Zurich";
process.env.TZ = TZ;
const PHONE = { width: 390, height: 844 };
const NOW = new Date();
NOW.setHours(14, 32, 0, 0);
const day = (n, time = "10:00") => { // il y a n jours, à l'heure locale
  const d = new Date(NOW);
  d.setDate(d.getDate() - n);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}T${time}:00`;
};

const WORDS = {
  fr: { black: "Noir", white: "Blanc", brick: "Rouge brique", blue: "Bleu", forest: "Vert forêt", orange: "Orange", yellow: "Jaune", grey: "Gris",
    shelf: "Étagère", glue: "Appliquer de la colle", adhesion: "Pièce à faible adhérence", jam: "Se coince dans l'AMS",
    good: "Fiable, idéal pour les pièces visibles.", bad: "Se décolle du plateau.", steel: "Acier trempé", planter: "Cache-pot spirale", stand: "Support de casque",
    box: "Boîte à vis", hook: "Crochet mural", cube: "Cube de calibration", note: "Très belle finition, à refaire en mat." },
  en: { black: "Black", white: "White", brick: "Brick red", blue: "Blue", forest: "Forest green", orange: "Orange", yellow: "Yellow", grey: "Grey",
    shelf: "Shelf", glue: "Apply glue", adhesion: "Low bed adhesion", jam: "Jams in the AMS",
    good: "Reliable, great for visible parts.", bad: "Lifts off the plate.", steel: "Hardened steel", planter: "Spiral planter", stand: "Headphone stand",
    box: "Screw box", hook: "Wall hook", cube: "Calibration cube", note: "Very nice finish, try it in matte." },
};

// Pièces d'exemple, dessinées ici : image du modèle de chaque impression
const PARTS = {
  planter: (c, d) => `<path d="M62 70h132l-20 128H82z" fill="${c}"/><clipPath id="p"><path d="M62 70h132l-20 128H82z"/></clipPath><g clip-path="url(#p)">${[0, 1, 2, 3, 4, 5].map((i) => `<path d="M${66 + i * 22} 70q26 60 ${2 - i * 2} 128" stroke="${d}" stroke-width="5" fill="none"/>`).join("")}</g><ellipse cx="128" cy="70" rx="66" ry="16" fill="${d}"/>`,
  stand: (c, d) => `<ellipse cx="128" cy="204" rx="66" ry="17" fill="${d}"/><ellipse cx="128" cy="197" rx="66" ry="17" fill="${c}"/><rect x="117" y="74" width="22" height="124" rx="6" fill="${d}"/><path d="M66 80q62-54 124 0l-10 14q-52-38-104 0z" fill="${c}"/>`,
  box: (c, d) => `<path d="M40 100l88-42 88 42-88 42z" fill="${d}"/><path d="M56 101l72-34 72 34-72 34z" fill="#0004"/><path d="M40 100v58l88 44v-60z" fill="${c}"/><path d="M216 100v58l-88 44v-60z" fill="${d}"/>`,
  hook: (c, d) => `<rect x="84" y="44" width="46" height="150" rx="10" fill="${c}"/><path d="M128 150h26q22 0 22-24v-14h24v18q0 44-44 44h-28z" fill="${d}"/><circle cx="107" cy="68" r="8" fill="#0005"/><circle cx="107" cy="168" r="8" fill="#0005"/>`,
  cube: (c, d) => `<path d="M128 48l76 38-76 38-76-38z" fill="#fff8"/><path d="M128 48l76 38-76 38-76-38z" fill="${c}" opacity=".7"/><path d="M52 86v82l76 40v-84z" fill="${c}"/><path d="M204 86v82l-76 40v-84z" fill="${d}"/>`,
};
const part = (name, c, d) => `<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">${PARTS[name](c, d)}</svg>`;

/** Serveur sur une base vide, rempli avec l'exemple ; rend de quoi le lire et l'arrêter. */
async function start(browser, w, port) {
  const dir = mkdtempSync(join(tmpdir(), "filotheque-captures-"));
  const data = join(dir, "data"), base = `http://127.0.0.1:${port}`;
  mkdirSync(join(dir, "share"));
  const server = spawn(PY, ["-m", "uvicorn", "app.main:app", "--port", String(port), "--log-level", "warning"],
    { cwd: join(ROOT, "filament_manager"), env: { ...process.env, DATA_DIR: data, SHARE_DIR: join(dir, "share") }, stdio: "inherit" });
  let broken = null;
  const ended = new Promise((done) => { server.once("exit", done); server.once("error", (e) => { broken = e; done(); }); });
  const stop = async () => { server.kill(); await ended; rmSync(dir, { recursive: true, force: true }); };
  const api = async (method, path, body) => {
    const r = await fetch(`${base}/api/${path}`, { method, headers: { "content-type": "application/json" }, body: body && JSON.stringify(body) });
    const out = await r.json();
    if (!r.ok) throw new Error(`${method} ${path} : ${r.status} ${JSON.stringify(out)}`);
    return out;
  };
  try {
    for (let i = 0; ; i++) {
      try { if ((await fetch(`${base}/api/health`)).ok) break; } catch { /* pas encore prêt */ }
      if (broken) throw broken;
      if (i > 100) throw new Error("serveur injoignable");
      await new Promise((r) => setTimeout(r, 100));
    }
    const ids = await fill(api, w);
    await dress(browser, data, ids);
    return { base, ids, stop };
  } catch (e) { await stop(); throw e; }
}

async function fill(api, w) {
  const add = (path, body) => api("POST", path, body);
  const material = Object.fromEntries((await api("GET", "materials")).map((m) => [m.name, m.id]));
  const type = (await api("GET", "nozzle-types")).find((t) => t.name === "Acier trempé");
  await api("PUT", `nozzle-types/${type.id}`, { name: w.steel });
  const nozzle = await add("nozzles", { brand: "Bambu Lab", type_id: type.id, diameter_mm: 0.4 });
  await add(`nozzles/${nozzle.id}/mount`);
  await api("PUT", "printers/1", { name: "Bambu Lab P1S" });
  const shelf = await add("storage-locations", { name: w.shelf });
  const brand = {};
  for (const [name, tare] of [["Bambu Lab", 250], ["Polymaker", 140], ["Prusament", 186], ["eSun", 224]]) {
    brand[name] = (await add("brands", { name, default_tare_g: tare })).id;
  }
  const warning = {};
  for (const k of ["glue", "adhesion", "jam"]) warning[k] = (await add("warnings", { name: w[k] })).id;

  const f = {};
  const filament = async (key, b, model, mat, color, hex, settings) => {
    f[key] = await add("filaments", { brand_id: brand[b], model, material_id: material[mat], color_name: color, color_hex: hex });
    if (settings) {
      const [nozzle_temp_c, bed_temp_c, k_factor, flow_ratio, max_volumetric_mm3_s] = settings;
      await api("PUT", `filaments/${f[key].id}/settings/${nozzle.id}`, { nozzle_temp_c, bed_temp_c, k_factor, flow_ratio, max_volumetric_mm3_s });
    }
  };
  await filament("black", "Bambu Lab", "PLA Basic", "PLA", w.black, "#161616", [220, 55, 0.02, 0.98, 21]);
  await filament("white", "Bambu Lab", "PLA Basic", "PLA", w.white, "#F4F4EF", [220, 55, 0.02, 0.98, 21]);
  await filament("brick", "Bambu Lab", "PLA Matte", "PLA", w.brick, "#B23A2A", [220, 60, 0.022, 0.97, 18]);
  await filament("forest", "Polymaker", "PolyTerra", "PLA", w.forest, "#2E6B3A", [215, 55, 0.024, 0.98, 16]);
  await filament("blue", "Bambu Lab", "PETG HF", "PETG", w.blue, "#1F5FB0", [250, 70, 0.03, 0.95, 18]);
  await filament("galaxy", "Prusament", "PLA", "PLA", "Galaxy Black", "#22232C", [215, 60, 0.021, 0.99, 15]);
  await filament("orange", "Prusament", "PETG", "PETG", w.orange, "#E8701A", [250, 85, 0.031, 0.96, 12]);
  await filament("yellow", "eSun", "PLA+", "PLA", w.yellow, "#F2C21B", [220, 60, 0.023, 0.97, 14]);
  await filament("grey", "eSun", "ASA", "ASA", w.grey, "#7C7F86", [260, 95, 0.035, 0.94, 12]);
  await api("PUT", `filaments/${f.black.id}/spec`, { nozzle_min_c: 190, nozzle_max_c: 230, bed_min_c: 35, bed_max_c: 60, dry_temp_c: 55, dry_hours: 8 });
  await api("PUT", `filaments/${f.orange.id}/warnings`, { ids: [warning.glue, warning.adhesion] });
  await api("PUT", `filaments/${f.blue.id}/warnings`, { ids: [warning.glue] });
  await api("PUT", `filaments/${f.black.id}/review`, { rating: 9, review: w.good });
  await api("PUT", `filaments/${f.forest.id}/review`, { rating: 8 });
  await api("PUT", `filaments/${f.yellow.id}/review`, { rating: 5, usage_status: "plus_livrable" });
  await api("PUT", `filaments/${f.grey.id}/review`, { rating: 3, review: w.bad, usage_status: "bloquee" });

  const supplier = {};
  for (const name of ["Bambu Lab", "3DJake"]) supplier[name] = (await add("suppliers", { name })).id;
  const order = async (who, ago, number, shipping, parcels) => (await add("orders", { supplier_id: supplier[who], order_date: day(ago).slice(0, 10),
    order_number: number, shipping_cents: shipping, parcels })).id;
  const first = await order("Bambu Lab", 150, "BL-10482", 990), second = await order("3DJake", 80, "3DJ-20771", 790);
  const coming = await order("Bambu Lab", 3, "BL-11930", 590, [{ carrier: "DHL", tracking_number: "00340434" }]);
  const s = {};
  const spool = async (key, name, order_id, price_cents, location, left) => {
    s[key] = (await add("spools", { filament_id: f[name].id, order_id, price_cents, support: "marque", location })).id;
    if (left) await add(`spools/${s[key]}/remaining`, { mode: "net", value: left, at: day(60) });
  };
  // restant avant les impressions de l'exemple
  await spool("black", "black", first, 2199, "AMS1-1", 595);
  await spool("white", "white", first, 2199, "AMS1-2", 728);
  await spool("brick", "brick", first, 2399, "AMS1-3", 302);
  await spool("forest", "forest", second, 2090, "AMS1-4", 640);
  await spool("blue", "blue", first, 2499, "AMS2-1", 866);
  await spool("galaxy", "galaxy", second, 2999, "AMS2-3", 880);
  await spool("orange", "orange", second, 2999, "AMS2-4", 170);
  await spool("yellow", "yellow", second, 1890, "STOCK", 450);
  await spool("n1", "black", first, 2199, "STOCK");
  await spool("n2", "black", first, 2199, `STO-${shelf.id}`);
  await spool("n3", "white", first, 2199, "STOCK");
  await spool("n4", "brick", first, 2399, `STO-${shelf.id}`);
  await spool("n5", "forest", second, 2090, "STOCK");
  await spool("n6", "orange", second, 2999, "STOCK");
  await spool("n7", "grey", second, 2290, `STO-${shelf.id}`);
  await spool("c1", "blue", coming, 2499, "COMMANDE");
  await spool("c2", "blue", coming, 2499, "COMMANDE");
  await add("stock-alerts", { material_id: material.PETG, unit: "neuves", threshold: 2 });

  // [pièce, bobines et grammes, résultat, il y a n jours, heure, note]
  const prints = [["box", [["blue", 86]], "reussie", 41, "17:20"], ["hook", [["brick", 48]], "ratee", 33, "11:05"], ["hook", [["brick", 114]], "reussie", 32, "19:40", null, 8],
    ["planter", [["forest", 120]], "reussie", 24, "16:10", null, 8], ["stand", [["black", 180]], "reussie", 12, "21:15"], ["box", [["orange", 90]], "defauts", 9, "18:30", null, 6],
    ["cube", [["white", 14]], "test", 6, "09:25"], ["hook", [["black", 23]], "ratee", 3, "20:05"], ["stand", [["black", 72], ["white", 74]], "reussie", 1, "18:45", w.note, 9]];
  const made = [];
  for (const [name, lines, result, ago, time, note = null, score = null] of prints) {
    const { id } = await add("prints", { name: w[name], printer_id: 1, result, lines: lines.map(([k, grams]) => ({ spool_id: s[k], grams })) });
    if (note || score) await api("PUT", `prints/${id}/note`, { note, score });
    made.push({ id, part: name, color: f[lines[0][0]].color_hex, at: day(ago, time) });
  }
  return { f, s, made };
}

/** Impressions comme si elles avaient été suivies : dates, que l'API ne laisse pas choisir, et image de chaque pièce. */
async function dress(browser, data, { made }) {
  execFileSync(PY, ["-c", `
import glob, json, sqlite3, sys
db = sqlite3.connect(next(p for p in glob.glob(sys.argv[1] + "/*.db")))
for p in json.loads(sys.argv[2]):
    db.execute("UPDATE prints SET ended_at = ?, manual = 0 WHERE id = ?", (p["at"], p["id"]))
    db.execute("UPDATE remaining_events SET at = ? WHERE id IN (SELECT event_id FROM print_lines WHERE print_id = ?)", (p["at"], p["id"]))
db.commit()`, data, JSON.stringify(made)]);
  mkdirSync(join(data, "prints"), { recursive: true });
  const page = await browser.newPage({ viewport: { width: 256, height: 256 } });
  for (const p of made) {
    await page.setContent(`<style>body{margin:0}</style>${part(p.part, p.color, `color-mix(in srgb, ${p.color} 72%, #777)`)}`);
    await page.screenshot({ path: join(data, "prints", `${p.id}-${p.at.replace(/\D/g, "")}.png`), omitBackground: true });
  }
  await page.close();
}

/** Page ouverte sur l'exemple, avec une impression en cours comme la donne une Bambu Lab suivie dans Home Assistant. */
async function open(browser, { base, ids }, w, lang, hash, { viewport = PHONE, mode = "light", ready = "h1", live = true } = {}) {
  const page = await browser.newPage({ viewport, deviceScaleFactor: 2, locale: lang === "fr" ? "fr-CH" : "en-GB", timezoneId: TZ, reducedMotion: "reduce" });
  await page.clock.setFixedTime(NOW);
  await page.addInitScript(([l, m]) => {
    localStorage.setItem("filotheque-langue", l);
    localStorage.setItem("filotheque-apparence", JSON.stringify({ accent: "violet", mode: m }));
  }, [lang, mode]);
  const at = (minutes) => new Date(NOW.getTime() + minutes * 60_000).toISOString();
  const forest = ids.f.forest;
  const now = { printer_id: 1, printer: "Bambu Lab P1S", status: "printing", name: w.planter, progress: 62, active: "AMS1-4", short: [], doubts: [], trays: {}, spools: {},
    humidity: { "AMS1-1": 18, "AMS2-1": 24 }, picture: "api/prints/live/1/picture?v=1", camera: null, start: at(-134), total_g: 120,
    uses: [{ place: "AMS 1 · 4", spool_id: ids.s.forest, label: forest.label, color_hex: forest.color_hex, translucent: false, grams: 120, k: 0.024 }],
    figures: { temps: { nozzle: [215, 215], bed: [55, 55] }, layer: [186, 300], speed: "standard", end: at(82) } };
  await page.route("**/api/prints/live", (r) => r.fulfill({ json: live ? [now] : [] }));
  await page.route("**/api/prints/live/1/picture*", (r) => r.fulfill({ contentType: "image/svg+xml", body: part("planter", forest.color_hex, "#1f4d2a") }));
  await page.goto(`${base}/#${hash}`);
  await page.locator(ready).first().waitFor();
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.fonts.ready);
  return page;
}

const scrollTo = (page, selector, above = 12) => page.locator(selector).first().evaluate((el, gap) => scrollTo(0, el.getBoundingClientRect().top + scrollY - gap), above);

/** Présentation : captures dans des téléphones. `phones` : [fichier, x, y], largeur 390. */
async function compose(browser, file, size, phones, extra = "", scale = 1) {
  const page = await browser.newPage({ viewport: size, deviceScaleFactor: scale });
  const src = (f) => `data:image/png;base64,${readFileSync(join(OUT, f)).toString("base64")}`;
  await page.setContent(`<style>body{margin:0;background:#f4f4fb;font-family:Inter,sans-serif;color:#15151f;overflow:hidden}
    .phone{position:absolute;box-sizing:content-box;border:8px solid #1b1b28;border-radius:48px;overflow:hidden;box-shadow:0 18px 44px #2a2a5a2b}
    .phone img{display:block;width:100%}</style>
    ${phones.map(([f, x, y, width = 362]) => `<div class="phone" style="left:${x}px;top:${y}px;width:${width}px;border-radius:${Math.round(width / 8)}px"><img src="${src(f)}"></div>`).join("")}${extra}`);
  await page.evaluate(() => Promise.all([...document.images].map((i) => i.decode())));
  await page.screenshot({ path: join(OUT, file) });
  await page.close();
}

async function capture(browser, lang, port) {
  const w = WORDS[lang], end = lang === "fr" ? ".png" : "-en.png";
  const app = await start(browser, w, port);
  const shot = async (name, hash, options = {}, act = async () => {}) => {
    const page = await open(browser, app, w, lang, hash, options);
    await act(page);
    await page.waitForTimeout(400);
    await page.screenshot({ path: join(OUT, name + end) });
    await page.close();
  };
  const quick = (n) => (page) => page.locator(".slot-quick").nth(n).click();
  try {
    const { s, f } = app.ids;
    await shot("accueil", "/", { ready: ".live-block" });
    await shot("fenetre-rapide", "/", { ready: ".slot-quick" }, quick(0));
    await shot("fiche-bobine", `/bobine/${s.black}`, { ready: ".spool-head h1" });
    await shot("impressions", "/impressions", { live: false, ready: ".print-picture" }, (page) => scrollTo(page, ".print-picture", 330));
    await shot("bobines", "/bobines", { ready: "details.group-brand" }, async (page) => {
      await page.locator("details.group-brand > summary").first().click();
    });
    await shot("compta", "/compta", { ready: ".chart-card" });
    await shot("pc-accueil", "/", { viewport: { width: 1366, height: 860 }, ready: ".live-block" });
    if (lang === "fr") {
      await shot("ams", "/", { ready: ".slot-quick" }, (page) => scrollTo(page, ".slot-group"));
      await shot("mettre-bobine", "/", { ready: ".slot.empty" }, async (page) => {
        await page.locator('button.slot.empty[data-place="AMS2-2"]').click();
        await page.getByRole("dialog").getByRole("button", { name: "PLA", exact: true }).click();
      });
      await shot("rappel", "/", { ready: ".slot-quick" }, async (page) => {
        await page.locator('[data-place="AMS2-4"] button.warn-btn, [data-place="AMS2-4"] [class*=warn]').first().click();
      });
      await shot("filaments", "/references");
      await shot("avis", `/reference/${f.black.id}`, { ready: ".spool-head h1" }, (page) => scrollTo(page, 'section:has(> h2:text-is("Mon avis"))'));
      await shot("sombre", "/", { mode: "dark", ready: ".live-block" });
    }
  } finally { await app.stop(); }
  await compose(browser, `apercu${end}`, { width: 1408, height: 915 }, [[`accueil${end}`, 80, 60], [`fenetre-rapide${end}`, 515, 30], [`fiche-bobine${end}`, 950, 60]], "", 2);
}

const browser = await chromium.launch({ executablePath: CHROME, headless: true });
try {
  mkdirSync(OUT, { recursive: true });
  const port = 8765 + Math.floor(Math.random() * 1000);
  await capture(browser, "fr", port);
  await capture(browser, "en", port + 1);
  const logo = readFileSync(join(ROOT, "docs/images/logo.png")).toString("base64");
  await compose(browser, "social-preview.png", { width: 1280, height: 640 }, [["accueil.png", 660, 60, 256], ["fenetre-rapide.png", 960, 110, 256]],
    `<div style="position:absolute;left:64px;top:140px"><img src="data:image/png;base64,${logo}" width="110" height="110" alt="">
     <div style="font-size:80px;font-weight:800;letter-spacing:-3px;margin-top:20px">Filothèque</div>
     <div style="font-size:29px;line-height:38px;color:#5b5b70;margin-top:14px">Gestionnaire de bobines<br>de filament pour Home Assistant</div>
     <div style="display:inline-block;margin-top:32px;padding:11px 22px;border-radius:24px;background:#eae8ff;color:#5b4ff5;font-size:20px;font-weight:700">Stock · AMS · Réglages</div></div>`);
} finally { await browser.close(); }
