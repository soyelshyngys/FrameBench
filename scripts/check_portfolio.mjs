// Run from the research root with the isolated static preview listening on port 8877.
import { tmpdir } from "node:os";
import { spawn } from "node:child_process";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { once } from "node:events";
const profile = await mkdtemp(tmpdir() + "/framebench-preview-");
const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));
const c = spawn(
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  [
    "--user-data-dir=" + profile,
    "--no-first-run",
    "--no-default-browser-check",
    "--headless=new",
    "--disable-sync",
    "--disable-background-networking",
    "--remote-debugging-pipe",
    "--disable-component-update",
    "--proxy-server=http://127.0.0.1:9",
    "--proxy-bypass-list=127.0.0.1",
    "about:blank",
  ],
  { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"] },
);
let sessionId,
  seq = 0,
  buffer = "",
  calls = new Map();
const errors = [];
c.stdio[4].setEncoding("utf8");
c.stdio[4].on("data", (x) => {
  buffer += x;
  let p;
  while ((p = buffer.indexOf("\0")) >= 0) {
    const m = JSON.parse(buffer.slice(0, p));
    buffer = buffer.slice(p + 1);
    let r = calls.get(m.id);
    if (r) {
      calls.delete(m.id);
      m.error ? r[1](Error(m.error.message)) : r[0](m.result);
    }
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error")
      errors.push("console.error");
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error")
      errors.push(m.params.entry.text);
    if (m.method === "Runtime.exceptionThrown")
      errors.push(m.params.exceptionDetails.exception?.description);
  }
});
function call(method, params = {}) {
  return new Promise((ok, no) => {
    let id = ++seq;
    calls.set(id, [ok, no]);
    c.stdio[3].write(JSON.stringify({ method, params, id, sessionId }) + "\0");
  });
}
async function ev(expression) {
  let r = await call("Runtime.evaluate", {
    expression,
    returnByValue: true,
    awaitPromise: true,
  });
  if (r.exceptionDetails)
    throw Error(
      r.exceptionDetails.exception?.description || r.exceptionDetails.text,
    );
  return r.result.value;
}
async function dims(width, height, deviceScaleFactor = 1) {
  await call("Emulation.setDeviceMetricsOverride", {
    width,
    height,
    mobile: width < 600,
    deviceScaleFactor,
  });
}
async function go(url) {
  let r = await call("Page.navigate", { url });
  if (r.errorText) console.log("error", r.errorText);
  await sleep(250);
}
async function shot(name, fmt = "png") {
  let r = await call("Page.captureScreenshot", {
    format: fmt,
    ...(fmt === "jpeg" ? { quality: 86 } : {}),
  });
  await writeFile(name, Buffer.from(r.data, "base64"));
}
async function stop() {
  c.kill();
  await once(c, "exit");
  await rm(profile, { recursive: true, force: true });
}
const page = await call("Target.createTarget", { url: "about:blank" });
sessionId = (
  await call("Target.attachToTarget", {
    targetId: page.targetId,
    flatten: true,
  })
).sessionId;
await call("Page.enable");
await call("Log.enable");
await call("Runtime.enable");
import assert from "node:assert/strict";
import { mkdir, readFile } from "node:fs/promises";
const base = "http://127.0.0.1:8877/";
const out = process.cwd() + "/experiments/runs/portfolio-review/";
await mkdir(out, { recursive: true });
const links = new Set();
const collect = async () => {
  for (const href of await ev("Array.from(document.links,a=>a.href)"))
    links.add(href);
};
const full = !process.argv.includes("--quick");
const click = async (s) => {
  await ev("document.querySelector(" + JSON.stringify(s) + ").click()");
  await sleep(105);
  await collect();
};
try {
  for (let w of full ? [1440, 390, 320, 768, 1024] : [1440, 390]) {
    await dims(
      w,
      w === 1440 ? 1000 : w === 390 ? 844 : 960,
      full && w >= 390 && w !== 768 && w !== 1024 ? 2 : 1,
    );
    await call("Emulation.setTouchEmulationEnabled", { enabled: w < 600 });
    await go(base);
    for (let id of [
      "benchmarks",
      "compare",
      "playground",
      "methodology",
      "developers",
      "overview",
      "leaders",
      "research",
    ]) {
      await go(base + "#" + id);
      await sleep(w === 1440 || w === 390 ? 1000 : 380);
      await collect();
      assert.equal(await ev("document.querySelectorAll('main h1').length"), 1);
      assert.equal(await ev("document.body.className"), id);
      console.log(
        w,
        id,
        await ev(
          "[document.body.scrollWidth,document.body.innerText.slice(0,38),document.body.scrollHeight]",
        ),
      );
      assert.equal(await ev("document.body.scrollWidth"), w);
      if ([1440, 390].includes(w)) {
        await shot(out + id + w + ".png");
        if (full) {
          await call("Emulation.setEmulatedMedia", {
            features: [{ name: "prefers-reduced-motion", value: "reduce" }],
          });
          await sleep(180);
          assert(await ev("document.getAnimations().length===0"));
          let h = await ev("document.body.scrollHeight");
          let data = await call("Page.captureScreenshot", {
            captureBeyondViewport: true,
            clip: { x: 0, y: 0, width: w, height: h, scale: 1 },
          });
          await writeFile(
            out + id + w + "-full.png",
            Buffer.from(data.data, "base64"),
          );
          await call("Emulation.setEmulatedMedia", { features: [] });
        }
      }
      if (!full) continue;
      assert(
        await ev(
          "performance.getEntriesByType('resource').every(e=>e.name.startsWith(location.origin+'/'))",
        ),
      );
      if (id === "benchmarks") {
        for (const k of ["rapidata", "historical", "datapoint"]) {
          await click('[data-cohort="' + k + '"]');
          await click('[data-measure="brier"]');
          await click('[data-measure="log_loss"]');
          if (k === "historical") await click('[data-measure="accuracy"]');
          else {
            await click('[data-measure="calibration"]');
            assert(
              await ev('document.querySelectorAll(".scatter circle").length>1'),
            );
            await ev(
              "document.querySelector('#calPolicy').selectedIndex=0;document.querySelector('#calPolicy').dispatchEvent(new Event('change'));true",
            );
          }
          await click('[data-measure="utility"]');
        }
        await click("#matrixToggle");
        assert.equal(
          await ev('document.querySelectorAll("[data-match]").length'),
          182,
        );
        assert.equal(await ev("document.body.scrollWidth"), w);
        if (w === 1440) {
          await ev(
            "document.querySelector('#matrix').scrollIntoView({block:'center'})",
          );
          await sleep(200);
          await shot(out + "matrix.png");
        }
        await click('[data-match="seedance-2.5|gemini-omni-1.1-flash"]');
        assert.equal(await ev("location.hash"), "#compare");
      }
      if (id === "compare") {
        const left = await ev(
          'document.querySelector(".duelValues b").textContent',
        );
        await click("#swap");
        assert.equal(
          await ev(
            'document.querySelector(".duelValues b:last-child").textContent',
          ),
          left,
        );
        for (const k of ["historical", "rapidata", "datapoint"]) {
          await click('[data-cohort="' + k + '"]');
          if (k === "historical")
            assert(
              await ev(
                "document.querySelector('#pairForecast').innerText.includes('decisive')",
              ),
            );
          await ev(
            "document.querySelector('#second').value=document.querySelector('#first').value;document.querySelector('#second').dispatchEvent(new Event('change'));true",
          );
          assert(
            await ev(
              'document.querySelector("#first").value!==document.querySelector("#second").value',
            ),
          );
        }
        await click('[data-cohort="datapoint"]');
      }
      if (id === "playground") {
        assert(
          (await ev(
            '!performance.getEntriesByType("resource").some(e=>e.name.includes("judgments"))',
          )) || w !== 1440,
        );
        for (const [key, msg] of [
          ["chinese", "helped"],
          ["western", "hurt"],
          ["horses", "Same recorded clip"],
        ]) {
          await click('[data-sample="' + key + '"]');
          await click("#predict");
          assert(
            await ev(
              "document.querySelector('#outcome').textContent.includes('Reveal')",
            ),
          );
          await click("#reveal");
          assert(
            (
              await ev("document.querySelector('#outcome').textContent")
            ).includes(msg),
          );
          if (key === "chinese" && [1440, 390].includes(w)) {
            await ev(
              "document.querySelector('#lab').scrollIntoView({block:'center'})",
            );
            await sleep(230);
            await shot(out + "prediction" + w + ".png");
          }
        }
        await click('[data-sample="custom"]');
        assert(await ev("document.querySelector('#predict').disabled"));
        await ev(
          "document.querySelector('textarea').value='qzxwvv';document.querySelector('textarea').dispatchEvent(new Event('input'));true",
        );
        await click("#predict");
        assert(
          await ev(
            "document.querySelector('#decision').innerText.includes('No familiar')&&!document.querySelector('#reveal')",
          ),
        );
        await ev(
          "document.querySelector('textarea').value='The blue horse <b> runs';document.querySelector('textarea').dispatchEvent(new Event('input'));true",
        );
        assert(await ev("!document.querySelector('#prob')"));
        await click("#predict");
        assert(
          await ev(
            "document.querySelector('#outcome').textContent.includes('No recorded')&&document.querySelectorAll('.rankitem').length===12",
          ),
        );
        await click("[data-seed]");
        await click("#predict");
        assert(
          await ev(
            "!!document.querySelector('#prob')&&!document.querySelector('#reveal')",
          ),
        );
        await click('[data-mode="record"]');
        assert.equal(
          await ev('document.querySelectorAll(".forecastRow").length'),
          14,
        );
        await click('[data-mode="live"]');
        await click('[data-sample="chinese"]');
      }
      if (id === "methodology") {
        await click("#advance");
        assert(
          await ev(
            "document.querySelector('.lessonSteps article').innerText.includes('before scoring')",
          ),
        );
        await click('[data-stage="0"]');
        await click(".explain summary");
      }
      if (id === "developers") {
        for (const k of [0, 2, 3, 1]) await click('[data-layer="' + k + '"]');
        for (const k of [1, 2, 3, 0]) await click('[data-tool="' + k + '"]');
        assert(
          await ev(
            "document.querySelector('.toolbox pre').innerText.includes('limit')",
          ),
        );
      }

      if (id === "overview") {
        await ev("document.querySelector('#guide').focus()");
        await click("#guide");
        assert(await ev("document.activeElement.id==='dialogTitle'"));
        await click("#forward");
        await click("#back");
        for (let i = 1; i <= 7; i++) {
          assert(
            await ev(
              "document.querySelector('.walk small').textContent.endsWith('" +
                i +
                " of 7') && document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth",
            ),
          );
          await click("#forward");
        }
        assert(
          await ev(
            "!document.querySelector('dialog').open&&document.activeElement.id==='guide'",
          ),
        );
        await click("#guide");
        await call("Input.dispatchKeyEvent", {
          type: "keyDown",
          key: "Escape",
          code: "Escape",
          windowsVirtualKeyCode: 27,
        });
        await sleep(75);
        assert(await ev("!document.querySelector('dialog').open"));
        await click("#expand");
        assert.equal(
          await ev(
            'document.querySelectorAll(".choices>div:not([hidden])").length',
          ),
          14,
        );
        await click("#expand");
        if (w < 1000) {
          await click(".burger");
          assert.equal(
            await ev(
              'document.querySelector("nav").classList.contains("open")',
            ),
            true,
          );
          await call("Input.dispatchKeyEvent", {
            type: "keyDown",
            key: "Escape",
            code: "Escape",
            windowsVirtualKeyCode: 27,
          });
        }
      }
      if (id === "leaders") {
        await ev("document.querySelector('.result').focus()");
        for (const type of ["keyDown", "keyUp"])
          await call("Input.dispatchKeyEvent", {
            type,
            key: "Enter",
            text: type === "keyDown" ? "\r" : "",
            code: "Enter",
            windowsVirtualKeyCode: 13,
          });
        assert(await ev("document.querySelector('dialog').open"));
        await click("#close");
        for (let [study, n] of [
          ["historical", 12],
          ["rapidata", 10],
          ["datapoint", 14],
        ]) {
          await click('[data-key="' + study + '"]');
          await click('[data-part="train"]');
          assert.equal(
            await ev("document.querySelectorAll('.result').length"),
            n,
          );
          await click('[data-part="validation"]');
          await click(".result");
          assert(await ev("!!document.querySelector('dialog[open]')"));
          await click("#close");
        }
        await click('[data-sort="utility"]');
        assert.equal(
          await ev("document.querySelector('.result').dataset.arm"),
          "pika-2.5",
        );
        await ev(
          "var field=document.querySelector('input');field.value='seedance';field.dispatchEvent(new Event('input'));true",
        );
        assert.equal(
          await ev("document.querySelectorAll('.result').length"),
          1,
        );
        if (w === 1440) {
          await call("Browser.setDownloadBehavior", {
            behavior: "allow",
            downloadPath: profile,
          });
          await click("#csv");
          await sleep(380);
          const csv = await readFile(
            profile + "/framebench-datapoint-validation.csv",
            "utf8",
          );
          assert(csv.includes("seedance-2.5") && csv.split("\n").length === 2);
        }
        await ev('field.value="";field.dispatchEvent(new Event("input"));true');
        await click('[data-key="datapoint"]');
      }
      if (id === "research") {
        for (let k of ["full_gap", "half_in_sample", "half_disjoint"]) {
          await click('[data-panel="' + k + '"]');
          assert.equal(
            await ev(
              "document.querySelectorAll('.ballot .blue,.ballot .green,.ballot .both').length",
            ),
            k === "full_gap" ? 20 : 10,
          );
          if (k === "half_disjoint")
            assert(
              await ev(
                "[...document.querySelectorAll('.ballot i')].map(el=>el.className).join(',')==='blue,blue,blue,blue,blue,,,,,,,,,,,green,green,green,green,green'",
              ),
            );
        }
        for (let k of ["categories", "switches", "power", "panels"]) {
          await click('[data-topic="' + k + '"]');
          assert.equal(await ev("document.body.scrollWidth"), w);
          if (k === "power") await click('[data-power="2"]');
          if (k === "categories" && w === 1440) {
            await sleep(500);
            await shot(out + "categories.png");
          }
        }
        await click("[data-method]");
        await click("#close");
      }
    }
  }
  for (const href of links) {
    const u = new URL(href);
    if (u.origin === new URL(base).origin) {
      if (u.hash)
        assert(
          [
            "#overview",
            "#leaders",
            "#benchmarks",
            "#compare",
            "#playground",
            "#research",
            "#methodology",
            "#developers",
            "#content",
          ].includes(u.hash),
          href,
        );
      assert((await fetch(href, { method: "HEAD" })).ok, href);
    }
  }
  await writeFile(
    out + "links.json",
    JSON.stringify([...links].sort(), null, 2),
  );
  console.log("links", links.size, "errors", errors);
  assert.equal(errors.length, 0);
} finally {
  await stop();
}
