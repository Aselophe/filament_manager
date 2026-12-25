// Suivi des impressions (bêta) : poids exact retiré, lignes à valider, textes anglais.
import test from "node:test";
import assert from "node:assert/strict";
import { exactGrams } from "../../filament_manager_beta/app/static/js/minus.js";
import { isPlain, notes, unassigned } from "../../filament_manager_beta/app/static/js/print-card.js";
import { takenText, toCheck } from "../../filament_manager_beta/app/static/js/print-done.js";
import { changedGrams } from "../../filament_manager_beta/app/static/js/print-fix.js";
import { linesToApply } from "../../filament_manager_beta/app/static/js/print-lines.js";
import * as live from "../../filament_manager_beta/app/static/js/print-live.js";
import * as trace from "../../filament_manager_beta/app/static/js/print-trace.js";
import { costText, otherResults, shareText } from "../../filament_manager_beta/app/static/js/print-results.js";
import { SERIES, seriesValue } from "../../filament_manager_beta/app/static/js/chart.js";
import { suggestSpool } from "../../filament_manager_beta/app/static/js/print-note.js";
import { givesText } from "../../filament_manager_beta/app/static/js/views/prints-settings.js";
import { tr } from "../../filament_manager_beta/app/static/js/i18n.js";

const { doubtText, trayText } = live;

test("poids exact : virgule acceptée, jamais plus que le restant", () => {
  assert.equal(exactGrams("36,6", 200), 37);
  assert.equal(exactGrams("200", 200), 200);
  assert.throws(() => exactGrams("201", 200), /Il ne reste que 200/);
  for (const bad of ["", "0", "-5", "abc", "0,2"]) assert.throws(() => exactGrams(bad, 200), /Indiquez un poids/);
});

test("impression terminée : un poids sans bobine est refusé, une ligne à 0 est laissée de côté", () => {
  const line = (place, spool_id, grams) => ({ place, spool_id, grams });
  assert.deepEqual(linesToApply([line("A", 1, 42), line("B", null, 0), line("C", 2, null)]), [{ spool_id: 1, grams: 42 }]);
  assert.throws(() => linesToApply([line("A", 1, 42), line("B", undefined, 8)]), /bobine de B/);
  assert.throws(() => linesToApply([line("A", 1, 0)]), /au moins un poids/);
  assert.throws(() => linesToApply([line("A", 1, 42), line("B", 2, -5)]), /nombre invalide/);
});

test("poids non attribué : signalé au-delà des arrondis", () => {
  const p = (total_g, ...g) => ({ total_g, lines: g.map((grams) => ({ grams })) });
  assert.equal(unassigned(p(60, 40)), 20);
  assert.equal(unassigned(p(51, 42, 8)), 0);
  assert.equal(unassigned(p(50, null, null)), 0); // à répartir : déjà dit
  assert.equal(unassigned(p(null, null)), 0);
});

test("anglais : messages avec un poids ou une place", () => {
  assert.equal(tr("Il ne reste que 200 g"), "Only 200 g left");
  assert.equal(tr("Retirer 58 g"), "Remove 58 g");
  assert.equal(tr("50 g à répartir : tapez les grammes de chaque bobine."), "50 g to split: enter the grams for each spool.");
  assert.equal(tr("Choisissez la bobine de AMS 1 · 3, ou mettez 0 g"), "Choose the spool in AMS 1 · 3, or enter 0 g");
});

