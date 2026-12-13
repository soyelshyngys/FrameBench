"""Exercise either clean installation over loopback and the official stdio MCP client."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError

from check_mcp import OFFLINE, call
from check_workbench import request, serving
from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]


async def exercise(db: Path, authorized: bool) -> None:
    server = StdioServerParameters(
        command=sys.executable, cwd=ROOT, args=["-c", OFFLINE, "--db", str(db)]
    )
    params = dict(study="datapoint", policy="semantic")
    with serving(db) as url:
        for study, n in (("datapoint", 45), ("rapidata", 12)):
            result = request(url, f"/api/{study}/study")
            assert result["partition"] == "validation" and result["population"]["prompts"] == n
        status = request(url, "/api/datapoint/status")
        assert all(item["available"] == authorized for item in status.values())
        assert len(request(url, "/api/cases")) == 47
        if authorized:
            from framebench.workbench.contemporary import Datapoint

            archive = Datapoint(ROOT)
            reserved = {
                pid
                for pid, info in archive.split["assignments"].items()
                if info["partition"] == "test" or info["publisher"] == "test"
            }
            assert len(reserved) == 50
            catalog = {case["case_id"] for case in request(url, "/api/datapoint/cases")}
            assert catalog == set(archive.members) and catalog.isdisjoint(reserved)
            # Membership rejection precedes text lookup and all forecasting.
            try:
                request(url, "/api/runs", params | dict(case_id=min(reserved)))
            except HTTPError as exc:
                assert exc.code == 404 and b"Unknown Datapoint validation case" in exc.read()
            else:
                raise AssertionError("Unlisted case accepted")
            assert request(url, "/api/runs") == []
        else:
            try:
                request(url, "/api/runs", params | dict(prompt="A blackbird in snow"))
            except HTTPError as exc:
                assert exc.code == 503 and b"separately provisioned" in exc.read()
            else:
                raise AssertionError("Unexpected public inference")
            assert request(url, "/api/runs") == []
    async with Client(server, read_timeout_seconds=60) as client:
        assert len((await client.list_tools()).tools) == 4
        scope = {"study": "datapoint"} if authorized else {}
        page = await call(client, "list_benchmark_cases", **scope, limit=1)
        assert page["total_matches"] == (45 if authorized else 47)
        case = page["cases"][0]["case_id"]
        options = params if authorized else {}
        fresh = await call(
            client, "create_run", request=options | dict(prompt="A blackbird in snow")
        )
        assert fresh["reveal_status"] == "no_recorded_outcome"
        if authorized:
            assert len(fresh["ranking"]) == 14
        run = await call(client, "create_run", request=options | dict(case_id=case))
        key = dict(run_id=run["run_id"])
        sealed = await call(client, "get_run", **key)
        assert sealed["reveal_status"] == "sealed"
        assert not {"outcome", "recorded_vote_shares"} & sealed.keys()
    route = "/api/runs/" + key["run_id"]
    with serving(db) as url:
        saved = request(url, route)
        assert saved["reveal_status"] == "sealed" and "outcome" not in saved
    async with Client(server, read_timeout_seconds=60) as client:
        outcome = await call(client, "reveal_benchmark_outcome", **key)
        assert outcome["reveal_status"] == "revealed"
        assert outcome == await call(client, "get_run", **key)
    with serving(db) as url:
        revealed = request(url, route)
        assert revealed["decision"] == saved["decision"]
        assert revealed["outcome"] and request(url, route + "/reveal", {}) == revealed
    print(
        json.dumps(
            dict(
                authorized=authorized,
                tools=4,
                history_reopened=True,
                replay=True,
                new_prompt=True,
                aggregate_views=2,
            )
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorized", action="store_true")
    with TemporaryDirectory() as tmp:
        asyncio.run(exercise(Path(tmp) / "isolated.sqlite3", parser.parse_args().authorized))
