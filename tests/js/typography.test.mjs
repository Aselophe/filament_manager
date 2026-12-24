import { test } from "node:test";
import assert from "node:assert/strict";
import { amountInput, chf, grams } from "../../filament_manager_beta/app/static/js/format.js";
import { nbsp } from "../../filament_manager_beta/app/static/js/typography.js";
import { tr } from "../../filament_manager_beta/app/static/js/i18n.js";

const show = (s) => nbsp(s).replaceAll("\u00a0", "~");

test("ponctuation française et nombres ne se coupent plus en fin de ligne", () => {
  assert.equal(show("Supprimer « Rouge » ?"), "Supprimer «~Rouge~»~?");
  assert.equal(show("Bénéfice : 4.50 CHF"), "Bénéfice~: 4.50~CHF");
  assert.equal(show("il reste 14 000 g (35 %)"), "il reste 14~000~g (35~%)");
  assert.equal(show("n° 12 · Buse 0.4 mm"), "n°~12 · Buse 0.4~mm");
});

test("le reste du texte garde ses espaces", () => {
  for (const s of ["Nouvelle bobine", "3 bobines neuves", "12 gros paquets", "PLA Basic 2", ""]) assert.equal(nbsp(s), s);
});

test("montants : milliers séparés comme les grammes", () => {
  assert.equal(chf(123456), "1 234.56 CHF");
  assert.equal(chf(-123456789), "-1 234 567.89 CHF");
  assert.equal(amountInput(123456), "1234.56"); // champ de saisie : sans séparateur
  assert.equal(chf(99900), "999.00 CHF");
  assert.equal(grams(4000), "4 000 g");
});

test("la traduction reconnaît un texte aux espaces insécables", () => {
  for (const s of ["Bénéfice : 4.50 CHF", "Supprimer définitivement cette bobine, son historique et ses photos ?"]) {
    assert.notEqual(tr(s), s);
    assert.equal(tr(nbsp(s)).replaceAll("\u00a0", " "), tr(s));
  }
});

test("refus « utilisé par » : traduit au singulier et au pluriel", () => {
  for (const [fr, en] of [["1 commande", "1 order"], ["3 commandes", "3 orders"], ["1 buse", "1 nozzle"], ["3 buses", "3 nozzles"],
    ["1 filament", "1 filament"], ["3 filaments", "3 filaments"], ["1 bobine", "1 spool"], ["3 bobines", "3 spools"]]) {
    assert.equal(tr(`Impossible : utilisé par ${fr}`), `Not possible: used by ${en}`);
  }
});