test("remarques : la raison de demander, sans répéter l'estimation", () => {
  const p = (more) => ({ reason: null, completed: true, total_g: 40, lines: [{ grams: 40 }], ...more });
  assert.deepEqual(notes(p({})), []);
  assert.match(notes(p({ completed: false }))[0], /estimé selon l'avancement : corrigez/);
  assert.equal(notes(p({ completed: false, reason: "arretee" })).length, 1);
  assert.deepEqual(notes(p({ total_g: null, reason: "poids", lines: [{ grams: null }] })).length, 2);
});

test("impression à valider sur une ligne : seulement si rien n'est à vérifier", () => {
  const line = { spool_id: 1, grams: 42, remaining_g: 820, changed: false, ran_out: false };
  const p = (more, l) => ({ reason: null, completed: true, result: "reussie", total_g: 42, lines: [{ ...line, ...l }], ...more });
  assert.equal(isPlain(p()), true);
  assert.equal(isPlain(p({ lines: [line, { ...line, spool_id: 2, grams: 0 }] })), true);
  for (const more of [{ reason: "changee" }, { completed: false }, { result: "defauts" }, { total_g: 60 }, { lines: [] }]) assert.equal(isPlain(p(more)), false);
  assert.equal(isPlain(p({ total_g: 840, lines: [{ ...line, grams: 420 }, { ...line, grams: 420 }] })), false); // deux lignes, une seule bobine : vide
  for (const l of [{ spool_id: null }, { grams: null }, { grams: 0 }, { changed: true }, { ran_out: true }, { remaining_g: 42 }, { remaining_g: 30 }]) {
    assert.equal(isPlain(p({}, l)), false, JSON.stringify(l));
  }
});

test("bobine proposée pour un filament du fichier : en place, même matière, couleur la plus proche", () => {
  const s = (id, location, material, color_hex) => ({ id, location, material, color_hex });
  const spools = [s(1, "AMS1-1", "PLA", "#FFFFFF"), s(2, "AMS1-2", "PLA", "#101010"), s(3, "EXT", "PETG", "#101010"), s(4, "STOCK", "PLA", "#000000")];
  assert.equal(suggestSpool({ type: "PLA", color: "#000000" }, spools).id, 2);
  assert.equal(suggestSpool({ type: "PLA-CF", color: "#000000" }, spools, new Set([2])), null); // blanc : trop différent
  assert.equal(suggestSpool({ type: "PETG", color: null }, spools).id, 3);
  assert.equal(suggestSpool({ type: null, color: "#000000" }, spools), null);
});

test("ce que donne une imprimante, et ses doutes, en français et en anglais", () => {
  assert.match(givesText({ bambu: false }, { state: "sensor.a" }), /Ne donne pas le filament/);
  assert.match(givesText({ bambu: false }, { state: null }), /introuvable/);
  const d = { place: "AMS 1 · 2", label: "Polymaker PLA Noir", seen_type: "PETG" };
  assert.equal(doubtText({ ...d, kind: "couleur" }), "AMS 1 · 2 : couleur à vérifier");
  assert.equal(tr("AMS 1 · 2 : couleur à vérifier"), "AMS 1 · 2: check the colour");
  for (const kind of ["vide", "matiere"]) assert.match(tr(doubtText({ ...d, kind })), /^AMS 1 · 2: the printer sees .*record/);
});

test("caméra et humidité : textes anglais", () => {
  assert.equal(tr("Humidité de l'AMS : 18 %"), "AMS humidity: 18 %");
  assert.equal(tr("La caméra ne répond pas pour l'instant."), "The camera is not responding right now.");
});

test("puce Bambu Lab : bobine reconnue, ou autre que celle notée, en français et en anglais", () => {
  const t = { empty: false, type: "PLA", percent: 62, grams: null };
  assert.equal(trayText({ ...t, known: true }), "PLA · 62 % · reconnue");
  assert.equal(trayText(t), "PLA · 62 %");
  assert.equal(tr("PLA · 62 % · reconnue"), "PLA · 62 % · recognised");
  const d = { kind: "puce", place: "AMS 1 · 1", label: "Bambu PLA Noir", recognised: "Bambu PLA Blanc" };
  assert.equal(doubtText(d), "AMS 1 · 1 : l'AMS reconnaît « Bambu PLA Blanc », « Bambu PLA Noir » y est notée.");
  assert.equal(doubtText({ ...d, recognised: null }), "AMS 1 · 1 : l'AMS y voit une autre bobine Bambu Lab, « Bambu PLA Noir » y est notée.");
  for (const x of [d, { ...d, recognised: null }]) assert.match(tr(doubtText(x)), /^AMS 1 · 1: the AMS .* is recorded there\.$/);
  assert.equal(live.doubtAnswer(d).label, "C'est bien elle");
  assert.equal(live.doubtAnswer({ kind: "couleur" }).label, "C'est normal");
  for (const x of [d, { kind: "vide" }]) for (const text of Object.values(live.doubtAnswer(x))) assert.notEqual(tr(text), text);
});

test("place vue vide : « Ranger la bobine », textes anglais", () => {
  assert.equal(tr("Ranger la bobine"), "Store the spool");
  assert.equal(tr("Bambu PLA Noir n'est plus dans AMS 1 · 2"), "Bambu PLA Noir is no longer in AMS 1 · 2");
});

test("réussies et ratées : part des grammes, coût inconnu dit", () => {
  assert.deepEqual([shareText(0, 0), shareText(0, 50), shareText(1, 500), shareText(20, 120), shareText(50, 50)], ["", "0 %", "< 1 %", "17 %", "100 %"]);
  assert.equal(costText({ grams: 0, cost_cents: 0, unknown_cost: false }), "");
  assert.equal(costText({ grams: 5, cost_cents: 0, unknown_cost: true }), "prix inconnu");
  assert.match(costText({ grams: 5, cost_cents: 250, unknown_cost: true }), /2\.50.* \+ prix inconnus$/);
});

test("détail par bobine : ce qui n'est ni réussi ni raté est dit à part", () => {
  const none = { count: 0, grams: 0 };
  const figures = { reussie: { count: 1, grams: 100 }, defauts: none, ratee: none, test: { count: 1, grams: 15 }, sans_reponse: { count: 2, grams: 1200 } };
  assert.deepEqual(otherResults(figures), ["1.20 kg sans réponse", "15 g de test"]);
  assert.deepEqual(otherResults({ ...figures, test: none, sans_reponse: none }), []);
  assert.equal(tr("15 g de test"), "15 g for tests");
  assert.equal(tr("20 g sans réponse"), "20 g with no answer");
  assert.equal(tr("20 g avec défauts"), "20 g flawed");
});

test("réussies et ratées : textes anglais", () => {
  assert.equal(tr("1 ratée sur 5 impressions"), "1 failed out of 5 prints");
  assert.equal(tr("2 ratées sur 5 impressions"), "2 failed out of 5 prints");
  assert.equal(tr("1 impression, aucune ratée"), "1 print, none failed");
  assert.equal(tr("Résultat noté : Avec défauts"), "Result saved: Flawed");
  assert.equal(tr("5 impressions · 1 ratée"), "5 prints · 1 failed");
});

test("graphique : les ratées ont leur barre, les couleurs des autres ne changent pas", () => {
  assert.deepEqual(SERIES.map((s) => [s.key, s.slot]), [["buy", 1], ["use", 2], ["good", "good"], ["fail", "fail"], ["sale", 3], ["out", 4]]);
  const row = { failed_cost_cents: 260, failed_g: 150, success_cost_cents: 100, success_g: 50 };
  assert.deepEqual([seriesValue(row, "good", "chf"), seriesValue(row, "good", "kg")], [1, 0.05]);
  assert.deepEqual([seriesValue(row, "fail", "chf"), seriesValue(row, "fail", "kg")], [2.6, 0.15]);
});

test("impression en cours : l'essentiel en une ligne, sans ce qui manque", () => {
  const { figuresLine } = live;
  const temps = { nozzle: [218, 220], left: [218, 220], right: [38, null], bed: [60, 60], chamber: [38, null] };
  assert.deepEqual(figuresLine({ temps, layer: [120, 240], speed: "sport", end: null }), ["Buse 218 °C", "Plateau 60 °C", "Caisson 38 °C"]);
  assert.deepEqual(figuresLine({ temps: {}, layer: null, speed: null, end: null }), []);
  assert.deepEqual(figuresLine(null), []);
});

test("impression en cours : heure de fin, avec le jour si ce n'est pas aujourd'hui", () => {
  const now = new Date(2026, 11, 24, 18, 0);
  const at = (...d) => live.endText(new Date(2026, ...d).toISOString(), now);
  assert.equal(at(11, 24, 18, 42), "Fin vers 18:42");
  assert.equal(at(11, 25, 2, 5), "Fin demain vers 02:05");
  assert.equal(at(11, 26, 9, 0), "Fin le 26.12 vers 09:00");
  assert.equal(live.endText(null, now), null);
});

test("impression en cours : détail avec ce qui est réglé, les deux buses séparées", () => {
  const temps = { nozzle: [218, 220], left: [218, 220], right: [38, null], bed: [60, 60] };
  assert.deepEqual(live.figureItems({ temps, layer: [120, 240], speed: "ludicrous", end: null }), [
    ["Buse gauche", "218 °C", "réglée : 220 °C"], ["Buse droite", "38 °C", null], ["Plateau", "60 °C", "réglé : 60 °C"],
    ["Couche", "120 / 240", null], ["Vitesse", "Ludicrous", null]]);
  assert.deepEqual(live.figureItems({ temps: { nozzle: [218, 220] }, layer: null, speed: null, end: null }), [["Buse", "218 °C", "réglée : 220 °C"]]);
});

test("impression en cours : valeur K de l'imprimante, ou celle de vos réglages", () => {
  assert.equal(live.kText({ k: 0.02, k_noted: false }), "K 0.02");
  assert.equal(live.kText({ k: 0.025, k_noted: true }), "K noté 0.025");
  assert.equal(live.kText({ k: null, k_noted: false }), null);
});

test("anglais : réglages de l'impression en cours", () => {
  for (const [fr, en] of [["Fin vers 18:42", "Ends around 18:42"], ["Fin demain vers 02:05", "Ends tomorrow around 02:05"],
    ["Fin le 26.12 vers 09:00", "Ends on 26.12 around 09:00"], ["réglée : 220 °C", "set to 220 °C"], ["réglé : 60 °C", "set to 60 °C"],
    ["Buse gauche", "Left nozzle"], ["Buse droite", "Right nozzle"], ["Couche", "Layer"], ["Silencieux", "Silent"],
    ["K noté 0.025", "Saved K 0.025"]]) assert.equal(tr(fr), en);
});

const CONDITIONS = { nozzles: [{ side: "left", temp: 220, mm: 0.4 }], bed: 60, chamber: 38, chamber_set: false, speed: "sport", speed_pct: 124, layers: 353, minutes: 160 };

test("réglages gardés : ce que l'imprimante a utilisé", () => {
  const { usedItems } = trace;
  assert.deepEqual(usedItems(CONDITIONS), [["Buse gauche", "220 °C", "0.4 mm"], ["Plateau", "60 °C", null], ["Caisson", "38 °C", "mesuré"],
    ["Vitesse max", "Sport", "124 %"], ["Couches", "353", null]]);
  assert.deepEqual(usedItems(null, "2026-12-24T14:10:00", 160), [["Début", "24.12.2026 14:10", null], ["Durée", "2 h 40", null]]);
  assert.deepEqual(usedItems({}, null, 5), [["Durée", "5 min", null]]);
  assert.deepEqual(usedItems({ nozzles: [{ side: null, temp: null, mm: 0.4 }], bed: null, chamber: 45, chamber_set: true, speed: null, speed_pct: null, layers: null, minutes: 5 }),
    [["Buse", "0.4 mm", null], ["Caisson", "45 °C", null]]);
  assert.deepEqual(usedItems(null), []);
});

test("réglages gardés d'une bobine : ceux notés, sans répéter ce que l'imprimante a donné", () => {
  const { notedText } = trace;
  const settings = { k: null, noted: { nozzle_temp_c: 215, bed_temp_c: 60, speed_mm_s: 200, k_factor: 0.025, flow_ratio: 0.98 } };
  assert.equal(notedText(settings, CONDITIONS), "Réglages notés : K 0.025 · Débit 0.98 · 200 mm/s");
  assert.equal(notedText(settings, null), "Réglages notés : Buse 215 °C · Plateau 60 °C · K 0.025 · Débit 0.98 · 200 mm/s");
  assert.equal(notedText({ k: 0.02, noted: { k_factor: 0.025 } }, CONDITIONS), "K 0.02 (imprimante)");
  assert.equal(notedText({ k: 0.02, noted: { flow_ratio: 0.98 } }, CONDITIONS), "K 0.02 (imprimante) · Réglages notés : Débit 0.98");
  assert.equal(notedText({ k: null, noted: { nozzle_temp_c: 215 } }, CONDITIONS), null);
  assert.equal(notedText(null, null), null);
});

test("réglages gardés en une ligne, pour comparer les impressions d'une bobine", () => {
  const { shortText } = trace;
  const noted = { nozzle_temp_c: 215, bed_temp_c: 55, k_factor: 0.025 };
  assert.equal(shortText({ conditions: CONDITIONS, minutes: 160, settings: { k: null, noted } }), "Buse 220 °C · Plateau 60 °C · Caisson 38 °C · K 0.025 · Sport · 2 h 40");
  assert.equal(shortText({ conditions: { ...CONDITIONS, nozzles: [...CONDITIONS.nozzles, { side: "right", temp: 250, mm: 0.4 }] }, settings: null }),
    "Buses 220 / 250 °C · Plateau 60 °C · Caisson 38 °C · Sport");
  assert.equal(shortText({ conditions: null, settings: { k: null, noted } }), "Réglages notés : Buse 215 °C · Plateau 55 °C · K 0.025");
  assert.equal(shortText({ conditions: null, settings: null }), null);
});

test("réglages gardés à reprendre pour le filament : ce que l'imprimante a utilisé passe avant ce qui était noté", () => {
  const { reusable } = trace;
  const noted = { nozzle_temp_c: 215, k_factor: 0.025, flow_ratio: 0.98 };
  assert.deepEqual(reusable(CONDITIONS, { k: 0.02, noted }), { nozzle_temp_c: 220, bed_temp_c: 60, k_factor: 0.02, flow_ratio: 0.98 }); // caisson seulement mesuré
  assert.deepEqual(reusable({ ...CONDITIONS, chamber_set: true }, null), { nozzle_temp_c: 220, bed_temp_c: 60, chamber_temp_c: 38 });
  const two = { ...CONDITIONS, nozzles: [...CONDITIONS.nozzles, { side: "right", temp: 250, mm: 0.4 }] };
  assert.equal("nozzle_temp_c" in reusable(two, null), false); // deux buses : laquelle ?
  assert.deepEqual(reusable(null, null), {});
});

test("réglages à reprendre : une seule bobine a servi, une place sans bobine notée compte aussi", () => {
  const { onlyLine } = trace;
  const line = { spool_id: 3, removed_g: 40, grams: 40 };
  assert.equal(onlyLine([line, { spool_id: 4, removed_g: null, grams: 0 }]), line);
  assert.equal(onlyLine([line, { spool_id: null, removed_g: null, grams: 30 }]), null);
  assert.equal(onlyLine([{ ...line, spool_id: null }]), null);
  assert.equal(onlyLine([]), null);
});

test("réglages repris : les valeurs de la gamme restent à la gamme, la note et le reste sont gardés", () => {
  const st = { own_values: { nozzle_temp_c: 230, speed_mm_s: 150, note: "sec" }, gamme: { bed_temp_c: 60, flow_ratio: 0.98 } };
  assert.deepEqual(trace.reused({ nozzle_temp_c: 220, bed_temp_c: 60 }, st), { nozzle_temp_c: 220, speed_mm_s: 150, note: "sec", bed_temp_c: null });
  assert.deepEqual(trace.reused({ nozzle_temp_c: 220 }, undefined), { nozzle_temp_c: 220 });
});

test("anglais : réglages gardés", () => {
  for (const [fr, en] of [["Vitesse max", "Max speed"], ["Couches", "Layers"], ["Durée", "Duration"], ["mesuré", "measured"],
    ["Réglages notés : K 0.025 · Débit 0.98", "Saved settings: K 0.025 · Flow 0.98"], ["K 0.02 (imprimante)", "K 0.02 (printer)"],
    ["Buse 220 °C · Plateau 60 °C · K 0.025", "Nozzle 220 °C · Bed 60 °C · K 0.025"], ["Buses 220 / 250 °C", "Nozzles 220 / 250 °C"]]) assert.equal(tr(fr), en);
});

test("impression en cours : début, fin et temps restant estimés", () => {
  const now = new Date(2026, 11, 24, 18, 0), iso = (...d) => new Date(2026, ...d).toISOString();
  const times = (start, end) => live.timesLine({ start, figures: { end } }, now);
  assert.deepEqual(times(iso(11, 24, 14, 10), iso(11, 24, 20, 31)), ["Début 14:10", "Fin vers 20:31", "Reste ≈ 2 h 31"]);
  assert.deepEqual(times(iso(11, 23, 22, 5), iso(11, 25, 2, 5)), ["Début hier 22:05", "Fin demain vers 02:05", "Reste ≈ 8 h 05"]);
  assert.deepEqual(times(iso(11, 20, 22, 5), null), ["Début le 20.12 22:05"]);
  assert.deepEqual(times(iso(11, 24, 20, 31), iso(11, 24, 20, 31)), ["Fin vers 20:31", "Reste ≈ 2 h 31"]); // début inconnu
  assert.deepEqual(times(null, null), []);
  assert.equal(live.elapsedText({ start: iso(11, 24, 14, 10) }, now), "3 h 50");
  assert.equal(live.elapsedText({ start: null }, now), null);
});

test("impression en cours : grammes déjà imprimés, estimés d'après l'avancement", () => {
  assert.equal(live.printedText({ progress: 39, total_g: 90 }), "≈ 35 / 90 g");
  assert.equal(live.printedText({ progress: null, total_g: 90 }), null);
  assert.equal(live.printedText({ progress: 39, total_g: null }), null);
});

test("anglais : heures de l'impression en cours", () => {
  for (const [fr, en] of [["Début 14:10", "Started 14:10"], ["Début hier 22:05", "Started yesterday 22:05"], ["Début le 20.12 22:05", "Started on 20.12 22:05"],
    ["Reste ≈ 2 h 31", "≈ 2 h 31 left"], ["Début", "Start"], ["Temps d'impression", "Print time"], ["≈ 35 / 90 g imprimés", "≈ 35 / 90 g printed"]]) assert.equal(tr(fr), en);
});

test("historique : total de ce qui est filtré, d'un seul résultat, avec les ignorées à part", async () => {
  const { totalText } = await import("../../filament_manager_beta/app/static/js/print-results.js");
  const none = { count: 0, grams: 0, cost_cents: 0, unknown_cost: false };
  const figures = { reussie: { count: 2, grams: 300, cost_cents: 600, unknown_cost: false }, defauts: none,
    ratee: { count: 1, grams: 50, cost_cents: 0, unknown_cost: true }, test: none };
  assert.equal(totalText(figures), "3 impressions · 350 g · 6.00 CHF + prix inconnus");
  assert.equal(totalText(figures, "ratee"), "1 impression · 50 g · prix inconnu");
  assert.equal(totalText(figures, "", 2).split(" · ").at(-1), "2 ignorées");
});

const usedLine = (more) => ({ id: 1, spool_id: 1, label: "Bleu TPU", grams: 4, removed_g: 4, remaining_g: 800, ran_out: false, ...more });
const ended = (more, ...lines) => ({ completed: true, removed_g: lines.reduce((t, l) => t + l.removed_g, 0), lines, ...more });

test("message de fin : les grammes sont déjà retirés, et de quelle bobine", () => {
  assert.equal(takenText(ended({}, usedLine())), "4 g déjà retirés de Bleu TPU");
  assert.equal(takenText(ended({}, usedLine(), usedLine({ id: 2, label: "Blanc", removed_g: 6 }))), "10 g déjà retirés");
  assert.equal(takenText(ended({}, usedLine({ removed_g: 0, remaining_g: 0 }))), "Rien à retirer : déjà à 0 g selon l'appli");
  assert.equal(tr("4 g déjà retirés de Bleu TPU"), "4 g already removed from Bleu TPU");
});

test("message de fin d'une impression arrêtée : estimation, sauf une fois corrigée", () => {
  assert.equal(takenText(ended({ completed: false }, usedLine())), "Environ 4 g déjà retirés de Bleu TPU");
  assert.equal(takenText(ended({ completed: false }, usedLine({ removed_g: 9 }))), "9 g déjà retirés de Bleu TPU");
  assert.equal(tr("Environ 4 g déjà retirés de Bleu TPU"), "About 4 g already removed from Bleu TPU");
});

test("message de fin : bobine à 0 g à vérifier, une fois, sauf si l'AMS l'a vue se vider", () => {
  const empty = usedLine({ remaining_g: 0 });
  assert.equal(toCheck(ended({}, empty, { ...empty, id: 2 })).length, 1);
  assert.equal(toCheck(ended({}, usedLine(), { ...empty, ran_out: true }, { ...empty, spool_id: null })).length, 0);
});

test("corriger les grammes : seulement les lignes changées", () => {
  const lines = [usedLine(), usedLine({ id: 2, removed_g: 0, grams: 8 })];
  assert.deepEqual(changedGrams(lines, [4, 0]), [{ id: 2, grams: 0 }]);
  assert.throws(() => changedGrams(lines, [4, 8]), /Changez au moins un poids/);
  assert.throws(() => changedGrams(lines, [null, 8]), /nombre invalide/);
});
