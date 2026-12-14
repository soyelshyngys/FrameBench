// Browser equivalent of the public Phase 3B transform and signed generator scores.
// No contemporary fit or outcome enters this path.
export function predict(model, prompt) {
  if (!prompt.trim()) throw new Error("Describe a scene or choose an example.");
  const { vocabulary: v, coefficients, generators } = model;
  if (v.pattern !== String.raw`(?u)\b\w\w+\b`)
    throw new Error("Unknown tokenizer");
  const words = prompt.toLowerCase().match(/[\p{L}\p{N}_]{2,}/gu) || [];
  const terms = words.concat(words.slice(1).map((w, i) => words[i] + " " + w));
  const counts = new Map();
  for (const t of terms) counts.set(t, (counts.get(t) || 0) + 1);
  const features = [];
  v.names.forEach((term, i) => {
    if (counts.has(term)) features.push([i, counts.get(term) * v.idf[i]]);
  });
  const norm = Math.hypot(...features.map((f) => f[1]));
  const scores = Object.fromEntries(
    generators.map((name, index) => {
      const row = coefficients[index];
      const shift = features.reduce(
        (sum, [i, value]) => sum + row[i + 1] * (value / norm),
        0,
      );
      return [name, row[0] + shift];
    }),
  );
  const ranking = generators
    .slice()
    .sort((a, b) => scores[b] - scores[a] || (a < b ? -1 : 1));
  return { scores, ranking, features: features.map(([i]) => v.names[i]) };
}
export function probability(scores, a, b) {
  if (a === b || !Number.isFinite(scores[a]) || !Number.isFinite(scores[b]))
    throw new Error("Choose two distinct generators");
  return 1 / (1 + Math.exp(scores[b] - scores[a]));
}
