import assert from "node:assert/strict";
import { test } from "node:test";
import { heatmapPoint } from "./heatmap.ts";

test("pointer coordinates follow the canvas at its original and scaled sizes", () => {
  assert.deepEqual(heatmapPoint(100, 200, 542, 542, 542), [100, 200]);
  assert.deepEqual(heatmapPoint(50, 100, 271, 271, 542), [100, 200]);
  assert.deepEqual(heatmapPoint(50, 50, 271, 135.5, 542), [100, 200]);
});