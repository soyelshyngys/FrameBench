import { predict, probability } from "./historical.mjs";
const $ = (q) => document.querySelector(q);
const policies = {
  fixed: [
    "Fixed choice",
    "Always picks the generator that scored highest during training.",
    "#546780",
  ],
  head_to_head: [
    "Pair history",
    "Uses each pair’s past votes. Ignores the prompt.",
    "#078376",
  ],
  bradley_terry: [
    "Bradley–Terry",
    "Learns one strength per generator. Ignores the prompt.",
    "#b36a26",
  ],
  lexical: [
    "TF-IDF",
    "Adds individual words and two-word phrases from the prompt.",
    "#225fea",
  ],
  semantic: [
    "MiniLM",
    "Adds a compact representation of the prompt’s meaning.",
    "#7552cb",
  ],
};
const metrics = {
  utility: "Selection",
  log_loss: "Log loss",
  brier: "Brier score",
  calibration: "Calibration",
  accuracy: "Accuracy",
};
const tab = (group, id, label, active) =>
  `<button type="button" data-${group}="${id}" aria-pressed="${id === active}">${label}</button>`;
const segment = (group, items, active) =>
  `<div class="segment">${Object.entries(items)
    .map(([k, t]) => tab(group, k, t, active))
    .join("")}</div>`;
const escape = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const option = (k, t, current) =>
  `<option value="${k}" ${k === current ? "selected" : ""}>${t}</option>`;
