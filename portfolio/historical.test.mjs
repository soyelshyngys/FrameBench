import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { predict, probability } from "./site/historical.mjs";
const model = {
  generators: ["b", "a"],
  coefficients: [
    [0, 1, 0],
    [0, 0, 1],
  ],
  vocabulary: {
    names: ["ice", "ice blue"],
    idf: [1, 2],
    pattern: String.raw`(?u)\b\w\w+\b`,
  },
};
test("term weighting, normalization and swapped probability", () => {
  const r = predict(model, "ICE blue");
  assert.equal(r.ranking[0], "a");
  assert.equal(r.scores.a, 2 / Math.sqrt(5));
  assert.equal(
    probability(r.scores, "a", "b") + probability(r.scores, "b", "a"),
    1,
  );
  assert.throws(() => probability(r.scores, "a", "a"));
  assert.throws(() => probability(r.scores, "a", "missing"));
});
test("empty, unknown and deterministic ties", () => {
  assert.throws(() => predict(model, "  "));
  assert.throws(() => predict({ ...model, vocabulary: {} }, "blue"));
  const r = predict(model, "other");
  assert.deepEqual(r.features, []);
  assert.deepEqual(r.ranking, ["a", "b"]);
  assert.deepEqual(r, predict(model, "other"));
});
test("released illustrative switches and unchanged choice", () => {
  const read = (name) =>
    JSON.parse(
      readFileSync(new URL("./site/" + name + ".v1.json", import.meta.url)),
    );
  const { model, examples } = read("historical");
  const { utility } = read("judgments");
  for (const [k, sign] of Object.entries({
    chinese: 1,
    western: -1,
    horses: 0,
  })) {
    const { ranking } = predict(model, examples[k]);
    assert.equal(
      Math.sign(utility[k][ranking[0]] - utility[k]["kling1.5"]),
      sign,
    );
    assert.equal(ranking[0] === "kling1.5", sign === 0);
  }
});
