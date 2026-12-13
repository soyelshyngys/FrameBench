"use strict";
const el = (id) => document.getElementById(id);
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]),
  );
const num = (x) => x == null ? "Unavailable" : Number(x).toFixed(4);
const pct = (x) => (100 * x).toFixed(2) + "%";
const sign = (x, d = 4) => (x > 0 ? "+" : "") + x.toFixed(d);
const provenance = (obj) =>
  `<details><summary>Provenance</summary><pre>${
    esc(JSON.stringify(obj, null, 2))
  }</pre></details>`;
const state = {
  page: "replay",
  source: "historical",
  policy: "lexical",
  cases: [],
  all: false,
  cachedOnly: false,
  available: new Set(),
  selected: null,
  search: "",
  prompt: "",
  run: null,
  seq: 0,
  study: null,
};
const pages = {
  replay: [
    "Benchmark replay",
    "Routing v1 · Development",
    "Compare the frozen policies on a validation prompt, then reveal its recorded judgments.",
  ],
  new: [
    "New prompt",
    "Routing v1 · Experimental prediction",
    "Run the frozen lexical policy on your own text among the supported historical generators.",
  ],
  study: [
    "Final study results",
    "Routing v1 · Completed evaluation",
    "Read the archived test predictions and the registered primary, secondary, and supporting results.",
  ],
  history: [
    "Run history",
    "Local decisions",
    "Open a saved run to review its original decision and reveal status.",
  ],
};
async function api(path, body) {
  const res = await fetch(
    path,
    body === undefined ? {} : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Local request failed.");
  return data;
}
function err(e) {
  el("error").textContent = e.message;
  el("error").hidden = false;
}
function guard(fn) {
  return async (e) => {
    try {
      await fn(e);
    } catch (x) {
      err(x);
    }
  };
}
function header(page) {
  state.seq++;
  state.page = page;
  state.run = null;
  el("error").hidden = true;
  ["title", "scope", "subtitle"].forEach((id, i) =>
    el(id).textContent = pageHeading(page)[i]
  );
  document.querySelectorAll("nav button").forEach((b) => {
    if (b.dataset.page === page) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  el("workspace").setAttribute("aria-busy", "false");
}
async function navigate(page) {
  header(page);
  const seq = state.seq;
  el("workspace").textContent = "Loading…";
  if (state.source !== "historical" && page === "study") {
    const result = await api("/api/" + state.source + "/study");
    if (seq === state.seq) researchResults(result);
    return;
  }
  const modern = state.source === "datapoint";
  if (modern && page !== "history") {
    state.status = await api("/api/datapoint/status");
    if (seq !== state.seq) return;
    if (!state.status.models.available || (page === "replay" && !state.status.replay.available)) {
      el("workspace").textContent = state.status.models.reason || state.status.replay.reason;
      return;
    }
  }
  if (page === "replay") {
    const [cases, available] = await Promise.all([
      api(modern ? "/api/datapoint/cases" : "/api/cases" + (state.all ? "?all=1" : "")),
      modern ? [] : api("/api/cases/available"),
    ]);
    if (seq !== state.seq) return;
    state.cases = cases;
    state.available = new Set(available);
    if (!cases.some((c) => c.case_id === state.selected)) {
      state.selected = cases[0]?.case_id;
    }
    el("workspace").innerHTML =
      `<div class="layout"><aside class="panel"><div class="railhead"><div class="spread"><h2>Case library</h2><span class="tag" id="case-count"></span></div>
   <input id="find" type="search" aria-label="Search validation prompts" placeholder="Search prompts…"><label class="small"><input id="all" type="checkbox" ${
        state.all ? "checked" : ""
      }> Include incomplete slates</label><label class="small"><input id="available" type="checkbox"> Clips available</label></div><div class="case-list" id="list"></div></aside><section id="focus"></section></div>`;
    if (modern) {
      el("available").parentElement.hidden = true;
      el("all").parentElement.hidden = true;
    }
    el("available").checked = state.cachedOnly;
    el("available").onchange = (e) => {
      state.cachedOnly = e.target.checked;
      caseList();
    };
    el("find").value = state.search;
    el("find").oninput = (e) => {
      state.search = e.target.value;
      caseList();
    };
    el("all").onchange = guard(async (e) => {
      state.all = e.target.checked;
      await navigate("replay");
    });
    caseList();
    caseFocus();
  } else if (page === "new") {
    el("workspace").innerHTML =
      `<section class="case-panel"><div class="prompt-box"><label for="draft"><h2>Creative prompt</h2></label><textarea id="draft" placeholder="Describe the scene, subject and motion…"></textarea><p class="subtle">A blank or entirely out-of-vocabulary prompt uses the frozen generator intercepts.</p></div><div id="choices" class="decision-box"></div></section><section id="assessment"></section>`;
    if (modern) {
      el("draft").maxLength = 16000;
      el("draft").nextElementSibling.textContent = "Enter a scene in your own words. Your prompt and decision stay in local history.";
    }
    el("draft").value = state.prompt;
    el("draft").oninput = (e) => {
      state.seq++;
      state.prompt = e.target.value;
      state.run = null;
      choices();
    };
    choices();
  } else if (page === "history") {
    const runs = (await api("/api/runs")).filter(r => r.study === state.source);
    if (seq !== state.seq) return;
    el("workspace").innerHTML =
      `<div class="layout"><section class="panel pad"><h2>Saved runs</h2><div class="case-list">${
        runs.length
          ? runs.map((r) =>
            `<button class="history-item" data-run="${esc(r.run_id)}"><small>${
              esc(new Date(r.created_at).toLocaleString())
            } · ${
              r.mode === "new"
                ? "New prompt"
                : r.revealed
                ? "Revealed"
                : "Sealed"
            }</small><span>${
              esc(r.prompt.slice(0, 80) || "(Empty prompt)")
            }</span></button>`
          ).join("")
          : "<p class='hint'>Saved decisions will appear here.</p>"
      }</div></section><section id="focus" class="stack"></section></div>`;
    el("workspace").querySelectorAll("[data-run]").forEach((b) =>
      b.onclick = guard(() => openRun(b.dataset.run))
    );
    if (runs.length) await openRun(runs[0].run_id);
  } else {
    const study = await api("/api/study");
    if (seq !== state.seq) return;
    state.study = study;
    studyView(study);
  }
}
function caseList() {
  const items = state.cases.filter((c) =>
    c.prompt.toLowerCase().includes(state.search.toLowerCase()) &&
    (!state.cachedOnly || state.available.has(c.case_id))
  );
  el("case-count").textContent = items.length + " of " + state.cases.length +
    " cases";
  if (!items.some((c) => c.case_id === state.selected)) {
    state.selected = items[0]?.case_id;
    state.run = null;
    state.seq++;
    caseFocus();
  }
  el("list").innerHTML =
    items.map((c) =>
      `<button class="case-row ${
        c.case_id === state.selected ? "active" : ""
      }" aria-pressed="${c.case_id === state.selected}" data-case="${
        esc(c.case_id)
      }"><span>${esc(c.prompt)}</span></button>`
    ).join("") || "<div class='empty'>No matching prompts.</div>";
  el("list").querySelectorAll("button").forEach((b) =>
    b.onclick = () => {
      state.seq++;
      state.selected = b.dataset.case;
      state.run = null;
      el("error").hidden = true;
      caseList();
      caseFocus();
    }
  );
}
function caseFocus() {
  const c = state.cases.find((c) => c.case_id === state.selected);
  if (!c) {
    el("focus").textContent = "No cases match these filters.";
    return;
  }
  el("focus").innerHTML =
    `<article class="case-panel"><div class="prompt-box"><div class="spread"><span class="over">Validation prompt</span><span class="tag">${
      c.complete ? "Complete slate" : "Incomplete slate"
    }</span></div><p class="prompt">${
      esc(c.prompt)
    }</p><details><summary>${c.generators.length} available ${state.source === "historical" ? "historical" : "benchmark"} generators</summary><p>${
      c.generators.map(esc).join(" · ")
    }</p></details></div><div id="choices" class="decision-box"></div></article><section id="assessment"></section>`;
  choices();
}
async function openRun(id) {
  const seq = ++state.seq;
  const r = await api("/api/runs/" + id);
  if (seq !== state.seq) return;
  state.run = r;
  el("focus").innerHTML =
    `<article class="case-panel"><div class="prompt-box"><span class="over">${
      r.decision.mode === "new" ? "New prompt" : "Validation replay"
    }</span><p class="prompt">${
      esc(r.decision.prompt || "(Empty prompt)")
    }</p></div><div id="choices" class="decision-box"></div></article><section id="assessment"></section>`;
  choices();
}
function choices() {
  if (state.source === "datapoint") return modernChoices();
  const r = state.run, d = r?.decision;
  el("choices").innerHTML = `<h2>Policy comparison</h2><div class="twocol">
 <div class="policy"><span class="over">Fixed policy</span><strong>${
    esc(d ? (d.fixed ?? "Unavailable") : "Training-selected")
  }</strong><p>${
    d && !d.fixed
      ? esc(d.fixed_generator) + " is absent from this case."
      : "One historical generator selected on training slates."
  }</p></div>
 <div class="policy experimental"><span class="over">Experimental lexical policy</span><strong>${
    esc(d ? d.lexical : "Prompt-conditioned")
  }</strong><p>${
    d
      ? "Top-ranked available historical generator."
      : "Ranks generators using the prompt’s frozen lexical features."
  }</p></div></div>
 ${
    d && d.fixed === d.lexical
      ? (d.mode === "benchmark"
        ? "<p class='note'>Both policies chose the same generator and refer to the same recorded clip.</p>"
        : "<p class='note'>Both policies chose the same generator.</p>")
      : ""
  }
 ${
    d && !d.retained_features
      ? "<p class='note'>Zero retained features. The lexical ranking uses its fitted generator intercepts.</p>"
      : ""
  }
 ${
    d && d.decisive_probability_lexical_over_fixed != null
      ? `<p class="small">Estimated probability of ${esc(d.lexical)} beating ${
        esc(d.fixed)
      } <b>given a decisive judgment</b>: ${
        pct(d.decisive_probability_lexical_over_fixed)
      }.</p>`
      : ""
  }
 ${
    d
      ? `<details><summary>Generator ranking and scores</summary><p class="subtle">Scores order the available candidates. They have no absolute quality or credit scale.</p><div class="table-wrap"><table><tr><th>Rank</th><th>Historical generator</th><th>Lexical score</th></tr>${
        d.ranking.map((g, i) =>
          `<tr><td>${i + 1}</td><td>${esc(g)}</td><td>${
            num(d.scores[g])
          }</td></tr>`
        ).join("")
      }</table></div></details>`
      : ""
  }
 ${d?.mode === "benchmark" ? '<section id="selected-media"></section>' : ""}
 <div class="actions">${
    !r
      ? "<button class='action' id='predict'>Predict and save decision</button>"
      : r.reveal_status === "sealed"
      ? "<button class='action' id='reveal'>Reveal recorded judgments</button><small>Decision saved</small>"
      : r.reveal_status === "no_recorded_outcome"
      ? "<strong>No recorded benchmark outcome</strong>"
      : "<small>Saved decision · Judgments revealed</small>"
  }</div>
 ${
    d && d.mode === "new"
      ? "<p class='subtle'>Experimental prediction among historical generators. No video was generated.</p>"
      : ""
  }
 ${
    d
      ? provenance({
        run_id: r.run_id,
        created_at: r.created_at,
        case_id: d.case_id,
        ...d.provenance,
      })
      : ""
  }`;
  if (el("predict")) {
    el("predict").onclick = guard(async (e) => {
      e.target.disabled = true;
      const seq = state.seq;
      try {
        const run = await api(
          "/api/runs",
          state.page === "new"
            ? { prompt: state.prompt }
            : { case_id: state.selected },
        );
        if (seq === state.seq) {
          state.run = run;
          choices();
        }
      } finally {
        e.target.disabled = false;
      }
    });
  }
  if (el("reveal")) {
    el("reveal").onclick = guard(async (e) => {
      e.target.disabled = true;
      const seq = state.seq;
      try {
        const run = await api("/api/runs/" + r.run_id + "/reveal", {});
        if (seq === state.seq) {
          state.run = run;
          el("choices").querySelector(".actions").innerHTML =
            "<small>Saved decision · Judgments revealed</small>";
          assessment(run);
        }
      } finally {
        e.target.disabled = false;
      }
    });
  }
  el("assessment").innerHTML = "";
  if (d?.mode === "benchmark") guard(() => selectedMedia(r))();
  if (r?.outcome) assessment(r);
}
async function selectedMedia(run) {
  const node = el("selected-media");
  const assets = await api("/api/runs/" + run.run_id + "/media");
  if (!node.isConnected) return;
  node.innerHTML =
    '<h3>Selected historical clips</h3><div class="media-grid">' +
    assets.map((a) => {
      const roles = a.policies.length === 2
        ? "Shared policy choice"
        : a.policies[0] === "fixed"
        ? "Fixed policy"
        : "Experimental lexical policy";
      const details = a.provenance
        ? "<details><summary>Clip provenance</summary><pre>" +
          esc(JSON.stringify(a.provenance, null, 2)) + "</pre></details>"
        : "";
      return '<article class="clip" data-clip="' + esc(a.clip_id) +
        '"><div class="spread"><b>' + esc(a.generator) + "</b><small>" + roles +
        "</small></div>" +
        (a.cached
          ? '<video controls playsinline preload="metadata" src="' +
            esc(a.url) + '" aria-label="' + esc(a.generator) +
            ' historical clip"></video><small class="media-duration"></small>' +
            details
          : "<small>Metadata only · " + esc(a.issue || "No local clip cached") +
            "</small>") +
        "</article>";
    }).join("") + "</div>";
  node.querySelectorAll("video").forEach((video) => {
    const label = video.parentNode.querySelector(".media-duration");
    function duration() {
      if (Number.isFinite(video.duration)) {
        label.textContent = video.duration.toFixed(2) +
          " s · Historical recording";
      }
    }
    video.addEventListener("loadedmetadata", duration);
    duration();
    video.addEventListener("error", () => {
      label.textContent = "This browser could not decode the local clip.";
    });
  });
}
function assessment(r) {
  const o = r.outcome;
  const target = el("assessment");
  target.innerHTML =
    `<div class="result"><span class="over">Historical replay</span><h2>Recorded judgments</h2>
 ${
      o.state === "complete"
        ? `<div class="twocol"><div class="stat"><span>Fixed · ${
          esc(r.decision.fixed)
        }</span><strong>${
          num(o.fixed_credit)
        }</strong></div><div class="stat"><span>Lexical · ${
          esc(r.decision.lexical)
        }</span><strong>${
          num(o.lexical_credit)
        }</strong></div></div><p>Difference in observed credit <b>${
          o.difference == null ? "Unavailable" : sign(o.difference)
        }</b></p>`
        : "<p>Incomplete slate. Recorded credit requires all 66 usable matchups.</p>"
    }
 <p class="subtle">${
      esc(o.scoring)
    } These are recorded human judgments on historical clips.</p>${
      provenance({
        case_id: o.case_id,
        group: o.group,
        partition: o.partition,
        source: o.source,
        sha256: o.source_sha256,
        revealed_at: r.revealed_at,
        clip_ids: o.clips,
      })
    }</div>`;
}
function studyView(s) {
  const p = s.pairs,
    sl = s.slates,
    primary = p.lexical_minus.group.head_to_head.accuracy,
    utility = sl.lexical_minus.fixed,
    prob = p.lexical_minus.prompt.bradley_terry.log_loss;
  const interval = (x, scale = 1, d = 4) =>
    x.ci95.map((v) => sign(v * scale, d)).join(" to ");
  const switches = sl.switches.map((r) =>
    `<tr><td><button data-pid="${esc(r.prompt)}" class="switch">${
      esc(s.test_cases.find((c) => c.case_id === r.prompt).prompt.slice(0, 65))
    }…</button></td><td>${esc(r.selected)}</td><td class="${
      r.delta < 0 ? "neg" : "pos"
    }">${sign(r.delta)}</td></tr>`
  ).join("");
  el("workspace").innerHTML =
    `<section class="stack"><div class="panel study-panel"><span class="over">Primary · Decisive preferences</span><h2>Group-macro accuracy</h2>
 <div class="spread"><div class="stat"><strong>${
      sign(primary.estimate * 100, 2)
    } pp</strong><span>Lexical minus head-to-head · 95% interval ${
      interval(primary, 100, 2)
    } pp</span></div><span class="tag bad">${
      p.primary_decision.success ? "Target met" : "Target missed"
    }</span></div>
 <p>Registered target: +${
      (s.primary_target * 100).toFixed(0)
    } percentage points with a paired lower bound above zero. ${p.coverage.comparisons.toLocaleString()} decisive comparisons · ${p.coverage.prompts} prompts · ${p.coverage.groups} groups.</p></div>
 <div class="twocol"><div class="panel study-panel"><span class="over">Secondary · Selection</span><h2>Observed slate utility</h2><div class="stat"><strong>${
      sign(utility.estimate)
    }</strong><span>Lexical minus fixed · Nominal 95% interval ${
      interval(utility)
    }</span></div><p>Positive estimate with uncertainty in both directions. ${sl.coverage.prompts} complete prompts in ${sl.coverage.groups} groups.</p></div>
 <div class="panel study-panel"><span class="over">Supporting · Probability</span><h2>Prompt-macro log loss</h2><div class="stat"><strong>${
      sign(prob.estimate)
    }</strong><span>Lexical minus Bradley–Terry · Nominal 95% interval ${
      interval(prob)
    }</span></div><p>Lower is better. Lexical ${
      num(p.views.prompt.lexical.log_loss.estimate)
    }; Bradley–Terry ${
      num(p.views.prompt.bradley_terry.log_loss.estimate)
    }. Same ${p.coverage.prompts} decisive-eligible prompts.</p></div></div>
 <div class="panel study-panel"><h2>Archived test predictions</h2><label for="testCase" class="subtle">Inspect any of the ${s.test_cases.length} frozen prompt decisions</label><select id="testCase">${
      s.test_cases.map((c) =>
        `<option value="${esc(c.case_id)}">${
          esc(c.prompt.slice(0, 110))
        }</option>`
      ).join("")
    }</select><section id="testDetail" class="detail-body"></section></div>
 <div class="panel study-panel"><h2>Every changed selection</h2><p class="hint">${sl.switch_counts.gains} gains · ${sl.switch_counts.losses} losses · ${sl.switch_counts.neutral} neutral on complete test slates.</p><div class="table-wrap"><table><tr><th>Test prompt</th><th>Lexical choice</th><th>Credit difference</th></tr>${switches}</table></div></div>
 <p class="subtle">This partition has been evaluated for routing v1. One recorded clip per prompt–generator cell; generation cost and latency were not measured.</p></section>`;
  el("testCase").onchange = guard(() => testDetail(el("testCase").value));
  el("workspace").querySelectorAll("[data-pid]").forEach((b) =>
    b.onclick = guard(async () => {
      el("testCase").value = b.dataset.pid;
      await testDetail(b.dataset.pid);
      el("testCase").scrollIntoView({ block: "center" });
    })
  );
  guard(() => testDetail(el("testCase").value))();
}
async function testDetail(pid) {
  const node = el("testDetail");
  const x = await api("/api/study/" + pid);
  if (!node.isConnected || el("testCase").value !== pid) return;
  const r = x.prediction;
  node.innerHTML = `<p class="prompt">${esc(x.prompt)}</p><p>Fixed <b>${
    esc(r.selected.fixed)
  }</b> · Experimental lexical <b>${esc(r.selected.lexical)}</b></p>
 <details><summary>Saved ranking and decisive matchup probabilities</summary><p>${
    r.rankings.lexical.map(esc).join(" › ")
  }</p><table><tr><th>Candidate A</th><th>Candidate B</th><th>P(A wins | decisive)</th></tr>${
    x.pairs.map(([a, b], i) =>
      `<tr><td>${esc(a)}</td><td>${esc(b)}</td><td>${
        pct(r.p_a.lexical[i])
      }</td></tr>`
    ).join("")
  }</table></details>${
    provenance({
      case_id: pid,
      partition: "test",
      prediction_sha256: x.prediction_sha256,
      results_sha256: state.study.results_sha256,
    })
  }`;
}
document.querySelectorAll("nav button").forEach((b) =>
  b.onclick = guard(() => navigate(b.dataset.page))
);
el("study-picker").onchange = guard(async (event) => {
  state.source = event.target.value;
  state.all = state.cachedOnly = false;
  state.selected = null;
  state.search = state.prompt = "";
  state.policy = "lexical";
  document.querySelectorAll("nav button").forEach(b => {
    b.hidden = state.source === "rapidata" && b.dataset.page !== "study";
  });
  await navigate({historical: "replay", datapoint: "new", rapidata: "study"}[state.source]);
});
guard(() => navigate("replay"))();