const gh = "/blob/v0.2.0/";
export function createPages({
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
  choose,
  getStudy,
}) {
  const main = $("main");
  const label = (id) => names[id] || id;
  const action = (hash, text) =>
    `<a href="#${hash}" class="textLink">${text} ${icon("next")}</a>`;
  const head = (symbol, section, title, lead) =>
    `<small class="kicker">${icon(symbol, 17)} ${section}</small><h1>${title}</h1><p class="lede">${lead}</p>`;
  const frame = (content, next = "methodology", text = "How scoring works") =>
    `<section class="wrap study addition">${content}<div class="trail">${action(next, text)}<a href="sources.txt">Data credits ${icon("up", 13)}</a></div></section>`;
  const dataset = () =>
    `<div class="datasets">${Object.entries(tags)
      .map(([k, t]) => tab("cohort", k, t, getStudy()))
      .join("")}</div>`;
  const support = (k) => {
    const v = data.studies[k].validation;
    return `<div class="support"><b>${data.studies[k].criterion}</b><span>Validation</span><span>${v.prompts} prompts</span><span>${v.groups} groups</span><span>${num(v.votes ?? v.comparisons)} ${v.votes ? "votes" : "judgments"}</span></div>`;
  };
  const reference = (k) =>
    `<p class="citation">Source · <a href="${url(k)}">${tags[k]} ${icon("up", 12)}</a> · <a href="analysis.v1.json" download>Download aggregate data</a> · <a href="#methodology">Metric definitions</a></p>`;
  const note = (title, body) =>
    `<aside class="lesson"><strong>${title}</strong><p>${body}</p></aside>`;
  const pick = (name, value, ids) =>
    `<label class="picker" style="--tone:${hue(value)}">${model(value)}${icon("down")}<select id="${name}" aria-label="${name === "first" ? "First" : "Second"} generator">${ids.map((i) => option(i, label(i), value)).join("")}</select></label>`;
  const opposite = (r) => ({
    a: r.b,
    b: r.a,
    share: 1 - r.share,
    ci95: [1 - r.ci95[1], 1 - r.ci95[0]],
    gap: -r.gap,
    gap95: [-r.gap95[1], -r.gap95[0]],
    comparisons: r.comparisons,
    votes: r.votes,
  });
  let a,
    b,
    measure = "utility",
    calModel = "lexical",
    benchView = "policies";
  const verdict = {
    datapoint: [
      "Reading the prompt rarely changed the choice.",
      "MiniLM predicted individual votes slightly better than Bradley–Terry by log loss. But it changed just three picks and helped once. Its selection score was slightly lower than the fixed choice, with an interval spanning zero.",
    ],
    rapidata: [
      "Six prompt groups leave the result uncertain.",
      "TF-IDF scored above the fixed choice, but both prompt-independent ranking methods scored higher. The evidence does not establish a benefit from text.",
    ],
    historical: [
      "A better selection score did not settle the study.",
      "The word model scored higher on complete validation prompts. Its primary task was predicting individual decisive comparisons. It missed the registered accuracy target in the final historical evaluation.",
    ],
  };
  const renderFocus = (fn, selector) => {
    fn();
    $(selector)?.focus({ preventScroll: true });
  };
  function setup(fn) {
    main.onclick = (e) => {
      const x = e.target.closest("[data-cohort]");
      if (x) {
        choose(x.dataset.cohort);
        a = b = null;
        measure = "utility";
        renderFocus(fn, '[data-cohort="' + getStudy() + '"]');
      }
    };
  }
  function benchmarks() {
    const k = getStudy(),
      current = analysis.studies[k],
      rows = current.policies;
    if (!rows[calModel]?.calibration) calModel = "lexical";
    if (!Object.values(rows).some((v) => v[measure])) measure = "utility";
    const opts = Object.fromEntries(
      Object.entries(metrics).filter(([m]) =>
        Object.values(rows).some((r) => r[m]),
      ),
    );
    main.innerHTML = frame(
      head(
        "bars",
        "Benchmarks",
        "Does reading the prompt help?",
        "A generator makes a video. A router picks the generator. Compare strategies on prompts that were kept out of training.",
      ) +
        dataset() +
        support(k) +
        `<div class="spread subsection"><h2>Routing strategies</h2>${segment("measure", opts, measure)}</div>` +
        (measure === "calibration"
          ? calibration(rows)
          : scorePlot(k, rows, measure)) +
        (measure === "utility"
          ? note(...verdict[k])
          : measure === "calibration"
            ? note(
                "Read the counts alongside the dots.",
                "A band with few votes can move sharply. Even a well-calibrated forecast can pick the wrong generator for a particular scene.",
              )
            : note(
                k === "datapoint"
                  ? "MiniLM made slightly better forecasts."
                  : "Pair history scored best on this measure.",
                k === "datapoint"
                  ? "The improvement over Bradley–Terry did not translate into better generator selection. Switch to Selection to compare the actual choices."
                  : "The word model trailed the simple pair-based forecast here. These validation scores describe observed examples and cannot establish future performance.",
              )) +
        `<details class="explain"><summary>What are TF-IDF, MiniLM and the other strategies?</summary>${Object.keys(
          policies,
        )
          .filter((id) => rows[id])
          .map((id) => `<p><b>${policies[id][0]}</b> · ${policies[id][1]}</p>`)
          .join(
            "",
          )}<p>The fixed policy chooses a generator without estimating a probability for each pair. These comparisons cover the available validation metrics only.</p></details>
 <div class="spread subsection"><h2>Head-to-head results</h2><button class="outline" id="matrixToggle" aria-expanded="${benchView === "matrix"}">${icon("grid")} ${benchView === "matrix" ? "Hide" : "Show"} matrix</button></div>
 <p>Pick a cell to compare two generators directly. Each number shows the row generator’s average credit out of 100 against the matching column. A good matchup does not guarantee the highest overall rank.</p>
 <div id="matrix" ${benchView === "matrix" ? "" : "hidden"}>${matrix(k)}</div>` +
        reference(k),
      "compare",
      "Compare two generators",
    );
    setup(benchmarks);
    main.querySelectorAll("[data-measure]").forEach(
      (el) =>
        (el.onclick = () => {
          measure = el.dataset.measure;
          renderFocus(benchmarks, '[data-measure="' + measure + '"]');
        }),
    );
    $("#matrixToggle").onclick = (e) => {
      const hide = benchView === "matrix";
      benchView = hide ? "policies" : "matrix";
      $("#matrix").hidden = hide;
      e.currentTarget.setAttribute("aria-expanded", !hide);
      e.currentTarget.innerHTML =
        icon("grid") + (hide ? " Show" : " Hide") + " matrix";
    };
    if ($("#calPolicy"))
      $("#calPolicy").onchange = (e) => {
        calModel = e.target.value;
        renderFocus(benchmarks, "#calPolicy");
      };
    main.querySelectorAll("[data-match]").forEach((el) => {
      el.onfocus = el.onmouseenter = () =>
        ($("#matchNote").textContent = el.title);
      el.onclick = () => {
        [a, b] = el.dataset.match.split("|");
        location.hash = "compare";
      };
    });
  }
  function scorePlot(k, rows, m) {
    const select = m === "utility",
      share = select || m === "accuracy";
    const sample = analysis.studies[k].forecast_sample;
    const v = data.studies[k].validation;
    const keys = Object.keys(policies).filter((id) => rows[id]?.[m]);
    const max = share
      ? 1
      : Math.ceil(Math.max(...keys.map((id) => rows[id][m].ci95[1])) * 10) / 10;
    const fmt = (x) => (share ? pct(x) : x.toFixed(5));
    const intro = {
      utility:
        "Higher is better. We score each pick against the other generators, then average across prompts. A random pick averages 50%. This is preference credit, not prediction accuracy.",
      accuracy:
        "Higher is better. How often did the strategy pick the winner when judges chose a side?",
      log_loss:
        "Lower is better. A confident prediction gets a large penalty when people choose the other generator.",
      brier:
        "Lower is better. This averages the squared distance from a predicted probability to an individual choice.",
    };
    const delta = k === "datapoint" ? "semantic" : "lexical";
    const diff = rows[delta].minus_fixed;
    const scope =
      k === "historical"
        ? num(sample.comparisons) +
          " decisive comparisons · " +
          sample.prompts +
          " prompts · " +
          sample.groups +
          " groups"
        : num(v.votes) + " individual votes";
    return `<p>${intro[m]}</p><div class="scoreplot">
 <div class="scoreline scale"><span>Strategy</span><span class="spread"><span>0</span><span>${fmt(max / 2)}</span><span>${fmt(max)}</span></span><span>${share ? "Score" : "Error"}</span><span>95% interval</span></div>
 ${keys
   .map((id) => {
     const x = rows[id][m];
     return `<div class="scoreline" title="${policies[id][1]}"><div><b>${policies[id][0]}</b><div class="tiny">${id === "fixed" ? label(data.studies[k].fixed) : ["semantic", "lexical"].includes(id) ? "Uses the prompt" : "Ignores the prompt"}</div></div>
 <span class="lane"><i style="--w:${pct(x.value / max)};--tone:${policies[id][2]}"></i><span class="whisker" style="left:${pct(x.ci95[0] / max)};width:${pct((x.ci95[1] - x.ci95[0]) / max)}"></span></span>
 <strong>${fmt(x.value)}</strong><span class="limits">${x.ci95.map(fmt).join(" – ")}</span></div>`;
   })
   .join("")}</div>
 <p class="fine">${select ? v.prompts + " prompts with all matchups · " + (k === "historical" ? "Equal prompt weight" : "Equal group weight") : scope + " · Equal group weight"} · Whiskers show 95% intervals from resampling prompt groups.</p>
 ${select ? `<div class="pairNote"><b>${policies[delta][0]} vs fixed</b><strong>${pp(diff.value, 3)}</strong> <span>95% paired interval &nbsp; ${diff.ci95.map((n) => pp(n, 3)).join(" to ")}</span></div>` : ""}`;
  }
  function calibration(rows) {
    const points = rows[calModel].calibration;
    return `<div class="cal"><svg class="scatter" role="img" aria-label="Predicted versus observed vote share, from zero to one hundred percent" viewBox="0 0 370 320">
 ${[0, 25, 50, 75, 100].map((t) => `<path d="M50 ${275 - t * 2.5}h250M${50 + t * 2.5} 25v250" stroke="#dde5f1"/><text x="44" y="${279 - t * 2.5}" text-anchor="end">${t}%</text><text y="295" x="${50 + t * 2.5}" text-anchor="middle">${t}%</text>`).join("")}
 <text x="50" y="14">Observed votes</text><text x="300" text-anchor="end" y="318">Predicted share</text>
 <path d="M50 275 300 25" stroke="#778697" stroke-dasharray="5 4"/>
 ${points.map((p) => `<circle cx="${50 + 250 * p.predicted}" cy="${275 - 250 * p.observed}" r="6" fill="${policies[calModel][2]}" stroke="#fff"><title>${pct(p.predicted)} forecast · ${pct(p.observed)} observed · ${p.votes} votes</title></circle>`).join("")}</svg>
 <section><select class="select" id="calPolicy" aria-label="Forecast method">${Object.keys(
   rows,
 )
   .filter((id) => rows[id].calibration)
   .map((id) => option(id, policies[id][0], calModel))
   .join("")}</select>
 <p>If a generator gets a 60% forecast, does it get about 60% of the votes? Points near the dotted line indicate close agreement.</p>
 <table><thead><tr><th>Forecast</th><th>Observed</th><th>Votes</th></tr></thead><tbody>${points.map((p) => `<tr><td>${pct(p.predicted)}</td><td>${pct(p.observed)}</td><td>${num(p.votes)}</td></tr>`).join("")}</tbody></table></section></div>
 <p class="fine">Nonempty 10-point bands for the first generator in a consistently ordered pair. Shares use equal group weight. Counts show raw support.</p>`;
  }
  function matrix(k) {
    const ids = data.studies[k].validation.rows
      .slice()
      .sort((x, y) => y.utility - x.utility)
      .map((x) => x.id);
    const pairs = analysis.studies[k].matchups;
    return `<p id="matchNote">Blue favors the row. Amber favors the column. Values show credit out of 100.</p><div class="matrixScroll" role="region" tabindex="0" aria-label="Head-to-head results. Scroll across for more opponents."><div class="matrix" style="--n:${ids.length}"><i></i>${ids.map((id, i) => `<span title="${label(id)}">${i + 1}</span>`).join("")}
 ${ids
   .map(
     (id, i) =>
       `<div>${i + 1}. ${label(id)}</div>` +
       ids
         .map((other) => {
           if (id === other) return "<span>–</span>";
           const r = pairs.find(
             (r) => [r.a, r.b].includes(id) && [r.a, r.b].includes(other),
           );
           const x = r.a === id ? r.share : 1 - r.share;
           const title =
             label(id) +
             " vs " +
             label(other) +
             " · " +
             pct(x) +
             " mean credit";
           return `<button data-match="${id}|${other}" title="${title}" aria-label="${title}" style="background:color-mix(in srgb,${x >= 0.5 ? "#2365ec" : "#eda027"} ${Math.abs(x - 0.5) * 125 + 4}%,white)">${Math.round(x * 100)}</button>`;
         })
         .join(""),
   )
   .join("")}</div></div>`;
  }
  function compare() {
    const k = getStudy(),
      s = data.studies[k],
      v = s.validation,
      stats = analysis.studies[k];
    const ids = v.rows
      .slice()
      .sort((l, r) => r.utility - l.utility)
      .map((r) => r.id);
    if (!ids.includes(a)) a = s.fixed;
    if (!ids.includes(b) || a === b) b = ids.find((id) => id !== a);
    const record = stats.matchups.find(
      (r) => [r.a, r.b].includes(a) && [r.a, r.b].includes(b),
    );
    const r = record.a === a ? record : opposite(record);
    const pairBar = (x, y) =>
      `<div class="duel"><i style="--tone:${hue(a)};--f:${x}"></i><i style="--tone:${hue(b)};--f:${y}"></i></div>`;
    const credit =
      k === "historical"
        ? "credit, with half a point for ties"
        : "average vote share";
    const uncertain = r.ci95[0] <= 0.5 && r.ci95[1] >= 0.5;
    main.innerHTML = frame(
      head(
        "split",
        "Compare",
        "Two generators, the same prompts",
        "Choose any two generators from one study. Compare their direct matchup with how each did against everyone else.",
      ) +
        dataset() +
        support(k) +
        `<section class="duelPanel"><div class="selectors">${pick("first", a, ids)}<button id="swap" title="Swap generators" aria-label="Swap generators">⇄</button>${pick("second", b, ids)}</div>
 <div class="spread duelValues"><b style="color:${hue(a)}">${pct(r.share)}</b><span>Head-to-head</span><b style="color:${hue(b)}">${pct(1 - r.share)}</b></div>
 ${pairBar(r.share, 1 - r.share)}
 <div class="spread bounds"><span>${range(r.ci95)}</span>95% intervals<span>${range(opposite(r).ci95)}</span></div>
 <p>${label(a)} received ${pct(r.share)} ${credit} against ${label(b)}. ${uncertain ? "The interval includes an even split. These results leave the winner uncertain." : "The estimated interval excludes an even split. This is an exploratory comparison."}</p><p class="fine">${num(r.comparisons)} direct clip comparisons${r.votes ? " · " + num(r.votes) + " votes" : ""} · ${v.groups} validation groups</p></section>
 <h2>Against all ${v.opponents} opponents</h2>
 <p>Each generator faces the full field, including the other one above. This can change which one comes out ahead.</p>
 <div class="duo">${[a, b]
   .map((id) => {
     const t = s.train.rows.find((x) => x.id === id),
       val = v.rows.find((x) => x.id === id);
     return `<div>${model(id)}<b>${pct(val.utility)}</b><p>95% interval ${range(val.ci95)}</p><p>Training average ${pct(t.utility)} ${id === s.fixed ? "· Fixed choice" : ""}</p></div>`;
   })
   .join("")}</div>
 <p class="fine">Difference in validation averages, first minus second &nbsp; ${pp(r.gap)} · Paired 95% interval ${range(r.gap95, " pp")}.</p>
 ${
   stats.tasks
     ? `<h2>Where do their strengths differ?</h2><p>Average against all opponents by task. Only categories with at least five validation groups appear. These small samples make task rankings unstable.</p>
 <div class="tasklegend">${model(a)} ${model(b)}</div>
 ${stats.tasks.map((t) => `<div class="taskline"><div>${tasks[t.task]}<div class="tiny">${t.groups} groups · ${t.prompts} prompts</div></div><div>${[a, b].map((id) => `<div class="splitbar" title="${label(id)}"><span class="track"><i style="--tone:${hue(id)};--w:${pct(t.scores[id])}"></i></span>${pct(t.scores[id])}</div>`).join("")}</div></div>`).join("")}`
     : '<p class="fine">No verified task breakdown is available for this comparison.</p>'
 }
 ${k === "historical" ? '<div id="pairForecast"></div>' : '<p class="fine">These scores summarize observed votes. Individual contemporary forecasts from restricted cases stay private.</p>'}` +
        reference(k),
      "benchmarks",
      "Compare routing strategies",
    );
    setup(compare);
    const swap = () => {
      [a, b] = [b, a];
    };
    $("#swap").onclick = () => {
      swap();
      renderFocus(compare, "#swap");
    };
    for (const id of ["first", "second"])
      $("#" + id).onchange = (e) => {
        const x = e.target.value;
        if ([a, b].includes(x)) swap();
        else if (id === "first") a = x;
        else b = x;
        renderFocus(compare, "#" + id);
      };
    if (k === "historical")
      showForecast($("#pairForecast"), a, b).catch(() => {
        if ($("#pairForecast"))
          $("#pairForecast").textContent = "Historical forecast unavailable.";
      });
  }
  async function showForecast(target, first, second) {
    const bundle = await loadModel();
    if (!target.isConnected) return;
    const prompt = bundle.examples.horses;
    const pred = predict(bundle.model, prompt);
    target.innerHTML = note(
      "A prediction for one example",
      `“${escape(prompt)}”<br>For this prompt the historical word model predicts ${pct(probability(pred.scores, first, second))} for ${label(first)} over ${label(second)} if there is a decisive winner. This is a forecast for a single prompt. The bars above summarize observed results across prompts.`,
    );
  }

  let modelCache,
    mode = "live",
    example = "chinese",
    draft;
  async function loadModel() {
    if (!modelCache) {
      const response = await fetch("historical.v1.json");
      if (!response.ok) throw Error("Missing historical fit");
      modelCache = await response.json();
    }
    return modelCache;
  }
  function playground() {
    const live = mode === "live";
    main.innerHTML = frame(
      head(
        "film",
        "Playground",
        "Which generator would you pick?",
        "Run the frozen model in your browser on 12 historical generator versions. These names refer to the study versions, not today’s products.",
      ) +
        `<div class="datasets">${tab("mode", "live", "Historical · Try a prompt", live ? "live" : "record")}${tab("mode", "record", "Contemporary · Recorded", mode)}</div><div id="lab" aria-live="polite"></div>`,
      "benchmarks",
      "Did this approach work overall?",
    );
    main.querySelectorAll("[data-mode]").forEach(
      (button) =>
        (button.onclick = () => {
          mode = button.dataset.mode;
          renderFocus(playground, '[data-mode="' + mode + '"]');
        }),
    );
    const lab = $("#lab");
    if (!live) {
      const d = data.demo;
      lab.innerHTML = `<div class="replay"><section><small>Saved MiniLM forecast</small><h2>One creative brief</h2><p>“${escape(d.prompt)}”</p><p>These estimates come from a recorded run on an original prompt. The browser has no access to the contemporary model. No human outcome exists for this scene.</p>
 <a href="${git + gh + d.source}" class="textLink">Inspect the public trace ${icon("up")}</a></section>
 <div><h3>Predicted vote share</h3><p class="fine">Average forecast against the other 13 generators.</p>${Object.keys(
   d.scores,
 )
   .sort((l, r) => d.scores[r] - d.scores[l])
   .map(
     (id) =>
       `<div class="splitbar forecastRow">${model(id)}<span class="track"><i style="--tone:${hue(id)};--w:${pct(d.scores[id])}"></i></span>${pct(d.scores[id])}</div>`,
   )
   .join("")}</div></div>`;
      return;
    }
    lab.innerHTML = '<p role="status">Opening the public historical model…</p>';
    loadModel()
      .then((bundle) => {
        if (lab.isConnected) editor(lab, bundle);
      })
      .catch(
        () =>
          (lab.innerHTML =
            '<p role="alert">The historical model could not load. Check the local files and refresh.</p>'),
      );
  }
  function editor(lab, bundle) {
    const fixed = data.studies.historical.fixed;
    const prompts = bundle.examples;
    const options = {
      chinese: "Chinese cuisine",
      western: "Western cuisine",
      horses: "Horses",
      custom: "Your own",
    };
    lab.innerHTML = `<div class="labgrid"><div class="editor"><small>VideoGen-RewardBench · 12 generators</small>
 <h2>Describe a scene</h2><div class="samples">${Object.entries(options)
   .map(([k, t]) => tab("sample", k, t, example))
   .join("")}</div>
 <textarea aria-describedby="hint" aria-label="Creative prompt" maxlength="3000" rows="5" placeholder="A paper boat turns slowly in a rain puddle…"></textarea>
 <div class="seeds">Try an original scene <button type="button" data-seed="A blue heron glides over a frozen lake as the camera rises above the pines.">Frozen lake</button> <button type="button" data-seed="A baker flips a warm pancake in slow motion under bright kitchen lights.">Slow motion</button></div>
 <p id="hint"></p><button id="predict" class="primary outline">Rank generators ${icon("next")}</button>
 <p class="fine">The model runs locally in this tab. Your text stays on this device. No video is generated.</p></div>
 <div id="decision"></div></div>
 <details class="explain"><summary>How does the model read my prompt?</summary>
 <p>TF-IDF gives weight to familiar words and adjacent word pairs. Each generator has a starting score plus contributions from the words it recognizes. The highest score wins. The model learned from decisive historical choices and has no information about newer versions or generation cost.</p>
 <a class="textLink" href="${git + gh + bundle.source}">Public historical model ${icon("up")}</a></details>`;
    const text = lab.querySelector("textarea"),
      decision = $("#decision");
    text.value = example === "custom" ? draft || "" : prompts[example];
    function reset() {
      const original = example !== "custom";
      lab
        .querySelectorAll("[data-sample]")
        .forEach((el) =>
          el.setAttribute("aria-pressed", el.dataset.sample === example),
        );
      $("#hint").textContent = original
        ? "Example from validation. Rank first, then reveal the recorded judgments."
        : text.value.trim()
          ? "Custom prompt. No recorded benchmark outcome."
          : "Enter a scene or choose an example to start.";
      $("#predict").disabled = !text.value.trim();
      decision.innerHTML = `<div class="ready"><div><small>Fixed baseline</small><h2>${model(fixed)}</h2><p>Always choosing ${label(fixed)} gave the highest average credit on the training set.</p></div><div><small>Experimental · TF-IDF</small><h3>Will the choice change?</h3><p>Rank the generators to see what the word model picks. Compare the two cuisine prompts or write your own.</p></div></div>`;
    }
    reset();
    text.oninput = () => {
      draft = text.value;
      example = "custom";
      reset();
    };
    lab.querySelectorAll("[data-sample]").forEach(
      (el) =>
        (el.onclick = () => {
          example = el.dataset.sample;
          text.value = example === "custom" ? draft || "" : prompts[example];
          reset();
          if (example === "custom") text.focus();
        }),
    );
    lab.querySelectorAll("[data-seed]").forEach(
      (el) =>
        (el.onclick = () => {
          text.value = el.dataset.seed;
          text.oninput();
          text.focus();
        }),
    );
    $("#predict").onclick = () => {
      if (!text.value.trim()) return;
      let run;
      try {
        run = predict(bundle.model, text.value);
      } catch {
        decision.innerHTML =
          '<p role="alert">This historical model could not score the scene. Reload the full site to try again.</p>';
        return;
      }
      const top = run.ranking[0],
        same = top === fixed,
        key = example;
      const other = same ? run.ranking[1] : fixed;
      decision.innerHTML = `<small>Historical prediction · TF-IDF</small><h2>${model(top)}</h2>
 <p>${same ? "Same choice as the fixed policy. Both methods select one generator." : "The word model chose a different generator, switching from " + label(fixed) + " to " + label(top) + "."}</p>
 <p class="fine">${run.features.length ? run.features.length + " distinct words or phrases matched." : "No familiar words or phrases. Only the learned starting scores contributed."}</p>
 <div class="versus"><label>Compare against <select id="opponent" class="select">${run.ranking
   .slice(1)
   .map((id) => option(id, label(id), other))
   .join("")}</select></label><div id="prob"></div></div>
 <div id="outcome">${key === "custom" ? "<p>No recorded benchmark outcome.</p>" : '<button class="outline" id="reveal">Reveal recorded judgments ' + icon("down") + "</button>"}</div>
 <details><summary>All 12 ranking scores and matched terms</summary><p>Scores order the choices. They are not percentages.</p>${run.ranking.map((id) => `<div class="spread rankitem">${model(id)}<b>${run.scores[id].toFixed(4)}</b></div>`).join("")}<p>Matched terms · ${escape(run.features.join(", ") || "None")}</p></details>`;
      const opponent = $("#opponent");
      function prob() {
        const q = probability(run.scores, top, opponent.value);
        $("#prob").innerHTML =
          `<strong>${pct(q)}</strong> predicted chance that ${label(top)} wins this matchup if judges choose a side. Ties are excluded.`;
      }
      opponent.onchange = prob;
      prob();
      const reveal = $("#reveal");
      if (reveal)
        reveal.onclick = async () => {
          reveal.disabled = true;
          reveal.textContent = "Reading recorded judgments…";
          try {
            const response = await fetch("judgments.v1.json");
            if (!response.ok) throw Error("Unavailable");
            const scores = (await response.json()).utility[key];
            if (
              ![scores[top], scores[fixed]].every(
                (n) => Number.isFinite(n) && n >= 0 && n <= 1,
              )
            )
              throw Error("Missing credit");
            if (!reveal.isConnected) return;
            const gain = scores[top] - scores[fixed];
            $("#outcome").innerHTML = note(
              same
                ? "Same recorded clip"
                : gain > 0
                  ? "The switch helped here"
                  : "The switch hurt here",
              `${label(top)} earned ${pct(scores[top])}${same ? "" : ", versus " + pct(scores[fixed]) + " for " + label(fixed) + " (" + pp(gain) + ")"}. This is the average credit against 11 opponents, with half credit for ties. This example illustrates a past result.`,
            );
          } catch {
            reveal.disabled = false;
            reveal.textContent = "Outcome unavailable · Try again";
          }
        };
      if (matchMedia("(max-width:760px)").matches)
        decision.scrollIntoView({ block: "start" });
    };
  }
  const faq = [
    [
      "Human preference votes and observed utility",
      "A judge sees two clips made for the same prompt and chooses one under the study’s instructions. A generator’s observed preference utility is its average credit against the other generators. In the historical study each win earns 1, a tie ½ and a loss 0. The contemporary studies use the fraction of votes in each matchup.",
    ],
    [
      "How does a pairwise probability differ from a ranking?",
      "A pairwise preference probability forecasts a choice between two generators. Historical forecasts assume a decisive choice. A ranking orders the whole field. The top choice may still lose to a particular opponent.",
    ],
    [
      "What do Bradley–Terry and TF-IDF learn?",
      "Bradley–Terry represents each generator by a single strength. TF-IDF weights familiar terms by frequency and gives less weight to common words. The lexical router learns a separate effect of those terms for each generator.",
    ],
    [
      "How do MiniLM and PCA support semantic routing?",
      "Semantic routing uses a representation of a prompt’s meaning. MiniLM turns text into 384 numbers. Principal component analysis (PCA) reduces that vector to 16 directions with the most variation in the training prompts. A separate preference model learns how they affect each generator.",
    ],
    [
      "What is grouped cross-validation?",
      "A prompt group contains related requests kept together to reduce leakage. Rotate whole training groups through practice holdouts to choose settings. Fit vocabulary and PCA afresh on each training fold. The separate validation set stays outside that process.",
    ],
    [
      "What are selection optimism and statistical power?",
      "Choosing the winner with the same votes used to score it rewards lucky results. This is selection optimism. Statistical power is the probability of detecting a specified real improvement under stated assumptions. Counting repeated votes as independent prompts would overstate it.",
    ],
    [
      "What exactly is a router?",
      "A rule that chooses a generator before creating a video. A fixed rule always uses one generator. A prompt-based rule can change its choice after reading the request.",
    ],
    [
      "What does a vote share measure?",
      "It describes how often people preferred a clip against the other clips in that study. It depends on the opponents and judging question. It cannot tell you the chance of liking the next video.",
    ],
    [
      "What is a complete set of matchups?",
      "Every generator has a recorded comparison against every other generator for the prompt. This is called a complete slate. Missing comparisons never count as losses.",
    ],
    [
      "Why separate training and validation?",
      "Training supplies the winning fixed generator and teaches the models their parameters. Validation uses other prompt families to check them. The team has inspected those results, so they remain exploratory. Both contemporary test partitions are sealed.",
    ],
    [
      "How are repeated prompts handled?",
      "Related prompts and shared clips stay together. Each modern study gives every family equal total weight. The historical selection score gives each complete prompt equal weight. Historical accuracy first averages within prompt and then within group.",
    ],
    [
      "What does a 95% confidence interval mean?",
      "Each 95% interval shows how an estimate varies when whole prompt groups are sampled again. For a difference, the same sampled groups score both strategies. An interval spanning zero leaves room for either strategy to win. Repeating generation with new seeds could add more uncertainty.",
    ],
    [
      "What is a percentage point (pp)?",
      "A move from 50% to 51% is an increase of one percentage point. Changes on this site use the underlying unrounded numbers.",
    ],
    [
      "What are log loss, Brier score and calibration?",
      "Log loss penalizes confident wrong answers especially heavily. The Brier score averages squared probability errors. Calibration compares predictions with how often the event occurred. A model can improve these measures without changing which generator ranks first.",
    ],
    [
      "What is the retrospective oracle gap?",
      "Imagine seeing every result before picking a winner. The difference between that best recorded score and the fixed choice is the oracle gap. It includes luck in the clips and the votes. It is not a performance promise.",
    ],
  ];
  let step = 0;
  function method() {
    const steps = [
      [
        "Group related prompts",
        "Keep near-duplicate briefs and shared clips in the same split. Otherwise a model might appear to understand a new task after seeing a close copy.",
      ],
      [
        "Choose before scoring",
        "Learn on training data only. Save the recommendation and ranking before joining a prompt to its recorded votes. A vote cannot influence that saved choice.",
      ],
      [
        "Measure what people chose",
        "For each prompt, average the selected generator’s credit across opponents. Average within prompt groups for the contemporary studies, giving small and large groups equal weight.",
      ],
      [
        "Compare on the same groups",
        "Subtract the fixed generator’s credit on the same prompts. Resample whole families together 5,000 times, keeping the two policies paired. Report the uncertainty alongside the average.",
      ],
    ];
    const v = data.studies.datapoint.validation,
      s = data.explorer.semantic,
      p = data.explorer.panels;
    main.innerHTML = frame(
      head(
        "book",
        "Methodology",
        "How do you test a recommendation?",
        "Start with the generator that performed best in training. Give a second strategy the prompt. Compare their picks using human judgments on the same examples.",
      ) +
        `<section class="lessonSteps"><div class="stepList">${steps.map(([title], i) => tab("stage", i, `<span>0${i + 1}</span>${title}`, step)).join("")}</div>
 <article><small>Step ${step + 1} of 4</small><h2>${steps[step][0]}</h2><p>${steps[step][1]}</p><button id="advance" class="textLink">${step === 3 ? "Back to start" : "Next step"} ${icon("next")}</button></article></section>
 <h2>One result, in plain language</h2>
 <p>Datapoint AI validation · ${v.prompts} prompts across ${v.groups} families</p>
 <div class="equation"><div><b>${pct(s.utility)}</b>Choose with MiniLM</div><span>−</span><div><b>${pct(p.fixed.mean)}</b>Always choose Seedance</div><span>=</span><div><b>${pp(s.delta, 3)}</b>Average change</div></div>
 <p>MiniLM scored slightly lower. The paired interval runs from ${pp(s.ci95[0], 3)} to ${pp(s.ci95[1], 3)}, so a small benefit is still possible. We subtract before rounding.</p>
 <h2>Three different questions</h2><div class="definitions">${Object.entries(
   tags,
 )
   .map(([key, t]) => {
     const d = data.studies[key];
     return `<article><small>${key === "historical" ? "Historical" : "Contemporary"}</small><h3><a href="${url(key)}">${t} ${icon("up")}</a></h3><b>${d.criterion}</b><p>${d.definition}</p><p>${d.validation.rows.length} generators · ${d.validation.groups} validation groups</p></article>`;
   })
   .join("")}</div>
 <h2>Terms you’ll see in the charts</h2>
 ${faq.map(([q, answer]) => `<details class="explain"><summary>${q}</summary><p>${answer}</p></details>`).join("")}
 <details class="explain"><summary>Equations and experimental protocols</summary>
 <p>Let φ(x) encode prompt x. Generator i has score sᵢ = aᵢ + bᵢᵀφ(x). Its predicted chance against j is q = 1 / (1 + exp(sⱼ − sᵢ)). Bradley–Terry uses only aᵢ.</p>
 <p>For k votes for i out of n, the binomial loss is −k ln(q) − (n − k) ln(1 − q). The Brier score per vote is [k(1 − q)² + (n − k)q²] / n. Average over matchups and prompts with the study’s weights. Historical forecasts exclude ties. Selection retains them.</p>
 <p><a href="${git + gh}docs/phase3b_protocol.md">Historical protocol</a> · <a href="analysis.v1.json">Validation measures</a> · <a href="evidence.v1.json">Sources, counts and seeds</a></p></details>
 <h2>What the study established</h2>
 <p>The historical model missed its main test target for predicting decisive preferences. Better secondary results could not replace that target. The contemporary studies did not establish a reliable selection gain. One observed clip per generator and prompt in Datapoint limits what we can infer about future generations.</p>
 <p class="citation"><a href="report.md">Phase 7A report</a> · <a href="${git + gh}docs/case_study.md">Technical case study</a> · <a href="sources.txt">Sources and licensing</a></p>`,
      "research",
      "Explore the evidence",
    );
    const show = (i) => {
      step = i;
      renderFocus(method, '[data-stage="' + i + '"]');
    };
    main
      .querySelectorAll("[data-stage]")
      .forEach((el) => (el.onclick = () => show(+el.dataset.stage)));
    $("#advance").onclick = () => show((step + 1) % 4);
  }
  let layer = 1,
    tool = 0;
  function developers() {
    const stages = [
      [
        "Inputs",
        "Prompt & candidates",
        "The research pipeline groups similar prompts and checks for duplicate comparisons. Inference receives prompt text and generator identities. Historical judgments stay out of the decision.",
        "src/framebench/development.py",
      ],
      [
        "Inference",
        "Frozen preference model",
        "The historical model turns familiar words and phrases into weighted features. Each generator gets a score. A score difference produces a probability for a decisive matchup.",
        "src/framebench/lexical.py",
      ],
      [
        "Decision",
        "Immutable run",
        "The Python workbench saves the ranking, selected generators and provenance in SQLite before it can reveal an outcome. The CLI, local HTTP service and MCP server all use this operation.",
        "src/framebench/workbench/service.py",
      ],
      [
        "Evaluation",
        "Recorded evidence",
        "Reveal looks up past judgments only for an existing benchmark decision. A new prompt has no observed outcome. Changing the prompt creates a separate decision.",
        "src/framebench/workbench/service.py",
      ],
    ];
    const tools = [
      [
        "list_benchmark_cases",
        "Find eligible cases",
        "List the available historical validation prompts without their judgments.",
        { limit: 1 },
      ],
      [
        "create_run",
        "Save the decision",
        "Choose a case or supply an original prompt. The service stores the ranking before returning the run ID.",
        { request: { prompt: data.demo.prompt } },
      ],
      [
        "get_run",
        "Inspect the same decision",
        "Read the saved choice from another client using its run ID.",
        { run_id: "<saved run ID>" },
      ],
      [
        "reveal_benchmark_outcome",
        "Request past judgments",
        "Only a benchmark case can have recorded results. A new prompt returns no_recorded_outcome.",
        { run_id: "<saved run ID>" },
      ],
    ];
    const cmd =
      "uv sync --locked --python 3.12.14 --extra routing --no-dev\n.venv/bin/python scripts/workbench.py serve";
    const trace = data.demo;
    const item = tools[tool];
    main.innerHTML = frame(
      head(
        "layers",
        "Developers",
        "From a prompt to an auditable decision",
        "FrameBench separates the prediction from the evidence used to judge it. Follow one decision through the local Python workbench.",
      ) +
        `<section class="pipeline"><small>Python workbench · Local execution</small>
 <div class="pipelineTabs">${stages.map(([t], i) => tab("layer", i, `${icon(["doc", "layers", "check", "bars"][i], 19)} ${t}`, layer)).join("")}</div>
 <h2>${stages[layer][1]}</h2><p>${stages[layer][2]}</p>
 <a href="${git + gh + stages[layer][3]}">View implementation ${icon("up")}</a></section>
 <p class="fine">This static site runs the published historical scoring rule in JavaScript. Its results stay in memory and never write to the local workbench.</p>
 <h2>How an AI assistant uses FrameBench</h2>
 <p>The Model Context Protocol (MCP) lets another application call four local tools. Explore the request shapes below. This walkthrough does not connect to a server.</p>
 <div class="toolbox"><div class="stepList">${tools.map(([name], i) => tab("tool", i, name, tool)).join("")}</div>
 <div><h3>${item[1]}</h3><p>${item[2]}</p><pre>${escape(JSON.stringify(item[3], null, 2))}</pre></div></div>
 <details class="explain"><summary>Inspect a real, recorded MCP call</summary>
 <p>In a separate authorized run, Codex requested a MiniLM ranking for “${escape(trace.prompt)}” and retrieved the saved decision. The top forecast was ${label(Object.keys(trace.scores).sort((l, r) => trace.scores[r] - trace.scores[l])[0])}. There were no recorded human judgments for this original prompt.</p>
 <a href="${git + gh + trace.source}" class="textLink">Inspect the original trace ${icon("up")}</a></details>
 <h2>Run the released workbench</h2><p>From the public v0.2.0 checkout with uv installed. Open 127.0.0.1:8765 after startup. Historical inference is included. Contemporary fits require separate authorization and provisioning.</p>
 <div class="code"><pre>${cmd}</pre><button id="copyCmd" class="outline">Copy</button></div>
 <details class="explain"><summary>Try the command line and local HTTP API</summary>
 <p>These examples save separate runs in the Python workbench’s SQLite history. The static playground uses memory only. Run this command in a second terminal from the same checkout.</p>
 <pre>.venv/bin/python scripts/workbench.py predict --prompt 'A paper boat turns in the rain.'</pre>
 <p>HTTP clients can list examples with GET /api/cases. To save a decision, send either a prompt or a case_id to POST /api/runs.</p>
 <pre>curl -H 'Content-Type: application/json' -d '{"prompt":"A paper boat turns in the rain."}' http://127.0.0.1:8765/api/runs</pre>
 <p>Read it with GET /api/runs/{id}. For a benchmark case, POST an empty JSON object to /api/runs/{id}/reveal. Each request uses the saved run ID.</p></details>
 <p class="citation"><a href="${git + gh}docs/architecture.md">Architecture</a> · <a href="${git + gh}docs/mcp.md">Connect MCP</a> · <a href="${git + gh}docs/distribution.md">Reproduction guide</a></p>`,
      "playground",
      "Try browser inference",
    );
    for (const el of main.querySelectorAll("[data-layer],[data-tool]"))
      el.onclick = () => {
        if (el.dataset.tool !== undefined) tool = +el.dataset.tool;
        else layer = +el.dataset.layer;
        renderFocus(
          developers,
          el.dataset.tool !== undefined
            ? '[data-tool="' + tool + '"]'
            : '[data-layer="' + layer + '"]',
        );
      };
    $("#copyCmd").onclick = async (e) => {
      const btn = e.currentTarget;
      try {
        await navigator.clipboard.writeText(cmd);
        btn.textContent = "Copied";
      } catch {
        btn.textContent = "Select text to copy";
      }
    };
  }
  return {
    benchmarks,
    compare,
    method,
    developers,
    playground,
    compareWith(id) {
      a = id;
      b = null;
    },
    resetPair() {
      a = b = null;
    },
  };
}
