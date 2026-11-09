from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from tooling.certification_storage import retirement_record


class RetirementTests(unittest.TestCase):
    def setUp(self):
        (Path.cwd() / "target").mkdir(exist_ok=True)

    def fixture(self, root):
        worktree, output = root / "source", root / "durable"
        (worktree / "core/internal/target/debug/incremental").mkdir(parents=True)
        output.mkdir()
        payload = b"original producer bytes"
        (output / "result.json").write_bytes(payload)
        return dict(
            worktree=worktree,
            output=output,
            source_sha="a" * 40,
            purpose="readiness",
            status="passed",
            source_clean=True,
            preserved=[
                dict(
                    path="result.json",
                    size_bytes=len(payload),
                    sha256=hashlib.sha256(payload).hexdigest(),
                )
            ],
        )

    def test_only_verified_terminal_clean_run_offers_exact_leaves_for_review(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd() / "target") as name:
            args = self.fixture(Path(name))
            result = retirement_record(**args)
            self.assertTrue(result["retirement_review_ready"])
            self.assertFalse(result["authoritative"])
            self.assertEqual(0, result["optional_incremental_budget_bytes"])
            self.assertEqual(
                [str(args["worktree"] / "core/internal/target/debug/incremental")],
                result["candidate_leaves"],
            )
            self.assertTrue((args["output"] / "result.json").exists())
            for change in (
                {"status": "failed"},
                {"status": "running"},
                {"source_clean": False},
                {"preserved": []},
            ):
                self.assertFalse(
                    retirement_record(**(args | change))["retirement_review_ready"]
                )

    def test_tampering_missing_or_escaping_evidence_blocks_retirement(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd() / "target") as name:
            args = self.fixture(Path(name))
            item = args["preserved"][0]
            for change in (
                {"sha256": "0" * 64},
                {"size_bytes": 0},
                {"path": "../outside"},
            ):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    retirement_record(**(args | {"preserved": [item | change]}))
            (args["output"] / "result.json").unlink()
            with self.assertRaises(OSError):
                retirement_record(**args)

    def test_evidence_inside_scratch_and_ambiguous_source_are_rejected(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd() / "target") as name:
            args = self.fixture(Path(name))
            for change in ({"output": args["worktree"]}, {"source_sha": "short"}):
                with self.assertRaises(ValueError):
                    retirement_record(**(args | change))
