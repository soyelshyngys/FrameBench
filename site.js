import { createPages } from "./pages.js";
let pages;
const $ = (s) => document.querySelector(s);
const paths = {
  next: "M4 12h16m-6-6 6 6-6 6",
  up: "M5 19 19 5M6 5h13v13",
  chev: "m9 6 6 6-6 6",
  down: "m6 9 6 6 6-6",
  bars: "M5 20V10m7 10V4m7 16v-7",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
  menu: "M3 9h18M3 15h18",
  search: "M16 16l5 5M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0",
  check: "m4 12 5 5L20 6",
  sort: "M7 4v16m-4-4 4 4 4-4m6 4V4m-4 4 4-4 4 4",
  doc: "M6 3h8l5 5v13H6zM14 3v6h5M9 13h7M9 17h5",
  grid: "M3 3h7v7H3zm11 0h7v7h-7zM3 14h7v7H3zm11 0h7v7h-7z",
  split: "M3 12h4c6 0 4-7 10-7h4m-4-3 4 3-4 3M7 12c6 0 4 7 10 7h4m-4-3 4 3-4 3",
  people:
    "M8 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M1 21v-2q0-4 7-4t7 4v2M16 5q6 3 0 7m1 4q5 0 5 5",
  layers: "M2 8 12 3 22 8 12 13zM2 12l10 5 10-5M2 16l10 5 10-5",
  info: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5M12 7v.5",
  book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  film: "M3 5h18v14H3zM3 9h18M6 9l3-4m3 4 3-4",
};
const icon = (k, size = 16) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`;
const git = "https://github.com/soyelshyngys/FrameBench";
const brand =
  '<a class="brand" href="#overview"><img width="32" height="31" alt="" src="mark.svg">FrameBench</a>';
const nav = {
  overview: "Overview",
  leaders: "Leaderboards",
  benchmarks: "Benchmarks",
  compare: "Compare",
  playground: "Playground",
  research: "Research",
  methodology: "Methodology",
  developers: "Developers",
};
const names = {
  "gemini-omni-1.1-flash": "Gemini Omni 1.1 Flash",
  "seedance-2.5": "Seedance 2.5",
  "wan-3.0": "Wan 3.0",
  "minimax-h3-max": "MiniMax H3 Max",
  "flux-3-video": "FLUX 3 Video",
  "kling-3.0-pro": "Kling 3.0 Pro",
  "pixverse-v6": "PixVerse V6",
  "happyhorse-1.1": "HappyHorse 1.1",
  "ray-3.2": "Ray 3.2",
  "grok-imagine-1.5": "Grok Imagine 1.5",
  "vidu-q3-pro": "Vidu Q3 Pro",
  "veo-3.1": "Veo 3.1",
  "ltx-2.5-pro": "LTX 2.5 Pro",
  "pika-2.5": "Pika 2.5",
  veo31: "Veo 3.1",
  veo3: "Veo 3",
  kling1: "Kling",
  "kling1.5": "Kling 1.5",
  gen3: "Gen 3",
  minimax: "MiniMax",
  sora: "Sora",
  ray2: "Ray 2",
  alpha: "Alpha",
  hunyuan: "Hunyuan",
  "sora2-pro": "Sora 2 Pro",
  "wan2.1": "Wan 2.1",
  "pika2.2": "Pika 2.2",
};
const colors = [
  "#2e72ef",
  "#7356df",
  "#109b85",
  "#e05278",
  "#273850",
  "#169abd",
  "#8e50c4",
  "#bf7429",
  "#4461a6",
  "#393d51",
  "#cd5a43",
  "#217eb7",
  "#90723b",
  "#bc4389",
];
const marks = [
  "M12 0Q13 11 24 12Q13 13 12 24Q11 13 0 12Q11 11 12 0",
  "M2 12Q5 -3 10 9L13 16Q16 24 22 7L22 14Q17 29 12 17L9 10Q6 3 2 19",
  "M1 7 7 3l5 9 5-9 6 4-8 14H9z",
  "M1 11 12 1l11 10-11 4zm0 4 11 4 11-4-11 8z",
  "M1 21 12 2l11 19h-5L12 11 6 21z",
  "M2 19 9 4h6L8 19zm9 0 7-15h5l-7 15z",
  "M2 4h20L12 21zm4 0 6 10 6-10z",
];
function mark(id) {
  const index = Object.keys(names).indexOf(id);
  return (
    (index >= 0 ? index : [...id].reduce((x, c) => x + c.charCodeAt(0), 0)) %
    colors.length
  );
}
const hue = (id) => colors[mark(id)];
const model = (id) =>
  `<span class="model"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="${hue(id)}"><path d="${marks[mark(id) % marks.length]}"/></svg>${names[id] || id}</span>`;
const pct = (n, k = 2) => (100 * n).toFixed(k) + "%";
const pp = (n, k = 2) => (n > 0 ? "+" : "") + (100 * n).toFixed(k) + " pp";
const range = (x, unit = "%") =>
  x.map((v) => (v * 100).toFixed(2)).join(" – ") + unit;
const num = (n) => n.toLocaleString("en-US");
const tags = {
  datapoint: "Datapoint AI",
  rapidata: "Rapidata",
  historical: "VideoGen-RewardBench",
};
const sources = {
  datapoint: "datapointai/text-to-video-human-preferences-326k",
  rapidata: "Rapidata/text-to-video-human-preferences-823k",
  historical: "KlingTeam/VideoGen-RewardBench",
};
const url = (k) => "https://huggingface.co/datasets/" + sources[k];
const main = $("main");
let data,
  study = "datapoint",
  partition = "validation",
  order = "utility",
  desc = true,
  query = "",
  topic = "panels",
  panel = "half_disjoint",
  power = 1;
function modal(title, markup) {
  $("#details").innerHTML = `<h2 id="dialogTitle">${title}</h2>${markup}`;
  if (!$("dialog").open) $("dialog").showModal();
  $("dialog").scrollTop = 0;
}
$("#close").onclick = () => $("dialog").close();
$("dialog").onclick = (e) => {
  if (e.target === $("dialog")) {
    const r = e.target.getBoundingClientRect();
    if (
      e.clientX < r.left ||
      e.clientX > r.right ||
      e.clientY < r.top ||
      e.clientY > r.bottom
    )
      e.target.close();
  }
};
function methods() {
  modal(
    "How to read the results",
    `<p>Training selects a single fixed generator. Validation describes new prompt families already inspected in development. Each leaderboard is specific to one benchmark and criterion.</p>${Object.entries(
      tags,
    )
      .map(
        ([k, t]) =>
          `<h3><a href="${url(k)}">${t} ${icon("up", 14)}</a></h3><p>${data.studies[k].criterion}. ${data.studies[k].definition} ${k === "historical" ? "Win, tie and loss receive 1, ½ and 0." : "Even splits retain half the votes."}</p>`,
      )
      .join(
        "",
      )}<h3>Uncertainty</h3><p>Intervals resample complete prompt groups 5,000 times. They describe each generator separately, conditional on clips and judges. The same groups feed every row. Training estimates reuse the selection data. Six Rapidata validation groups provide particularly limited precision.</p><a href="#methodology">Full methodology</a> · <a href="report.md">Technical report</a> · <a href="sources.txt">Attribution and licenses</a>`,
  );
}
function guide(i = 0) {
  const v = data.studies.datapoint.validation,
    x = data.explorer;
  const steps = [
    [
      "Which generator should we use?",
      "You have a script and a choice of video models. Could the words in that script tell you which model people would prefer before you render anything?",
      "#benchmarks",
      "See the experiment",
    ],
    [
      "Many votes, fewer stories",
      `In one study, people cast ${num(v.votes)} validation votes on ${v.prompts} prompts. Related prompts form just ${v.groups} groups. More votes on the same clips tell us little about a new scene.`,
      "#leaders",
      "Browse the studies",
    ],
    [
      "Predict a choice",
      "FrameBench learns from pairs of clips. It estimates which generator a viewer would favor, then ranks generators. The test is whether that helps more than always picking the training winner.",
      "#methodology",
      "How scoring works",
    ],
    [
      "Try the historical model",
      "Rank a scene in your browser. For a benchmark example, reveal the judges’ choices afterwards. Edit the prompt to run your own prediction. The model ranks existing generator versions without creating a video.",
      "#playground",
      "Try a prompt",
    ],
    [
      "Better forecasts, same hard decision",
      `MiniLM slightly improved vote prediction over a model that ignored text. It switched away from Seedance on ${x.semantic.switches} of ${v.prompts} prompts. Only one switch helped. We deferred further modeling until we have more independent examples.`,
      "#research",
      "Examine the evidence",
    ],
    [
      "Keep the answer separate",
      "The Python workbench saves each prediction before looking up the result. Use the same ID to retrieve a decision from the command line, the HTTP service or an MCP client.",
      "#developers",
      "Trace a decision",
    ],
    [
      "Reproduce the historical result",
      "The open-source release includes the frozen historical model, tests and setup guide. This site uses a checked browser implementation. Contemporary examples are recorded because those models stay private.",
      git,
      "View the project on GitHub",
    ],
  ];
  const [title, body, href, link] = steps[i];
  modal(
    title,
    `<section class="walk"><small>FrameBench · ${i + 1} of ${steps.length}</small><div class="progress" aria-hidden="true">${steps.map((_, j) => '<i class="' + (j <= i ? "seen" : "") + '"></i>').join("")}</div><p>${body}</p><a href="${href}">${link} ${icon(href === git ? "up" : "next", 14)}</a><div class="spread"><button class="outline" id="back">${i ? "Back" : "Skip tour"}</button><button class="primary outline" id="forward">${i === steps.length - 1 ? "Finish" : "Next"} ${icon("next", 16)}</button></div></section>`,
  );
  $("#dialogTitle").tabIndex = -1;
  $("#dialogTitle").focus({ preventScroll: true });
  $("#back").onclick = () => (i ? guide(i - 1) : $("dialog").close());
  $("#forward").onclick = () =>
    i + 1 < steps.length ? guide(i + 1) : $("dialog").close();
}
function home() {
  const demo = data.demo,
    ids = Object.keys(demo.scores).sort(
      (a, b) => demo.scores[b] - demo.scores[a],
    );
  main.innerHTML = `<section class="hero">
 <div class="sky"></div><div class="intro">
 <button class="news" id="guide" aria-haspopup="dialog"><b>Tour</b> Explore FrameBench in 60 seconds ${icon("chev", 14)}</button>
 <h1>Which video model<br>do people <em>prefer?</em></h1>
 <p>FrameBench tests whether reading a prompt helps<br class="wide"> choose a video generator people prefer.</p>
 <div class="actions"><a class="primary" href="#benchmarks">See benchmarks ${icon("next", 18)}</a><a class="ghost" href="#playground">${icon("film", 17)} Try a prompt</a></div>
 </div>
 <div class="glass" id="demo"><article class="demo">
 <div class="still"><span>${icon("film")} Concept illustration</span><div><small>Creative prompt</small><p>${demo.prompt}</p></div></div>
 <div class="forecast"><div class="spread"><small><i></i> Recorded prediction</small><span>MiniLM</span></div>
 <h2>Predicted vote share</h2>
 <div class="choices" id="predictions">${ids.map((id, i) => `<div ${i > 3 ? "hidden" : ""}>${model(id)}<div class="track"><i style="--w:${pct(demo.scores[id])};--tone:${hue(id)}"></i></div><b>${pct(demo.scores[id])}</b></div>`).join("")}</div>
 <button id="expand" aria-controls="predictions" aria-expanded="false">Show all ${ids.length} models ${icon("down", 14)}</button></div>
 </article></div>
 <p class="caption">Saved prediction for one brief · Average against ${ids.length - 1} others · No human votes for this example <a href="${git}/blob/v0.2.0/${demo.source}">Source ${icon("up", 13)}</a></p>
 </section>
 <section class="below wrap"><small>Research finding &nbsp; / &nbsp; Datapoint AI</small><h2>Does a different prompt<br>need a different model?</h2>
 <p>On validation, a model that reads for meaning changed only ${data.explorer.semantic.switches} of ${data.studies.datapoint.validation.prompts} choices compared with always picking Seedance 2.5. Only one change helped. We found no reliable improvement.</p>
 <a class="textLink" href="#research" data-switch>Inspect the switches ${icon("next")}</a></section>
 <div class="wrap tour"><small>Inside the project · Open-source ML research</small><h2>Explore FrameBench in three steps</h2><div class="definitions">
 ${[
   [
     "playground",
     "Try the model",
     "Change a word in a prompt. See if the historical router changes its pick.",
   ],
   [
     "benchmarks",
     "Check the evidence",
     "Compare text-based strategies with a single choice learned from training.",
   ],
   [
     "developers",
     "See the engineering",
     "Follow a decision through the Python service, SQLite and four MCP tools.",
   ],
 ]
   .map(
     ([key, t, b], i) =>
       `<a href="#${key}"><small>0${i + 1}</small><h3>${t} ${icon("next")}</h3><p>${b}</p></a>`,
   )
   .join("")}</div></div>`;
  $("#guide").onclick = () => guide();
  $("#expand").onclick = (e) => {
    const div = $(".choices");
    const all = div.classList.toggle("all");
    e.currentTarget.setAttribute("aria-expanded", String(all));
    [...div.children].forEach((el, i) => (el.hidden = i > 3 && !all));
    e.currentTarget.innerHTML =
      (all ? "Show fewer" : "Show all " + ids.length + " models") +
      icon("down");
    if (!all) $("#demo").scrollIntoView({ block: "center" });
  };
  $("[data-switch]").onclick = () => {
    topic = "switches";
  };
}
function board() {
  const b = data.studies[study],
    part = b[partition];
  main.innerHTML = `<div class="wrap analytics"><div class="spread mast"><div><small class="kicker">${icon("film", 17)} Text to video</small><h1>Video model leaderboard</h1></div>
 <button class="outline" data-method>${icon("book")} Methodology</button></div>
 <p class="lede">Higher scores mean people preferred a generator more often against this field. “Fixed” marks the training winner. Validation rankings describe a different set of prompts. Compare only within one study.</p>
 <div class="datasets">${Object.entries(tags)
   .map(
     ([id, t]) =>
       `<button data-key="${id}" aria-pressed="${id === study}">${t} <span>${data.studies[id][partition].rows.length}</span></button>`,
   )
   .join("")}</div>
 <div class="toolrow"><div class="segment" aria-label="Evaluation partition">${["validation", "train"].map((id) => `<button data-part="${id}" aria-pressed="${partition === id}">${id === "train" ? "Training" : "Validation"}</button>`).join("")}</div>
 <label class="find">${icon("search", 17)}<input type="search" placeholder="Search models" aria-label="Search models"></label>
 <button class="outline export" id="csv">${icon("download")} CSV</button></div>
 <div class="support"><b>${b.criterion}</b><span>${part.prompts} prompts</span><span>${part.groups} groups</span><span>${num(part.votes ?? part.comparisons)} ${part.votes ? "votes" : "judgments"}</span></div>
 <div class="board" role="region" aria-label="Ranked generator utilities"><div class="row headings"><button data-sort="rank" aria-label="Sort by rank">#</button><button data-sort="id">Generator ${icon("sort", 14)}</button>
 <button data-sort="utility">Average preference ${icon("sort", 14)}</button>
 <button data-sort="utility">Share ${icon("sort", 14)}</button>
 <span>95% interval</span><button data-sort="move" title="Training rank minus validation rank">Rank shift ${icon("sort", 14)}</button></div>
 <div id="rows"></div></div>
 <p id="count" role="status"></p>
 <p class="note">${icon("info")} <span>${b.definition} Bars start at zero and end at 100%. Whiskers show 95% confidence intervals from resampling related prompts together. Rank shift is the change from training to validation. A positive value means a better validation rank. ${study === "rapidata" ? "Only six validation groups. Interpret intervals cautiously." : ""}</span></p>
 <p class="citation">Descriptive development results · <a href="${url(study)}">${tags[study]} ${icon("up", 12)}</a> · <a href="sources.txt">Source notes</a></p></div>`;
  $(".find input").value = query;
  $(".find input").oninput = (e) => {
    query = e.target.value;
    renderRows();
  };
  $("#csv").onclick = exportCsv;
  renderRows();
}
function sortedRows() {
  const b = data.studies[study];
  const ranked = (p) =>
    [...b[p].rows].sort(
      (a, b) => b.utility - a.utility || a.id.localeCompare(b.id),
    );
  const rank = (p, id) => ranked(p).findIndex((x) => x.id === id) + 1;
  return ranked(partition)
    .map((r, i) => ({
      ...r,
      rank: i + 1,
      move: rank("train", r.id) - rank("validation", r.id),
    }))
    .filter((r) =>
      (r.id + " " + (names[r.id] || ""))
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
    )
    .sort(
      (a, b) =>
        (desc ? -1 : 1) *
        (order === "id"
          ? (names[a.id] || a.id).localeCompare(names[b.id] || b.id)
          : a[order] - b[order]),
    );
}
function renderRows(animate = false) {
  const previous = new Map(
    [...document.querySelectorAll(".result")].map((r) => [
      r.dataset.arm,
      r.getBoundingClientRect().top,
    ]),
  );

  const b = data.studies[study],
    rows = sortedRows();
  $("#rows").innerHTML =
    rows
      .map(
        (
          r,
        ) => `<button class="row result" data-arm="${r.id}" style="--tone:${hue(r.id)}" title="${r.id} · ${pct(r.utility)} · 95% interval ${range(r.ci95)} · Open details">
 <span class="rank">${r.rank}</span>
 <span class="cell">${model(r.id)}${r.id === b.fixed ? '<strong title="Training-selected fixed generator">Fixed</strong>' : ""}</span>
 <span class="track"><i style="--w:${pct(r.utility)}"></i><span class="whisker" style="left:${pct(r.ci95[0])};width:${pct(r.ci95[1] - r.ci95[0])}"></span></span>
 <b>${pct(r.utility)}</b><span class="ci">${range(r.ci95)}</span>
 <span class="change ${r.move > 0 ? "positive" : r.move < 0 ? "negative" : ""}">${r.move === 0 ? "—" : (r.move > 0 ? "↑ " : "↓ ") + Math.abs(r.move)}</span>
 </button>`,
      )
      .join("") || "<p>No matches in this cohort. Try a different name.</p>";
  $("#count").textContent =
    rows.length +
    " of " +
    b[partition].rows.length +
    " generators · Fixed = selected on training · Select a row to inspect";
  $("#csv").disabled = !rows.length;
  document.querySelectorAll("[data-sort]").forEach((b) => {
    const active = b.dataset.sort === order;
    b.setAttribute(
      "aria-label",
      (b.innerText === "#" ? "Rank" : b.innerText) +
        (active ? (desc ? ", descending" : ", ascending") : ""),
    );
    if (b.querySelector("svg"))
      b.querySelector("svg").outerHTML = active
        ? icon("down", 14)
        : icon("sort", 14);
    b.classList.toggle("asc", active && !desc);
  });
  if (animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const items = [...document.querySelectorAll(".result")].map((el) => [
      el,
      previous.get(el.dataset.arm) - el.getBoundingClientRect().top,
    ]);
    for (const [el, dist] of items) {
      if (!dist) continue;
      el.animate(
        [{ transform: "translateY(" + dist + "px)" }, { transform: "none" }],
        { duration: 380, easing: "cubic-bezier(.2,.7,.2,1)" },
      );
    }
  }
}
function arm(id) {
  const b = data.studies[study];
  modal(
    model(id),
    `<p>${tags[study]} · ${b.criterion} · <code>${id}</code></p>
 ${PARTS.map((k) => {
   const p = b[k],
     r = p.rows.find((x) => x.id === id);
   return `<h3>${k === "train" ? "Training" : "Validation"} · ${pct(r.utility)}</h3><p>95% interval ${range(r.ci95)}<br>${p.prompts} prompts in ${p.groups} groups · ${p.opponents} opponents per prompt</p>`;
 }).join("")}
 <p>${id === b.fixed ? "Training selected this generator as the fixed policy." : "The training-selected fixed policy uses " + (names[b.fixed] || b.fixed) + "."} Ranking first on validation is a descriptive observation.</p><button class="outline" data-method>How scoring works ${icon("next")}</button><a class="textLink" href="#compare" data-versus="${id}">Compare this generator ${icon("next")}</a>`,
  );
}
const PARTS = ["train", "validation"];
function exportCsv() {
  const s = data.studies[study],
    p = s[partition];
  const rows = [
    [
      "dataset",
      "partition",
      "criterion",
      "rank",
      "id",
      "utility_fraction",
      "ci95_low",
      "ci95_high",
      "fixed",
      "validation_rank_gain",
      "prompts",
      "groups",
      "comparisons",
      "votes",
      "opponents",
      "definition",
      "interval",
      "seed",
      "source",
      "sha256",
      "credit",
      "license",
      "terms",
    ],
    ...sortedRows().map((x) => [
      study,
      partition,
      s.criterion,
      x.rank,
      x.id,
      x.utility,
      ...x.ci95,
      x.id === s.fixed,
      x.move,
      p.prompts,
      p.groups,
      p.comparisons,
      p.votes ?? "",
      p.opponents,
      s.definition,
      s.interval,
      s.seed,
      p.source,
      p.sha256,
      "FrameBench aggregate from " + url(study),
      study === "datapoint" ? "CC BY 4.0" : "Apache-2.0",
      study === "datapoint"
        ? "https://creativecommons.org/licenses/by/4.0/"
        : "https://www.apache.org/licenses/LICENSE-2.0",
    ]),
  ];
  const raw = rows
    .map((row) =>
      row.map((v) => '"' + String(v).replaceAll('"', '""') + '"').join(","),
    )
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([raw], { type: "text/csv" }));
  a.download = "framebench-" + study + "-" + partition + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const topics = {
  panels: ["split", "Oracle gap"],
  categories: ["grid", "Specialization"],
  switches: ["layers", "Switches"],
  power: ["bars", "Power"],
};
const experiments = {
  full_gap: [
    "All ten votes",
    "Pick and score on all ten votes. The winner has the advantage of seeing every recorded result.",
  ],
  half_in_sample: [
    "Same panel",
    "Choose the winner with five votes per matchup. Reuse those five votes to score that choice.",
  ],
  half_disjoint: [
    "Disjoint panels",
    "Pick a winner with five votes. Score it on the other five votes for the same clips.",
  ],
};
function research() {
  const v = data.studies.datapoint.validation;
  main.innerHTML = `<section class="wrap study"><small class="kicker">${icon("book", 17)} Research &nbsp; / &nbsp; Phase 7A</small>
 <h1>Can a router beat a fixed model?</h1>
 <p class="lede">A router chooses which model to use before making a video. We tested why that strategy struggled to beat always choosing Seedance 2.5.</p>
 <div class="support"><b>Datapoint AI</b><span>Validation</span><span>${v.prompts} prompts</span><span>${v.groups} groups</span><span>${num(v.votes)} votes</span></div>
 <div class="datasets" id="topics">${Object.entries(topics)
   .map(
     ([id, [symbol, label]]) =>
       `<button data-topic="${id}" aria-pressed="${id === topic}">${icon(symbol, 17)} ${label}</button>`,
   )
   .join("")}</div>
 <article id="finding"></article>
 <div class="researchFoot"><p>We paused adaptive routing research. A new experiment needs more independent prompts and repeated generations.</p>
 <a href="report.md" download>${icon("download")} Technical report</a><button data-method>${icon("book")} Methodology</button></div></section>`;
  finding();
}
const tasks = {
  ads_product: "Ads & products",
  cinematic_camera: "Camera movement",
  human_motion: "Human motion",
  multi_subject_interaction: "Multiple subjects",
  permanence_state: "Object permanence",
  physics_causality: "Physics",
  stylized_animation: "Stylized animation",
  text_in_video: "Text in video",
};
function finding() {
  const x = data.explorer,
    p = x.panels,
    s = x.semantic,
    v = data.studies.datapoint.validation;
  let visual, title, copy, result, takeaway;
  if (topic === "panels") {
    title = "The oracle gap";
    copy = `The “oracle” picks the best clip after seeing all the votes. It scored ${pct(p.oracle.mean)} against ${pct(p.fixed.mean)} for Seedance 2.5. What happens when we use separate votes to pick the winner and score it?`;
    result = `<b>${pp(p.half_optimism.mean)}</b> from reusing votes`;
    takeaway = `Reusing five votes inflated the measured advantage. This paired difference uses unrounded estimates (95% interval ${range(p.half_optimism.ci95, " pp")}). The two panels picked the same winner ${pct(p.half_agreement.mean)} of the time. Both saw the same clips, so generation randomness remains unresolved. How much a prompt router can recover remains unknown.`;
    visual = `<div class="plot">
 <div class="spread"><h3>Gain over Seedance</h3><span>Percentage points (pp)</span></div>
 <div class="axis">${[0, 5, 10, 15, 20].map((i) => `<span style="left:${5 * i}%">${i}</span>`).join("")}</div>
 ${Object.keys(experiments)
   .map(
     (
       id,
       i,
     ) => `<button class="plotRow" title="95% paired interval ${range(p[id].ci95, " pp")}" data-panel="${id}" aria-pressed="${id === panel}" style="--tone:${["#73849e", "#3865ef", "#109784"][i]}">
 <span class="spread"><span>${experiments[id][0]}</span><b>${pp(p[id].mean)}</b></span><span class="lane"><i style="--w:${pct(5 * p[id].mean)}"></i><span class="whisker" style="left:${pct(5 * p[id].ci95[0])};width:${pct(5 * (p[id].ci95[1] - p[id].ci95[0]))}"></span></span></button>`,
   )
   .join("")}
 <div class="legend"><span class="key"></span> 95% paired group interval · Select a bar</div></div>
 <div class="diagram" aria-live="polite"><small>Vote assignment per matchup</small>
 ${["Choose", "Score"].map((l, i) => `<div class="ballot"><b>${l}</b>${Array.from({ length: 10 }, (_, j) => `<i class="${panel === "full_gap" ? "both" : i === 1 && panel === "half_disjoint" ? (j >= 5 ? "green" : "") : j < 5 ? "blue" : ""}"></i>`).join("")}</div>`).join("")}
 <h3>${experiments[panel][0]}</h3><p>${experiments[panel][1]}</p>
 <span>95% interval &nbsp; ${range(p[panel].ci95, " pp")}</span></div>`;
  } else if (topic === "categories") {
    const same = x.categories.filter(
      (c) => c.train.winner === c.validation.winner,
    ).length;
    title = "Do category winners repeat?";
    copy =
      "Compare the best average generator in each task on training and validation. Numbers in parentheses count prompt groups. Training uses " +
      data.studies.datapoint.train.prompts +
      " prompts in " +
      data.studies.datapoint.train.groups +
      " groups.";
    result = `<b>${same} of ${x.categories.length}</b> task winners repeated`;
    takeaway =
      "Only stylized animation kept its leader. Families can appear in multiple categories within a split. Small samples and selecting the best generator after seeing outcomes make these comparisons exploratory.";
    visual = `<div class="tasks"><div><b>Creative task</b><b>Training</b><b>Validation</b></div>${x.categories.map((c) => `<div class="${c.train.winner === c.validation.winner ? "match" : ""}"><strong>${tasks[c.task]}</strong>${PARTS.map((k) => `<span>${model(c[k].winner)} (${c[k].groups})</span>`).join("")}</div>`).join("")}</div>`;
  } else if (topic === "switches") {
    title = "Three changes of mind";
    copy = `MiniLM chose Seedance 2.5 on ${v.prompts - s.switches} prompts. On the other ${s.switches}, one switch helped and two hurt. Each tile is one prompt, grouped by outcome without revealing individual records.`;
    result = `<b>${pp(s.max_abstention_gain, 4)}</b> maximum gain from blocking bad switches`;
    takeaway = `Even keeping only favorable switches with perfect hindsight would barely improve on Seedance. This ceiling applies only to vetoing these saved decisions. It says little about other ways to choose a generator.`;
    visual = `<div class="plot"><h3>MiniLM choices · ${v.prompts} prompts</h3><div class="tiles">${Array.from({ length: v.prompts }, (_, i) => `<i>${i < v.prompts - s.switches ? "" : i < v.prompts - s.worse ? "+" : "−"}</i>`).join("")}</div><p>Unchanged ${v.prompts - s.switches} &nbsp; · &nbsp; Better +${s.better} &nbsp; · &nbsp; Worse −${s.worse}</p></div>
 <div class="diagram"><small>Group utility</small><h3>MiniLM &nbsp; ${pct(s.utility)}</h3><h3>Fixed &nbsp; ${pct(p.fixed.mean)}</h3><p>Paired difference ${pp(s.delta, 3)}<br>95% interval ${range(s.ci95, " pp")}</p></div>`;
  } else {
    const m = x.power[power],
      t = data.studies.datapoint.train;
    title = "Votes aren’t independent prompts";
    copy = `The two development splits hold ${num(t.votes + v.votes)} eligible votes in just ${t.groups + v.groups} prompt groups. Power is the chance of detecting a real gain. How many new groups would it take to spot a one-point improvement?`;
    result = `<b>${num(m.n80)}</b> groups at ${(m.sd * 100).toFixed()} pp SD`;
    takeaway =
      "Planning scenario only. A normal approximation assumes independent groups, fixed policies and a positive lower two-sided 95% limit. Rare switches and shared judges can make it optimistic. This estimates power to exclude zero, separate from any practical threshold.";
    visual = `<div class="plot"><h3>Groups for 80% power</h3><p>Choose how much the gain might vary across groups. SD means standard deviation, measured in percentage points.</p>${x.power.map((o, i) => `<button class="plotRow" data-power="${i}" aria-pressed="${i === power}" style="--tone:#3865ef"><span class="spread">${(100 * o.sd).toFixed()} pp SD <b>${num(o.n80)}</b></span><span class="lane"><i style="--w:${pct(o.n80 / 1800)}"></i></span></button>`).join("")}</div><div class="diagram"><small>With ${m.groups} groups</small><h3>${pct(m.probability, 1)} power</h3><p>For a true +1 pp gain. The effect detectable with 80% power is ${pp(m.mde80)} under this scenario.</p></div>`;
  }
  $("#finding").innerHTML =
    `<h2>${title}</h2><p class="copy">${copy}</p><div class="figure ${topic}">${visual}</div><div class="take"><h3>${result}</h3><p>${takeaway}</p></div>
 <details><summary>Source and calculation</summary><p>${topic === "panels" ? `Randomly allocate ten binary votes to two sets of five within each of 91 matchups per prompt. Swap their roles and average ${x.repeats} random allocations. No new annotations or independent generations. ` : ""} ${x.method} ${topic === "power" ? "The power scenarios use a normal approximation, not bootstrap inference." : ""} Detailed sources, units and limits in the <a href="report.md">report</a> and <a href="sources.txt">source notes</a>.</p></details>`;
}
function menu() {
  const hash = location.hash.slice(1);
  const page = Object.hasOwn(nav, hash) ? hash : "overview";
  if ($("dialog").open) $("dialog").close();
  main.onclick = null;

  document.body.className = page;
  $("header").innerHTML = `<div class="navwrap">${brand}<nav>${Object.entries(
    nav,
  )
    .map(
      ([k, title]) =>
        `<a href="#${k}" ${page === k ? 'aria-current="page"' : ""}>${title}</a>`,
    )
    .join("")}</nav>
 <a class="source" href="${git}">GitHub ${icon("up")}</a><button class="burger" aria-label="Toggle navigation" aria-expanded="false">${icon("menu", 23)}</button></div>`;
  $("footer").innerHTML =
    `<div class="wrap">${brand}<p>Open-source ML research · Offline benchmark data</p><a href="sources.txt">Credits & licenses</a></div>`;
  document.title = nav[page] + " · FrameBench";
  if (page === "leaders") board();
  else if (page === "research") research();
  else if (page === "overview") home();
  else pages[page === "methodology" ? "method" : page]();
  main.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}
document.addEventListener("click", (e) => {
  const el = e.target.closest("button,a");
  if (el?.classList.contains("skip")) {
    e.preventDefault();
    main.focus();
    return;
  }
  if (!el) return;
  const a = el.dataset;
  const burger = $(".burger");
  if (el === burger) {
    const open = $("nav").classList.toggle("open");
    burger.setAttribute("aria-expanded", open);
    if (open) $("nav a").focus();
    return;
  }
  $("nav")?.classList.remove("open");
  burger?.setAttribute("aria-expanded", "false");
  if (el.matches('dialog a[href^="#"]')) $("dialog").close();
  if (el.hash && el.hash === location.hash) window.scrollTo(0, 0);
  if ("method" in a) methods();
  if (a.versus) pages.compareWith(a.versus);
  if (a.key || a.part) {
    study = a.key || study;
    pages.resetPair();
    partition = a.part || partition;
    query = "";
    order = "utility";
    desc = true;
    board();
    $(
      a.key ? '[data-key="' + study + '"]' : '[data-part="' + partition + '"]',
    ).focus({ preventScroll: true });
  }
  if (a.sort) {
    desc = order === a.sort ? !desc : a.sort === "utility" || a.sort === "move";
    order = a.sort;
    renderRows(true);
  }
  if (a.arm) arm(a.arm);
  if (a.topic) {
    topic = a.topic;
    research();
    $('[data-topic="' + topic + '"]').focus({ preventScroll: true });
  }
  if (a.panel || a.power) {
    panel = a.panel || panel;
    if (a.power) power = Number(a.power);
    finding();
    $(
      a.panel ? '[data-panel="' + panel + '"]' : '[data-power="' + power + '"]',
    ).focus({ preventScroll: true });
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && $("nav.open")) {
    $(".burger").click();
    $(".burger").focus();
  }
});
window.addEventListener(
  "scroll",
  () => $("header").classList.toggle("stuck", scrollY > 12),
  { passive: true },
);
Promise.all(
  ["evidence", "analysis"].map(async (k) =>
    (await fetch(k + ".v1.json")).json(),
  ),
)
  .then(([d, analysis]) => {
    if (d.schema !== 1 || analysis.schema !== 1)
      throw Error("Unsupported snapshot");
    data = d;
    pages = createPages({
      data,
      analysis,
      icon,
      model,
      names,
      hue,
      pct,
      pp,
      range,
      num,
      tags,
      url,
      tasks,
      git,
      getStudy: () => study,
      choose: (k) => {
        study = k;
        partition = "validation";
        query = "";
        order = "utility";
        desc = true;
      },
    });
    menu();
    window.addEventListener("hashchange", menu);
  })
  .catch((err) => {
    console.error(err);
    main.innerHTML =
      '<div class="wrap study" role="alert"><h1>Research data unavailable</h1><p>Check that the complete site is served over HTTP, then reload this page.</p><button class="outline" id="reload">Reload data</button></div>';
    $("#reload").onclick = () => location.reload();
  });
