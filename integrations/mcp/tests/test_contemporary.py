"""Synthetic modern MCP projections, without gated assets or encoder weights."""

import unittest
from unittest.mock import Mock

from mcp import Client

from framebench.workbench.mcp_adapter import server
from framebench.workbench.service import BenchmarkCase, Workbench


class ContemporaryContract(unittest.IsolatedAsyncioTestCase):
    async def test_explicit_policy_and_readback(self) -> None:
        app = Mock(spec=Workbench)
        ids = ["a", "b"]
        app.cases.return_value = [BenchmarkCase("v", "synthetic", ids, True)]
        app.media.return_value = []
        policy = dict(selected="b", ranking=["b", "a"], means={"a": 0.3, "b": 0.7}, q=[0.3])
        decision = dict(
            study="datapoint",
            policy="semantic",
            mode="benchmark",
            case_id="v",
            prompt="synthetic",
            generators=ids,
            selected="b",
            fixed="a",
            retained_features=3,
            forecasts={"lexical": policy, "semantic": policy},
            pairs=[ids],
            tokens=8,
            provenance={"revision": "fixture"},
            limitations="Experimental only",
        )
        run = dict(
            run_id="b" * 32, created_at="synthetic", reveal_status="sealed", decision=decision
        )
        app.decide.return_value = app.get.return_value = run
        app.reveal.return_value = run | dict(
            reveal_status="revealed", revealed_at="later", outcome=dict(difference=0.1)
        )
        async with Client(server(app)) as client:
            page = await client.call_tool("list_benchmark_cases", {"study": "datapoint"})
            self.assertFalse(page.structured_content["cases"][0]["selected_clips_cached"])
            app.available_cases.assert_not_called()
            args = dict(study="datapoint", policy="semantic", case_id="v")
            created = await client.call_tool("create_run", {"request": args})
            result = created.structured_content
            app.decide.assert_called_once_with(**args)
            self.assertEqual(result["experimental"]["status"], "experimental")
            self.assertEqual(result["probability_against_fixed"]["semantic"]["b"], 0.7)
            self.assertIsNone(result["decisive_prediction"])
            key = {"run_id": run["run_id"]}
            read = (await client.call_tool("get_run", key)).structured_content
            self.assertEqual(read["ranking"], ["b", "a"])
            self.assertNotIn("recorded_vote_shares", read)
            app.reveal.assert_not_called()
            outcome = (await client.call_tool("reveal_benchmark_outcome", key)).structured_content
            self.assertEqual(outcome["recorded_vote_shares"]["difference"], 0.1)
            self.assertFalse(outcome["selected_clips"])

    async def test_reject_scope_and_policy_errors(self) -> None:
        app = Mock(spec=Workbench)
        async with Client(server(app)) as client:
            req = dict(study="datapoint", prompt="draft")
            for item in (
                req,
                req | dict(policy="unknown"),
                req | dict(policy="semantic", partition="test"),
                req | dict(policy="lexical", study="rapidata"),
            ):
                self.assertTrue((await client.call_tool("create_run", {"request": item})).is_error)
            app.decide.assert_not_called()
