"""Offline SDK contract tests against a synthetic workbench, with no archive or clip files."""

import unittest
from unittest.mock import Mock

from mcp import Client

from framebench.workbench.mcp_adapter import server
from framebench.workbench.service import BenchmarkCase, Workbench


class AdapterContract(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.case_id = "prompt_" + "1" * 24
        self.run_id = "a" * 32
        self.app = Mock(spec=Workbench)
        self.saved = {
            "run_id": self.run_id,
            "created_at": "synthetic",
            "reveal_status": "sealed",
            "decision": {
                "mode": "benchmark",
                "case_id": self.case_id,
                "prompt": "synthetic",
                "generators": ["a", "b"],
                "supported_generators": ["a", "b"],
                "fixed": "a",
                "fixed_generator": "a",
                "lexical": "b",
                "ranking": ["b", "a"],
                "scores": {"a": 0.1, "b": 0.2},
                "retained_features": 1,
                "decisive_probability_lexical_over_fixed": 0.525,
                "provenance": {"fixture": True},
            },
        }
        self.app.get.return_value = self.saved
        self.app.decide.return_value = self.saved
        self.app.cases.return_value = [BenchmarkCase(self.case_id, "synthetic", ["a", "b"], True)]
        self.app.available_cases.return_value = []

    async def test_discovery_and_creation_use_only_decision_operations(self) -> None:
        async with Client(server(self.app)) as c:
            page = await c.call_tool("list_benchmark_cases", {"search": "SYNTHETIC"})
            self.assertEqual(page.structured_content["total_matches"], 1)
            run = await c.call_tool("create_run", {"request": {"case_id": self.case_id}})
            self.assertFalse(run.is_error)
            self.assertNotIn("outcome", run.structured_content)
            self.app.decide.assert_called_once_with(case_id=self.case_id)
            self.app.get.assert_not_called()
            self.app.media.assert_not_called()
            self.app.reveal.assert_not_called()

    async def test_malformed_writes_never_reach_the_store(self) -> None:
        async with Client(server(self.app)) as c:
            for args in (
                {"request": {"case_id": self.case_id, "prompt": "conflicting"}},
                {"request": {"prompt": "valid"}, "local_review_url": "/tmp/clip"},
            ):
                self.assertTrue((await c.call_tool("create_run", args)).is_error)
            self.app.decide.assert_not_called()

    async def test_manual_or_corrupt_cache_has_no_verified_review_reference(self) -> None:
        base = {
            "clip_id": "clip_synthetic",
            "generator": "a",
            "policies": ["fixed"],
            "url": "/media/clip_synthetic",
            "cached": True,
            "issue": None,
        }
        async with Client(server(self.app)) as c:
            for item, status in [
                (base, "unverified"),
                (base | {"cached": False, "issue": "bad hash"}, "integrity_failure"),
            ]:
                self.app.media.return_value = [item]
                result = await c.call_tool("get_run", {"run_id": self.run_id})
                (clip,) = result.structured_content["selected_clips"]
                self.assertEqual(clip["local_availability"], status)
                self.assertIsNone(clip["local_review_url"])
                self.assertIsNone(clip["sha256"])
                self.assertNotIn("outcome", result.structured_content)
                self.app.reveal.assert_not_called()
