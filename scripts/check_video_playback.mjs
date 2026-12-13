// Exercise the installed Chrome decoder over loopback, using the original cached videos.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const tmp = await mkdtemp(path.join(tmpdir(), "framebench-playback-"));
const prefix = path.join(root, "experiments/video-pack-v1");
const readJSON = async (p) => JSON.parse(await readFile(p, "utf8"));
const pack = await readJSON(path.join(prefix, "originals.json"));
const selection = await readJSON(path.join(prefix, "selection.json"));
const shots = process.env.FRAMEBENCH_PLAYBACK_OUTPUT ||
  path.join(root, "experiments/runs/playback-review");
const receipt = {
  browser: "",
  widths_px: [1360, 390],
  cases: {},
  clips: {},
  external_page_requests: [],
  restart_verified: false,
};
const codecEvents = [];
let server, browser, session, origin, serial = 0, buffer = "";
const calls = new Map();
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function stop(child) {
  if (child && child.exitCode === null && child.signalCode === null) {
    const done = once(child, "exit");
    child.kill();
    await done;
  }
}
async function startServer() {
  // Block outgoing server connections at the Python audit hook in this verification process.
  const python = [
    "import runpy, sys",
    "def offline(event,args):",
    "    if event in ('socket.connect','socket.getaddrinfo'): raise RuntimeError('offline readout')",
    "sys.addaudithook(offline)",
    "runpy.run_path('scripts/workbench.py',run_name='__main__')",
  ].join("\n");
  server = spawn(path.join(root, ".venv/bin/python"), [
    "-c",
    python,
    "--db",
    path.join(tmp, "history.sqlite"),
    "serve",
    "--port",
    "0",
  ], { cwd: root, stdio: ["ignore", "pipe", "inherit"] });
  const [chunk] = await Promise.race([
    once(server.stdout, "data"),
    once(server, "exit").then(() => {
      throw Error("test server exited");
    }),
  ]);
  origin = chunk.toString().match(/http:\/\/127\.0\.0\.1:\d+/)?.[0];
  assert.ok(origin);
}
function call(method, params = {}, sessionId = session) {
  const id = ++serial;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      calls.delete(id);
      reject(Error("Timed out: " + method));
    }, 30000);
    calls.set(id, { resolve, reject, timer });
    browser.stdio[3].write(
      JSON.stringify({ id, method, params, sessionId }) + "\0",
    );
  });
}
async function startBrowser() {
  browser = spawn(
    process.env.FRAMEBENCH_CHROME ||
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    [
      "--headless=new",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-sync",
      "--disable-background-networking",
      "--disable-component-update",
      "--proxy-server=http://127.0.0.1:9",
      "--proxy-bypass-list=127.0.0.1;localhost",
      "--autoplay-policy=no-user-gesture-required",
      "--remote-debugging-pipe",
      "--user-data-dir=" + path.join(tmp, "chrome"),
      "about:blank",
    ],
    { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"] },
  );
  browser.stdio[4].setEncoding("utf8");
  browser.stdio[4].on("data", (chunk) => {
    buffer += chunk;
    let pos;
    while ((pos = buffer.indexOf("\0")) >= 0) {
      const raw = buffer.slice(0, pos);
      buffer = buffer.slice(pos + 1);
      if (!raw) continue;
      const m = JSON.parse(raw);
      if (m.method === "Fetch.requestPaused") {
        const allowed = m.params.request.url.startsWith(origin + "/");
        if (!allowed) receipt.external_page_requests.push(m.params.request.url);
        call(allowed ? "Fetch.continueRequest" : "Fetch.failRequest", {
          requestId: m.params.requestId,
          ...(allowed ? {} : { errorReason: "BlockedByClient" }),
        }, m.sessionId).catch(() => {});
      }
      if (
        m.method === "Network.responseReceived" &&
        m.params.response.url.includes("/media/")
      ) {
        const res = m.params.response;
        codecEvents.push({
          url: res.url,
          status: res.status,
          headers: res.headers,
        });
      }
      const pending = calls.get(m.id);
      if (pending) {
        clearTimeout(pending.timer);
        calls.delete(m.id);
        m.error
          ? pending.reject(Error(m.error.message))
          : pending.resolve(m.result);
      }
    }
  });
  receipt.browser = (await call("Browser.getVersion")).product;
  const { targetId } = await call("Target.createTarget", {
    url: "about:blank",
  });
  session = (await call("Target.attachToTarget", { targetId, flatten: true }))
    .sessionId;
  await call("Page.enable");
  await call("Runtime.enable");
  await call("Network.enable");
  await call("Fetch.enable", { patterns: [{ urlPattern: "*" }] });
}
async function evaluate(expression) {
  const r = await call("Runtime.evaluate", {
    expression,
    returnByValue: true,
    awaitPromise: true,
  });
  if (r.exceptionDetails) {
    throw Error(
      r.exceptionDetails.exception?.description || r.exceptionDetails.text,
    );
  }
  return r.result.value;
}
async function wait(test) {
  for (let i = 0; i < 120; i++) {
    if (await evaluate(test)) return;
    await sleep(100);
  }
  throw Error(
    "UI condition timed out: " + test + "; " +
      await evaluate("document.body.innerText.slice(-900)"),
  );
}
async function click(selector) {
  await evaluate(
    "document.querySelector(" + JSON.stringify(selector) + ").click()",
  );
}
async function width(w) {
  await call("Emulation.setDeviceMetricsOverride", {
    width: w,
    height: w === 390 ? 900 : 1080,
    deviceScaleFactor: 1,
    mobile: false,
  });
}
async function screenshot(name, selector) {
  await evaluate(
    "document.querySelector(" + JSON.stringify(selector) +
      ").scrollIntoView({block:'center'})",
  );
  await sleep(150);
  const { data } = await call("Page.captureScreenshot", {
    format: "jpeg",
    quality: 85,
  });
  await writeFile(path.join(shots, name + ".jpg"), Buffer.from(data, "base64"));
}
async function decode(id) {
  const selector = JSON.stringify('[data-clip="' + id + '"] video');
  await wait("document.querySelector(" + selector + ")?.readyState>=2");
  const m = await evaluate(
    "(async()=>{const v=document.querySelector(" + selector + ");" +
      "const start=v.currentTime;v.muted=true;await v.play();await new Promise(r=>setTimeout(r,450));" +
      "const played=v.currentTime;v.pause();const seek=v.duration*0.58;" +
      "await new Promise((ok,fail)=>{v.addEventListener('seeked',ok,{once:true});v.addEventListener('error',fail,{once:true});v.currentTime=seek;});" +
      "await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));" +
      "const c=document.createElement('canvas');c.width=64;c.height=48;const ctx=c.getContext('2d');ctx.drawImage(v,0,0,64,48);" +
      "const rgba=ctx.getImageData(0,0,64,48).data;const reds=rgba.filter((_,i)=>i%4===0);" +
      "return {width:v.videoWidth,height:v.videoHeight,duration_s:v.duration,advance_s:played-start,seek_target_s:seek,seek_result_s:v.currentTime," +
      "decoded_frames:v.getVideoPlaybackQuality().totalVideoFrames,red_range:Math.max(...reds)-Math.min(...reds),controls:v.controls,url:v.currentSrc};})()",
  );
  assert.ok(
    m.width > 0 && m.height > 0 && m.duration_s > 0 && m.advance_s > 0.1 &&
      m.decoded_frames >= 2 && m.red_range > 0 && m.controls,
    id,
  );
  assert.ok(Math.abs(m.seek_target_s - m.seek_result_s) < 0.15);
  const response = codecEvents.find((e) => e.url === m.url && e.status === 206);
  assert.ok(response, "local decoder did not receive byte range " + id);
  delete m.url;
  return { ...m, media_http_status: response.status };
}
async function run() {
  await mkdir(shots, { recursive: true });
  await startServer();
  await startBrowser();
  await width(1360);
  await call("Page.navigate", { url: origin + "/" });
  await wait("document.querySelectorAll('.case-row').length===47");
  await click("#available");
  await wait(
    "document.querySelectorAll('.case-row').length===" +
      pack.included_cases.length,
  );
  assert.equal(
    await evaluate("document.querySelector('#case-count').textContent"),
    pack.included_cases.length + " of 47 cases",
  );
  const search = (term) =>
    evaluate(
      "(()=>{const f=document.querySelector('#find');f.value=" +
        JSON.stringify(term) +
        ";f.dispatchEvent(new Event('input'));})()",
    );
  const dishes = await evaluate(
    "state.cases.filter(c=>state.available.has(c.case_id)&&c.prompt.toLowerCase().includes('cuisine')).length",
  );
  await search("cuisine");
  assert.equal(
    await evaluate("document.querySelector('#case-count').textContent"),
    dishes + " of 47 cases",
  );
  await search("");
  const captured = new Set();
  const decisions = new Map();
  for (const pid of pack.included_cases) {
    const plan = selection.cases[pid];
    const mobile = plan.category === "unchanged" && !captured.has("unchanged");
    await width(mobile ? 390 : 1360);
    await click('[data-case="' + pid + '"]');
    assert.equal(
      await evaluate("document.querySelectorAll('video').length"),
      0,
    );
    const firstClip = Object.values(plan.clips)[0];
    assert.equal(
      await evaluate("fetch('/media/" + firstClip + "').then(r=>r.status)"),
      404,
    );
    await click("#predict");
    await wait("!!document.querySelector('#reveal')");
    await wait(
      "document.querySelectorAll('#selected-media video').length===" +
        Object.keys(plan.clips).length,
    );
    const before = await evaluate("state.run");
    assert.equal(before.reveal_status, "sealed");
    assert.equal(before.outcome, undefined);
    assert.equal(before.decision.case_id, pid);
    assert.equal(before.decision.lexical, plan.choices.lexical);
    assert.equal(before.decision.fixed, plan.choices.fixed);
    assert.equal(
      before.decision.prompt,
      await evaluate("document.querySelector('.prompt').textContent"),
    );
    decisions.set(pid, before.decision);
    assert.equal(
      await evaluate("document.querySelector('#assessment').textContent"),
      "",
    );
    const assets = await evaluate(
      "api('/api/runs/" + before.run_id + "/media')",
    );
    assert.ok(
      !/"(?:category|outcome|utility|difference|fixed_credit|lexical_credit)":/
        .test(JSON.stringify(assets)),
    );
    for (const [generator, id] of Object.entries(plan.clips)) {
      const asset = assets.find((v) => v.clip_id === id);
      assert.equal(
        asset.provenance.archive_member,
        selection.members[id].canonical_path,
      );
      assert.equal(asset.provenance.sha256, pack.clips[id].sha256);
      const label = await evaluate(
        "document.querySelector('[data-clip=" + id + "] b').textContent",
      );
      assert.equal(label, generator);
      receipt.clips[id] = { case_id: pid, generator, ...await decode(id) };
      assert.equal(
        await evaluate("document.documentElement.scrollWidth<=innerWidth"),
        true,
      );
    }
    if (!captured.has(plan.category) && plan.category !== "unfavorable") {
      await screenshot(
        mobile ? "mobile-shared-clip" : "desktop-comparison",
        "#selected-media",
      );
    }
    await click("#reveal");
    await wait(
      "state.run?.reveal_status==='revealed' && document.querySelector('#assessment h2')",
    );
    const after = await evaluate("state.run");
    assert.deepEqual(before.decision, after.decision);
    assert.equal(
      Math.sign(after.outcome.difference),
      { favorable: 1, unfavorable: -1, unchanged: 0 }[plan.category],
    );
    if (!captured.has(plan.category) && plan.category === "unfavorable") {
      await screenshot("revealed-unfavorable", "#choices .actions");
    }
    captured.add(plan.category);
    receipt.cases[pid] = {
      category: plan.category,
      run_id: before.run_id,
      credit_difference: after.outcome.difference,
      clips: Object.values(plan.clips),
      sealed_before_playback: true,
      decision_preserved: true,
    };
  }
  await click("#available");
  const other = await evaluate(
    "state.cases.find(c=>!state.available.has(c.case_id)).case_id",
  );
  await click('[data-case="' + other + '"]');
  await click("#predict");
  await wait(
    "document.querySelector('#selected-media')?.innerText.includes('Metadata only')",
  );
  assert.equal(
    await evaluate("document.querySelectorAll('#selected-media video').length"),
    0,
  );
  await click("#reveal");
  await wait("state.run?.reveal_status==='revealed'");
  receipt.uncached_case = other;
  await stop(server);
  await startServer();
  await call("Page.navigate", { url: origin + "/" });
  await wait("document.querySelectorAll('.case-row').length===47");
  await click("#available");
  assert.equal(
    await evaluate("document.querySelectorAll('.case-row').length"),
    pack.included_cases.length,
  );
  for (const [pid, c] of Object.entries(receipt.cases)) {
    const r = await evaluate("api('/api/runs/" + c.run_id + "')");
    assert.deepEqual(r.decision, decisions.get(pid));
    assert.equal(r.decision.case_id, pid);
    assert.equal(r.reveal_status, "revealed");
    assert.equal(r.outcome.difference, c.credit_difference);
  }
  receipt.restart_verified = true;
  assert.deepEqual(receipt.external_page_requests, []);
  await writeFile(
    path.join(shots, "playback.json"),
    JSON.stringify(receipt, null, 2) + "\n",
  );
  console.log(
    JSON.stringify({
      browser: receipt.browser,
      cases: Object.keys(receipt.cases).length,
      decoded: Object.keys(receipt.clips).length,
      restart: true,
    }),
  );
}
async function checkSharedHistory(url, id) {
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/);
  assert.match(id, /^[0-9a-f]{32}$/);
  origin = url;
  await startBrowser();
  await call("Page.navigate", { url: origin + "/" });
  await wait("document.querySelectorAll('.case-row').length===47");
  await click('[data-page="history"]');
  const row = '[data-run="' + id + '"]';
  await wait("document.querySelector(" + JSON.stringify(row) + ")");
  await click(row);
  await wait("state.run?.run_id===" + JSON.stringify(id));
  assert.equal(await evaluate("state.run.reveal_status"), "sealed");
  await wait("document.querySelectorAll('#selected-media video').length===2");
  await click('[data-page="replay"]');
  await wait("document.querySelectorAll('.case-row').length===47");
  await click(".case-row");
  await click("#predict");
  await wait(
    "state.run?.reveal_status==='sealed' && !!document.querySelector('#reveal')",
  );
  const uiRun = await evaluate("state.run.run_id");
  assert.notEqual(uiRun, id);
  console.log(JSON.stringify({ inspected_mcp_run: id, created_ui_run: uiRun }));
}

try {
  if (process.argv[2] === "--check-shared-history") {
    await checkSharedHistory(process.argv[3], process.argv[4]);
  } else {
    await run();
  }
} finally {
  await stop(browser);
  await stop(server);
  await rm(tmp, { recursive: true, force: true });
}
