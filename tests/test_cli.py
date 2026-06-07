"""Tests for the CoverGate CLI."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from covergate.cli import main, sample_batch


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, payload: dict) -> Path:
        path = self.dir / "batch.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_sample_writes_file(self):
        out = self.dir / "sample.json"
        rc = main(["sample", "--output", str(out)])
        self.assertEqual(rc, 0)
        self.assertTrue(out.exists())

    def test_sample_batch_is_insurable(self):
        path = self._write(sample_batch())
        rc = main(["underwrite", "--input", str(path)])
        self.assertEqual(rc, 0)

    def test_underwrite_blocked_exits_one(self):
        payload = {
            "policy": {},
            "requests": [
                {"design_id": "x", "requester_reputation": 0.0, "novelty_distance": 1.0,
                 "submission_velocity": 1.0, "concern_sequence_hits": 5,
                 "tool_provenance_verified": False, "exposure_value": 100000.0},
            ],
        }
        path = self._write(payload)
        rc = main(["underwrite", "--input", str(path)])
        self.assertEqual(rc, 1)

    def test_report_writes_markdown(self):
        path = self._write(sample_batch())
        out = self.dir / "report.md"
        rc = main(["report", "--input", str(path), "--output", str(out)])
        self.assertEqual(rc, 0)
        text = out.read_text(encoding="utf-8")
        self.assertIn("CoverGate Underwriting Report", text)
        self.assertIn("Verdict: INSURABLE", text)
        self.assertIn("Evidence Trail", text)
        self.assertIn("not a bound insurance contract", text)

    def test_missing_file_exits_two(self):
        rc = main(["underwrite", "--input", str(self.dir / "nope.json")])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
