"use strict";
const methods = {
  semantic: "MiniLM", lexical: "TF-IDF", fixed: "Fixed",
  identity: "Matched identity", head_to_head: "Head-to-head", bradley_terry: "Bradley–Terry",
};

function pageHeading(page) {
  if (state.source === "historical") return pages[page];
  const title = state.source === "datapoint" ? "Datapoint AI" : "Rapidata";
  const copy = {
    new: "Compare the training reference with a frozen text model across 14 benchmark generators.",
    replay: "Save a prediction before revealing recorded validation votes. Metadata only, without video.",
    study: "Development results only. Neither contemporary study advanced to a reserved evaluation.",
    history: "Revisit saved Datapoint decisions and recorded votes on this device.",
  };
  return [page === "study" ? "Study results" : pages[page][0],
    title + " · " + (page === "new" ? "Experimental prediction" : "Development"), copy[page]];
}

function modernChoices() {
  const r = state.run, d = r?.decision;
  const box = el("choices");
  el("assessment").innerHTML = "";
  if (!d) {
    const semantic = state.status.semantic;
    box.innerHTML = `<div class="spread"><div><h2>Experimental policy</h2>
      <span class="subtle">Compare against training-fixed Seedance 2.5</span></div>
      <select id="policy" aria-label="Experimental policy">
        <option value="lexical">TF-IDF · Lexical</option>
        <option value="semantic" ${semantic.available ? "" : "disabled"}>MiniLM · Semantic</option>
      </select></div>
      ${semantic.available ? "" : `<p class="note">${esc(semantic.reason)}</p>`}
      <div class="actions"><button class="action" id="predict">Predict and save decision</button>
      <small>No generation or video analysis</small></div>`;
    el("policy").value = state.policy;
    el("policy").onchange = e => { state.policy = e.target.value; };
    el("predict").onclick = guard(async e => {
      const seq = ++state.seq;
      const select = el("policy"), button = e.target;
      button.disabled = select.disabled = true;
      button.textContent = "Running frozen inference…";
      el("error").hidden = true;
      try {
        const input = state.page === "new" ? {prompt:state.prompt} : {case_id:state.selected};
        const run = await api("/api/runs", {study:"datapoint",policy:state.policy,...input});
        if (state.seq !== seq) return;
        state.run = run;
        modernChoices();
      } catch (error) {
        if (seq === state.seq) err(error);
      } finally {
        button.disabled = select.disabled = false;
        button.textContent = "Predict and save decision";
      }
    });
    return;
  }

  const name = id => esc(d.display_names[id]);
  const method = methods[d.policy];
  const selected = d.forecasts[d.policy];
  const same = d.fixed === d.selected;
  const outcome = r.outcome;
  const edit = state.page === "history" ? "" : '<button class="action secondary" id="another">Change policy</button>';
  box.innerHTML = `<div class="twocol">
    <div class="policy"><span class="over">Fixed reference</span><strong>${name(d.fixed)}</strong>
    <p>Highest average training utility</p></div>
    <div class="policy experimental"><span class="over">Experimental · ${method}</span>
    <strong>${name(d.selected)}</strong><p>${pct(selected.means[d.selected])} predicted mean vote share</p></div></div>
    <p class="small">${same ? "Both policies chose the same generator." : "The experimental policy switched generators."}
      ${esc(d.limitations)}</p>
    ${d.tokens > 256 ? '<p class="note">MiniLM truncated the input to 256 tokens.</p>' : ""}
    ${!d.retained_features ? '<p class="note">TF-IDF retained no terms and uses its fitted intercepts.</p>' : ""}
    <div class="actions">${r.reveal_status === "sealed"
      ? '<button class="action" id="reveal">Reveal recorded judgments</button>'
      : r.reveal_status === "no_recorded_outcome" ? "<strong>No recorded benchmark outcome</strong>"
      : "<strong>Recorded votes revealed</strong>"} ${edit}</div>
    ${outcome ? `<section class="note" id="observed"><b>Validation · Metadata only</b>
      <p>Fixed ${pct(outcome.fixed_credit)} · ${method} ${pct(outcome.experimental_credit)}
      · Difference ${sign(100*outcome.difference,2)} pp</p>
      ${esc(outcome.scoring)} ${same ? "One shared recording." : ""}</section>` : ""}
    <div id="rank-panel"></div>
    ${provenance({run_id:r.run_id, created_at:r.created_at, case_id:d.case_id,policy:d.policy,
      ...d.provenance, generators:d.display_names, recorded:outcome, revealed_at:r.revealed_at})}`;
  if (el("another")) el("another").onclick = () => {
    state.seq++; state.run = null; modernChoices();
  };
  if (el("reveal")) el("reveal").onclick = guard(async e => {
    const seq = ++state.seq;
    e.target.disabled = true;
    try {
      const revealed = await api("/api/runs/" + r.run_id + "/reveal",{});
      if (state.seq !== seq) return;
      state.run = revealed;
      modernChoices();
    } finally { e.target.disabled = false; }
  });
  renderRanks(d);
}

