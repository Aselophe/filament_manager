import { test } from "node:test";
import assert from "node:assert/strict";
import { emptyPicks, matchesPicks, pickOptions, togglePick } from "../../filament_manager_beta/app/static/js/pick-filters.js";

const spool = (id, brand, model, material, color_name, status = "neuve") => ({ id, brand, model, material, color_name, status });
const spools = [
  spool(1, "Bambu Lab", "Basic", "PLA", "Noir", "entamee"),
  spool(2, "Bambu Lab", "HF", "PETG", "Blanc"),
  spool(3, "Elegoo", "", "PLA", "noir "),
  spool(4, "Elegoo", "Rapid", "PETG", "Rouge", "entamee"),
];
const picks = (...list) => list.reduce((sel, [key, value]) => togglePick(spools, sel, key, value), emptyPicks());
const shown = (sel) => spools.filter((s) => matchesPicks(s, sel)).map((s) => s.id);
const options = (sel, key) => [...pickOptions(spools, sel, key)].sort();

test("sans choix : toutes les bobines et toutes les valeurs, sauf les modèles", () => {
  const sel = emptyPicks();
  assert.deepEqual(shown(sel), [1, 2, 3, 4]);
  assert.deepEqual(options(sel, "color"), ["blanc", "noir", "rouge"]); // « Noir » et « noir » : une seule
  assert.deepEqual(options(sel, "status"), ["entamee", "neuve"]);
  assert.deepEqual(options(sel, "model"), []);
});

test("PETG choisi : le noir disparaît, et l'inverse", () => {
  assert.deepEqual(options(picks(["material", "PETG"]), "color"), ["blanc", "rouge"]);
  assert.deepEqual(options(picks(["color", "noir"]), "material"), ["PLA"]);
  assert.deepEqual(options(picks(["color", "noir"]), "color"), ["blanc", "noir", "rouge"]); // son propre choix ne réduit pas sa rangée
});

test("entamées ou neuves : un seul choix à la fois, qui réduit aussi les autres", () => {
  const started = picks(["status", "entamee"]);
  assert.deepEqual(shown(started), [1, 4]);
  assert.deepEqual(options(started, "color"), ["noir", "rouge"]);
  assert.deepEqual(shown(togglePick(spools, started, "status", "neuve")), [2, 3]);
  assert.deepEqual(shown(togglePick(spools, started, "status", "")), [1, 2, 3, 4]);
  assert.deepEqual(options(picks(["color", "blanc"]), "status"), ["neuve"]);
});

test("modèles : ceux de la marque choisie, oubliés avec elle", () => {
  const elegoo = picks(["brand", "Elegoo"]);
  assert.deepEqual(options(elegoo, "model"), ["", "rapid"]);
  const rapid = togglePick(spools, elegoo, "model", "rapid");
  assert.deepEqual(shown(rapid), [4]);
  assert.deepEqual(options(rapid, "material"), ["PETG"]);
  assert.deepEqual(shown(togglePick(spools, rapid, "brand", "Elegoo")), [1, 2, 3, 4]);
});

test("une seule marque en tout : ses modèles sont proposés tout de suite", () => {
  const bambu = spools.slice(0, 2);
  const sel = togglePick(bambu, emptyPicks(), "model", "hf");
  assert.deepEqual([...pickOptions(bambu, sel, "model")].sort(), ["basic", "hf"]);
  assert.deepEqual(bambu.filter((s) => matchesPicks(s, sel)).map((s) => s.id), [2]);
});

test("plusieurs choix par rangée : un choix en cours reste coché et visible, même s'il ne donne rien pour l'instant", () => {
  const red = picks(["brand", "Bambu Lab"], ["brand", "Elegoo"], ["color", "rouge"]); // Bambu Lab n'a pas de rouge
  assert.deepEqual(options(red, "brand"), ["Bambu Lab", "Elegoo"]);
  const both = togglePick(spools, red, "color", "blanc");
  assert.deepEqual(shown(both), [2, 4]);
  assert.deepEqual([...red.color], ["rouge"]); // les choix d'avant ne sont pas modifiés
});

test("un choix retiré ne laisse jamais une liste vide : ce qui bloque est enlevé", () => {
  const red = picks(["brand", "Bambu Lab"], ["brand", "Elegoo"], ["color", "rouge"]);
  const bambu = togglePick(spools, red, "brand", "Elegoo");
  assert.deepEqual([...bambu.color], []);
  assert.deepEqual(shown(bambu), [1, 2]);
});

test("un choix retiré : seul ce qui bloque s'en va, l'état choisi reste", () => {
  const stock = [spool(1, "A", "", "PLA", "Noir"), spool(2, "A", "", "PLA", "Noir", "entamee"), spool(3, "B", "", "PLA", "Rouge")];
  let sel = emptyPicks();
  for (const [key, value] of [["brand", "A"], ["brand", "B"], ["status", "neuve"], ["color", "rouge"], ["brand", "B"]]) sel = togglePick(stock, sel, key, value);
  assert.deepEqual([...sel.status], ["neuve"]);
  assert.deepEqual(stock.filter((s) => matchesPicks(s, sel)).map((s) => s.id), [1]);
});

test("« Sans modèle » : jamais proposé seul, mais visible tant qu'il est choisi", () => {
  assert.deepEqual(options(picks(["brand", "Elegoo"], ["material", "PLA"]), "model"), []);
  assert.deepEqual(options(picks(["brand", "Elegoo"], ["model", ""], ["material", "PLA"]), "model"), [""]);
});
