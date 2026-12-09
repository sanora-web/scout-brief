import test from "node:test";
import assert from "node:assert/strict";
import { rotateCell, rotateDeg, rotateNorm, orientMaps } from "./orient.ts";
import type { MapBlock } from "./types.ts";

test("four quarter turns are the identity", () => {
  assert.deepEqual(rotateCell(3, 5, 16, 4), [3, 5]);
  assert.deepEqual(rotateNorm(0.2, 0.7, 4).map((v) => +v.toFixed(6)), [0.2, 0.7]);
});

test("a quarter turn sends the left edge to the bottom and the right edge to the top", () => {
  assert.deepEqual(rotateCell(0, 8, 16, 1), [7, 0]);   // left middle -> bottom middle
  assert.deepEqual(rotateCell(15, 8, 16, 1), [7, 15]); // right middle -> top middle
  assert.deepEqual(rotateNorm(0.1, 0.5, 1).map((v) => +v.toFixed(6)), [0.5, 0.1]);
});

test("angles turn with the map and stay in 0..360", () => {
  assert.equal(rotateDeg(0, 1), 90);
  assert.equal(rotateDeg(300, 2), 120);
  assert.equal(rotateDeg(10, 0), 10);
});

test("orientMaps moves cells, hotspots and aim, and skips maps without a turn", () => {
  const side = () => ({
    rounds: 1, matches: 1, games: 1,
    utility: {}, operator: { rounds_with_operator: 0, players: [{ cells: [[0, 8, 1]] }] },
    by_category: { smoke: { cells: [[0, 8, 3, 2]], hotspots: [{ ix: 0, iy: 8, aim: { deg: 0, consistency: 1, n: 3 } }] } },
  });
  const maps = { a: { attack: side() }, b: { attack: side() } } as unknown as Record<string, MapBlock>;
  orientMaps(maps, { a: { rot: 1, attack: [0, 0], defense: [1, 1], samples: 20, separation: 1 } }, 16);
  const a = maps.a.attack!.by_category.smoke;
  assert.deepEqual(a.cells[0].slice(0, 2), [7, 0]);
  assert.deepEqual([a.hotspots![0].ix, a.hotspots![0].iy, a.hotspots![0].aim!.deg], [7, 0, 90]);
  assert.deepEqual(maps.a.attack!.operator.players[0].cells[0], [7, 0, 1]);
  assert.deepEqual(maps.b.attack!.by_category.smoke.cells[0].slice(0, 2), [0, 8]); // untouched
});
