import { test } from "node:test";
import assert from "node:assert/strict";
import { fitSize } from "../../filament_manager/app/static/js/image-resize.js";

test("fitSize : côté le plus long ramené à 1600 px, proportions gardées", () => {
  assert.deepEqual(fitSize(4000, 3000), { width: 1600, height: 1200 });
  assert.deepEqual(fitSize(3000, 4000), { width: 1200, height: 1600 });
  assert.deepEqual(fitSize(800, 600), { width: 800, height: 600 });
});
