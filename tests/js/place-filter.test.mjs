import { test } from "node:test";
import assert from "node:assert/strict";
import { placeFilterOptions } from "../../filament_manager/app/static/js/locations.js";

const list = [
  { code: "AMS1-1", label: "AMS 1 · 1", kind: "ams", unit_name: "AMS 1" },
  { code: "AMS1-2", label: "AMS 1 · 2", kind: "ams", unit_name: "AMS 1" },
  { code: "AMS3-1", label: "AMS HT", kind: "ams", unit_name: "AMS HT" },
  { code: "EXT", label: "Externe", kind: "external", unit_name: null },
  { code: "STOCK", label: "Stock", kind: "stock", unit_name: null },
  { code: "STO-4", label: "Cave", kind: "storage", unit_name: null },
];

test("placeFilterOptions : AMS en entier, supports externes, puis stock et emplacements", () => {
  assert.deepEqual(placeFilterOptions(list), [
    ["", "Tous"], ["@printer", "Sur l'imprimante"],
    ["@ams-1", "AMS 1"], ["@ams-3", "AMS HT"], ["EXT", "Externe"],
    ["@stock", "Tout le stock"], ["STOCK", "Stock"], ["STO-4", "Cave"],
  ]);
});

test("placeFilterOptions : sans AMS ni support externe, pas de « Sur l'imprimante »", () => {
  assert.deepEqual(placeFilterOptions(list.slice(4)), [
    ["", "Tous"], ["@stock", "Tout le stock"], ["STOCK", "Stock"], ["STO-4", "Cave"]]);
});

test("placeFilterOptions : « Commandé » à la fin, hors de « Tout le stock »", () => {
  const withOrdered = [...list, { code: "COMMANDE", label: "Commandé", kind: "ordered", unit_name: null }];
  assert.deepEqual(placeFilterOptions(withOrdered).slice(-4), [
    ["@stock", "Tout le stock"], ["STOCK", "Stock"], ["STO-4", "Cave"], ["COMMANDE", "Commandé"]]);
});
