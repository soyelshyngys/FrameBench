"""Verify stdio replay with the SDK client, frozen archives and an isolated database."""

import argparse
import asyncio
import json
import subprocess
import sys
from contextlib import nullcontext
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from mcp import Client, StdioServerParameters

from framebench.dataset import checksum
from framebench.workbench.http import LocalServer
from framebench.workbench.service import Archives, Workbench

ROOT = Path(__file__).resolve().parents[1]
# Apply only in the verification subprocess. The production adapter needs no network.
OFFLINE = """
import runpy, sys
def offline(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo'):
        raise RuntimeError('outbound networking disabled in verification')
sys.addaudithook(offline)
runpy.run_path('scripts/mcp_server.py', run_name='__main__')
"""


async def call(c: Client, tool: str, **arguments: object) -> dict:
    r = await c.call_tool(tool, arguments)
    assert not r.is_error and isinstance(r.structured_content, dict), (tool, r.content)
    return r.structured_content


def assert_sealed(result: dict) -> None:
    assert result["reveal_status"] == "sealed"
    serialized = json.dumps(result)
    for key in (
        "outcome",
        "revealed_at",
        "category",
        "utility",
        "label",
        "fixed_credit",
        "lexical_mean_preference_credit",
        "hindsight_best",
    ):
        assert f'"{key}"' not in serialized


