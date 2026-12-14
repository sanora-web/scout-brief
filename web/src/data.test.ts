import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

// The map dropdown is built straight from index.maps, so a repeated name in the index would show up twice in the list.
const index = JSON.parse(readFileSync(new URL("../public/sample/index.json", import.meta.url), "utf8"));

test("index.maps lists every map once", () => {
  assert.ok(index.maps.length > 0);
  assert.equal(new Set(index.maps).size, index.maps.length, `duplicate map in ${index.maps.join(", ")}`);
});

test("every map a team has data for is in index.maps", () => {
  for (const id of index.teams.map((t: { id: string }) => t.id)) {
    const team = JSON.parse(readFileSync(new URL(`../public/sample/teams/${id}.json`, import.meta.url), "utf8"));
    for (const m of Object.keys(team.maps)) assert.ok(index.maps.includes(m), `${id}: ${m} missing from index.maps`);
  }
});