function renderRanks(d) {
  const panel = el("rank-panel");
  const models = Object.keys(d.forecasts).reverse();
  const options = d.generators.map(g => `<option value="${esc(g)}">${esc(d.display_names[g])}</option>`).join("");
  panel.innerHTML = `<div class="spread"><h2>Generator ranking</h2>
    <select aria-label="Rank by model" id="rank-policy">${models.map(k =>
      `<option value="${k}">${methods[k]}</option>`).join("")}</select></div>
    <p class="subtle">Mean predicted share across 13 opponents. Changing this view keeps the saved decision intact.</p>
    <div class="twocol diagnosis"><div id="ranking"></div>
    <section class="match"><h3>Pairwise preference</h3>
    <label for="compare-a">Generator A</label><select id="compare-a">${options}</select>
    <label for="compare-b">Generator B</label><select id="compare-b">${options}</select>
    <p class="subtle">Predicted probability that a judge chooses A over B.</p>
    <div id="pair-probabilities"></div></section></div>`;
  const a=el("compare-a"), b=el("compare-b"), model=el("rank-policy");
  model.value=d.policy;
  a.value=d.selected;
  b.value=d.fixed === d.selected ? d.ranking[1] : d.fixed;
  function compare() {
    const idx=d.pairs.findIndex(pair => pair.includes(a.value) && pair.includes(b.value));
    el("pair-probabilities").innerHTML = a.value === b.value ? "Choose two different generators." :
      models.map(k => {
        const q=d.forecasts[k].q[idx];
        return `<div class="spread"><span>${methods[k]}</span><b>${pct(d.pairs[idx][0]===a.value?q:1-q)}</b></div>`;
      }).join("");
  }
  function rank() {
    const f=d.forecasts[model.value];
    el("ranking").innerHTML = f.ranking.map((g,i) => `<div class="rank">
      <small>${i+1}</small><span>${esc(d.display_names[g])}</span>
      <meter min="0" max="1" value="${f.means[g]}" aria-label="Mean share"></meter>
      <b>${pct(f.means[g])}</b></div>`).join("");
  }
  a.onchange=b.onchange=compare;
  model.onchange=rank;
  rank(); compare();
}

function researchResults(data) {
  const dp=data.study==="datapoint", pop=data.population;
  const delta = (x) => `${sign(x.mean*100,2)} pp [${x.ci95.map(n=>sign(n*100,2)).join(", ")}]`;
  el("workspace").innerHTML=`<section class="panel study-panel">
    <div class="spread"><h2>${dp?"Prompt fulfillment and overall quality":"Prompt alignment only"}</h2>
    <span class="tag bad">No advancement</span></div>
    <p>${pop.prompts} validation prompts · ${pop.groups} groups · ${pop.votes.toLocaleString()} votes</p>
    <div class="table-wrap"><table><thead><tr><th>Policy</th><th>Group utility</th><th>Log loss</th></tr></thead>
    <tbody>${Object.entries(data.selection).map(([k,x]) => `<tr><td>${methods[k]}</td>
      <td>${pct(x.mean)}</td><td>${data.log_loss[k]?.mean.toFixed(6) ?? "—"}</td></tr>`).join("")}</tbody></table></div>
    <h3>Paired utility changes · 95% intervals</h3>
    <p>TF-IDF vs fixed · ${delta(data.changes.lexical.fixed)}</p>
    <p>${dp ? "MiniLM vs fixed · "+delta(data.changes.semantic.fixed)
      : "TF-IDF vs matched identity · "+delta(data.changes.lexical.identity)}</p>
    <p class="note">${dp
      ? "TF-IDF always chose Seedance 2.5. MiniLM helped once and hurt twice. Its small log loss improvement over Bradley–Terry did not improve selection."
      : "The lexical gain over the training-fixed choice was uncertain. It trailed the matched identity model. These alignment scores describe a different task and generator cohort."}</p>
    <p class="subtle">Neither reserved partition was evaluated. Results reflect historical human preferences, with repeated judges and limited prompt groups.</p>
    ${provenance({study:data.study,partition:data.partition,sha256:data.source_sha256})}</section>`;
}