async def verify(db: Path, browser: bool, discover_only: bool = False) -> dict:
    app = Workbench(Archives(ROOT), db)
    result = {
        "sdk": version("mcp"),
        "python": sys.version.split()[0],
        "transport": "stdio",
        "outbound_server_connections_blocked": True,
        "browser_interoperability": False,
        "isolated_history": True,
    }
    # Bind the optional UI socket now to give the SDK authentic review URLs; start it only
    # after the MCP-only decision, retrieval and negative checks have succeeded.
    http = LocalServer(app, 0) if browser else None
    port = http.server_port if http else 8765
    with http or nullcontext():
        params = StdioServerParameters(
            command=sys.executable,
            cwd=ROOT,
            args=["-c", OFFLINE, "--db", str(db), "--review-port", str(port)],
        )
        async with Client(params, read_timeout_seconds=30) as c:
            tools = {t.name: t for t in (await c.list_tools()).tools}
            assert set(tools) == {
                "list_benchmark_cases",
                "create_run",
                "get_run",
                "reveal_benchmark_outcome",
            }
            for name, t in tools.items():
                assert (
                    t.output_schema["properties"]
                    and t.input_schema["additionalProperties"] is False
                )
                assert t.annotations.read_only_hint == (
                    name in ("get_run", "list_benchmark_cases")
                )
            assert not tools["create_run"].annotations.idempotent_hint
            assert tools["reveal_benchmark_outcome"].annotations.idempotent_hint
            result["tools"] = sorted(tools)
            if discover_only:
                return result

            page = await call(
                c, "list_benchmark_cases", search="WESTERN cuisine", cached_only=True
            )
            assert page["partition"] == "validation" and page["total_matches"] == 1
            (case,) = page["cases"]
            assert set(case) == {
                "case_id",
                "prompt",
                "generators",
                "complete_slate",
                "selected_clips_cached",
            }
            assert case["complete_slate"] and case["selected_clips_cached"]
            pid = case["case_id"]
            first = await call(c, "list_benchmark_cases", limit=1)
            next_page = await call(c, "list_benchmark_cases", limit=1, offset=first["next_offset"])
            assert first["cases"][0]["case_id"] < next_page["cases"][0]["case_id"]
            assert first["total_matches"] == len(app.cases())
            invalid = [
                ("list_benchmark_cases", {"limit": 21}),
                ("list_benchmark_cases", {"path": "/tmp"}),
                ("create_run", {"request": {}}),
                ("create_run", {"request": {"case_id": pid, "prompt": "both"}}),
                ("create_run", {"request": {"prompt": 123}}),
                ("create_run", {"request": {"url": "https://invalid.example"}}),
                ("create_run", {"request": {"case_id": "prompt_" + "0" * 24}}),
                (
                    "create_run",
                    {"request": {"case_id": next(iter(app.archives.catalog["test_text"]))}},
                ),
                ("get_run", {"run_id": "bad"}),
                ("get_run", {"run_id": "0" * 32}),
                ("reveal_benchmark_outcome", {"run_id": "0" * 32}),
                ("reveal_benchmark_outcome", {"run_id": "0" * 32, "credit": 1}),
            ]
            for name, args in invalid:
                error = await c.call_tool(name, args)
                assert error.is_error and not error.structured_content, (name, args)
            assert not app.history()
            result["rejected_requests"] = len(invalid)

            r = await call(c, "create_run", request={"case_id": pid})
            assert_sealed(r)
            rid = r["run_id"]
            saved = app.get(rid)
            d = saved["decision"]
            parity = app.recommend(case_id=pid)
            assert (
                r["lexical_ranking"] == parity.ranking
                and r["lexical_ranking_scores"] == parity.scores
            )
            assert r["provenance"] == parity.provenance and r["prompt"] == case["prompt"]
            assert (
                r["decisive_prediction"]["p_a_preferred_given_decisive"]
                == parity.decisive_probability_lexical_over_fixed
            )
            view = await call(c, "get_run", run_id=rid)
            assert_sealed(view)
            assert app.get(rid) == saved and all(view[k] == v for k, v in r.items())
            for clip in view["selected_clips"]:
                cid = clip["clip_id"]
                assert cid == app.archives.catalog["validation"][pid]["clips"][clip["generator"]]
                file = app.archives.clip(cid)
                assert (
                    clip["local_availability"] == "verified" and clip["mime_type"] == "video/mp4"
                )
                assert (
                    clip["sha256"] == checksum(file) and clip["byte_size"] == file.stat().st_size
                )
                assert clip["local_review_url"] == f"http://127.0.0.1:{port}/media/{cid}?run={rid}"
            assert len(view["selected_clips"]) == 2
            if http:
                worker = Thread(target=http.serve_forever)
                worker.start()
                try:
                    stage = json.loads(
                        subprocess.check_output(
                            [
                                "node",
                                "scripts/check_video_playback.mjs",
                                "--check-shared-history",
                                f"http://127.0.0.1:{port}",
                                rid,
                            ],
                            cwd=ROOT,
                            timeout=90,
                            text=True,
                        )
                    )
                    assert stage["inspected_mcp_run"] == rid
                    ui = await call(c, "get_run", run_id=stage["created_ui_run"])
                    assert_sealed(ui)
                    assert ui["prompt"] == app.get(stage["created_ui_run"])["decision"]["prompt"]
                    result["browser_interoperability"] = True
                finally:
                    http.shutdown()
                    worker.join()
            revealed = await call(c, "reveal_benchmark_outcome", run_id=rid)
            again = await call(c, "reveal_benchmark_outcome", run_id=rid)
            assert revealed == again == await call(c, "get_run", run_id=rid)
            assert app.get(rid)["decision"] == d
            o = revealed["outcome"]
            original = app.get(rid)["outcome"]
            assert o["fixed_mean_preference_credit"] == original["fixed_credit"]
            assert o["lexical_mean_preference_credit"] == original["lexical_credit"]
            assert o["opponents_per_generator"] == 11 and o["usable_edges_on_complete_slate"] == 66
            assert o["win_tie_loss_credit"] == {"win": 1, "tie": 0.5, "loss": 0}
            assert o["source"] == "historical_human_annotations"
            result["verified_cached_clips"] = len(view["selected_clips"])
            result["decision_immutable_and_reveal_idempotent"] = True

            partial = next(i for i in app.cases(complete_only=False) if not i.complete)
            r = await call(c, "create_run", request={"case_id": partial.case_id})
            v = await call(c, "get_run", run_id=r["run_id"])
            assert all(
                i["local_availability"] == "missing" and i["local_review_url"] is None
                for i in v["selected_clips"]
            )
            o = (await call(c, "reveal_benchmark_outcome", run_id=r["run_id"]))["outcome"]
            assert not o["scores_against_complete_slate"] and o["lexical_minus_fixed"] is None
            assert o["opponents_per_generator"] is None
            a = await call(c, "create_run", request={"prompt": ""})
            b = await call(c, "create_run", request={"prompt": ""})
            assert a["run_id"] != b["run_id"] and a["retained_lexical_features"] == 0
            fresh = await call(c, "reveal_benchmark_outcome", run_id=a["run_id"])
            assert fresh["reveal_status"] == "no_recorded_outcome" and "outcome" not in fresh
            assert fresh["selected_clips"] == [] and fresh["partition"] is None
            result["missing_clips_incomplete_slate_and_free_text"] = True
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--browser", action="store_true")
    mode.add_argument(
        "--discover-only", action="store_true", help="Verify stdio discovery without a clip pack"
    )
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        receipt = asyncio.run(verify(Path(tmp) / "runs.sqlite3", args.browser, args.discover_only))
    data = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if args.receipt:
        args.receipt.write_text(data)
    print(data, end="")
