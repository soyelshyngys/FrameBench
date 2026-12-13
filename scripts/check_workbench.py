"""Verify actual frozen artifact agreement and exercise CLI/HTTP with an isolated run database."""

import gzip
import json
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import Request, urlopen

import numpy as np

from framebench.readout.frozen import B, file_json
from framebench.workbench.http import LocalServer
from framebench.workbench.service import Archives, Workbench

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def serving(db: Path) -> Iterator[str]:
    app = Workbench(Archives(ROOT), db)
    with LocalServer(app, 0) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


def request(base: str, path: str, body: dict | None = None) -> dict | list:
    call = Request(
        base + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(call, timeout=15) as response:
        return json.load(response)


def verify(db: Path) -> dict:
    a = Archives(ROOT)
    app = Workbench(a, db)
    archive = file_json(ROOT / B / "validation_selections.json")
    cases = app.cases()
    for c in cases:
        d = app.recommend(case_id=c.case_id)
        saved = archive["prompts"][c.case_id]["lexical"]
        assert d.ranking == saved["ranking"]
        np.testing.assert_allclose(
            [d.scores[g] for g in archive["registry"]], saved["scores"], atol=1e-12, rtol=0
        )
    selections = {c.case_id: app.recommend(case_id=c.case_id) for c in cases}
    matched_probs = 0
    with gzip.open(ROOT / B / "validation_predictions.jsonl.gz", "rt") as stream:
        for line in stream:
            r = json.loads(line)
            d = selections.get(r["prompt"])
            if d and d.fixed != d.lexical and {r["a"], r["b"]} == {d.fixed, d.lexical}:
                expected = r["p_a"]["lexical"]
                if r["a"] != d.lexical:
                    expected = 1 - expected
                np.testing.assert_allclose(
                    d.decisive_probability_lexical_over_fixed, expected, atol=1e-12, rtol=0
                )
                matched_probs += 1
    assert matched_probs > 0
    examples = {
        "gain": "prompt_352712499929ababf25ee9b5",
        "loss": "prompt_59d637eafecbbf10c8153585",
        "same": next(
            c.case_id
            for c in cases
            if archive["prompts"][c.case_id]["lexical"]["ranking"][0] == a.fixed
        ),
    }
    runs = []
    with serving(db) as url:
        listed = request(url, "/api/cases")
        assert len(listed) == len(cases) and all(
            set(c) == {"case_id", "prompt", "complete", "generators"} for c in listed
        )
        for kind, pid in examples.items():
            run = request(url, "/api/runs", {"case_id": pid})
            rid = run["run_id"]
            assert "outcome" not in run and run["reveal_status"] == "sealed"
            assert request(url, "/api/runs/" + rid) == run
            result = request(url, f"/api/runs/{rid}/reveal", {})
            assert result["decision"] == run["decision"]
            assert request(url, f"/api/runs/{rid}/reveal", {}) == result
            delta = result["outcome"]["difference"]
            assert np.sign(delta) == {"gain": 1, "loss": -1, "same": 0}[kind]
            cli = subprocess.check_output(
                [
                    sys.executable,
                    "scripts/workbench.py",
                    "--db",
                    str(db),
                    "predict",
                    "--case-id",
                    pid,
                ],
                cwd=ROOT,
            )
            assert json.loads(cli)["decision"] == run["decision"]
            runs.append((rid, result))
        new = request(url, "/api/runs", {"prompt": "A clockwork crane lifting a blue lantern."})
        assert new["reveal_status"] == "no_recorded_outcome" and "outcome" not in new
        assert request(url, "/api/runs/" + new["run_id"] + "/reveal", {}) == new
        s = request(url, "/api/study")
        assert (
            s["pairs"] == file_json(a.path(Path("reports/evidence/phase3c/results.json")))["pairs"]
        )
        for switch in s["slates"]["switches"]:
            test = request(url, "/api/study/" + switch["prompt"])
            assert test["prediction"]["selected"]["lexical"] == switch["selected"]
    with serving(db) as url:
        for rid, r in runs:
            assert request(url, "/api/runs/" + rid) == r
    return {
        "matched_validation_slates": len(cases),
        "score_atol": 1e-12,
        "matched_archived_switch_probabilities": matched_probs,
        "illustrative_cases": {
            k: {"case_id": pid, "lexical_minus_fixed": r["outcome"]["difference"]}
            for (k, pid), (_, r) in zip(examples.items(), runs, strict=True)
        },
        "new_prompt_state": new["reveal_status"],
        "all_test_switches_inspected": len(s["slates"]["switches"]),
        "restored_after_restart": len(runs),
    }


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(verify(Path(tmp) / "runs.sqlite3"), sort_keys=True))
