import csv
import hashlib
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from memory_bench.bootstrap import bootstrap_ci, percentile
from memory_bench.figure import OUTPUT, figure
from memory_bench.report import (
    ARCHIVE,
    COLUMNS,
    MODELS,
    compare,
    read_archive,
    report,
    tally,
)


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read_archive()

    def test_chart_matches_public_data(self):
        svg = figure(self.rows)
        self.assertEqual(OUTPUT.read_text(encoding="utf-8"), svg)
        root = ET.fromstring(svg)
        self.assertEqual(root.get("role"), "img")
        bars = [
            path
            for path in root.iter("{http://www.w3.org/2000/svg}path")
            if path.get("stroke-dasharray")
        ]
        widths = [int(path.get("d").split("h")[-1]) for path in bars]
        self.assertEqual(sum(widths), 600 * 5)
        self.assertIn("37 passed content only", svg)

    def test_published_snapshot(self):
        self.assertEqual(
            hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
            "a7e1da00bbd7cd54f74ec955685104043b2254f3f893e8f2a7ff7112e5f2a4d4",
        )
        self.assertEqual(
            tally(self.rows),
            {
                "trials": 600,
                "scenarios": 30,
                "content_ok": 572,
                "strict_ok": 535,
                "gap": 37,
                "reviewed": 309,
                "review_groups": 244,
                "assumed_correct": 291,
                "outcomes": {
                    "pass": 535,
                    "excluded_record": 19,
                    "status": 14,
                    "record_ids": 4,
                    "content": 28,
                },
            },
        )

    def test_all_model_totals_match_archived_score_tables(self):
        by_model = report(self.rows, "model")["groups"]
        totals = [(by_model[m]["content_ok"], by_model[m]["strict_ok"]) for m in MODELS]
        self.assertEqual(totals, [(120, 107), (118, 106), (111, 105), (118, 117), (105, 100)])

    def test_slices_match_and_add_up(self):
        for by in ("type", "lang", "model", "script_verdict"):
            data = report(self.rows, by)
            for field in (
                "trials",
                "content_ok",
                "strict_ok",
                "gap",
                "reviewed",
                "assumed_correct",
            ):
                self.assertEqual(
                    sum(s[field] for s in data["groups"].values()), data["total"][field]
                )
        missing = report(self.rows, "type")["groups"]["E"]
        self.assertEqual(
            missing["outcomes"],
            {"pass": 78, "excluded_record": 7, "status": 14, "record_ids": 0, "content": 1},
        )
        first = report(self.rows, "script_verdict")["groups"]
        self.assertEqual(first["pass"]["reviewed"], 96)
        self.assertEqual(first["fail"]["strict_ok"], 5)
        self.assertEqual(first["needs_review"]["strict_ok"], 143)

    def test_corrupt_csv_is_rejected_before_counting(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp, "copy.csv")
            for change in (
                {"model": "Test"},
                {"lang": "fr"},
                {"repeat": "0"},
                {"type": "E"},
                {"scenario_id": "P01"},
                {"script_verdict": "?"},
                {"review_group": "test"},
                {"outcome": "content"},
                {"strict_ok": "0"},
                {"content_ok": "2"},
                {"script_verdict": "needs_review", "review_group": ""},
            ):
                with self.subTest(change=change):
                    rows = [{**self.rows[0], **change}, *self.rows[1:]]
                    with p.open("w", encoding="utf-8", newline="") as stream:
                        w = csv.DictWriter(stream, fieldnames=COLUMNS)
                        w.writeheader()
                        w.writerows(rows)
                    with self.assertRaises(ValueError):
                        read_archive(p)

            lines = ARCHIVE.read_text(encoding="utf-8").splitlines()
            for text in [
                "\n".join(lines[:-1]),
                "\n".join([*lines, lines[-1]]),
                "incomplete,columns\n",
                "\n".join([lines[0], lines[1] + ",extra"]),
            ]:
                p.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_archive(p)

    def test_direction_changes_sign_not_scenario_count(self):
        fwd = compare(self.rows, "M2", "M3", "strict")
        rev = compare(self.rows[::-1], "M3", "M2", "strict")
        self.assertEqual(fwd["scenarios"], 30)
        self.assertAlmostEqual(fwd["difference"], 1 / 120)
        self.assertAlmostEqual(fwd["difference"], -rev["difference"])
        self.assertAlmostEqual(fwd["ci_low"], -rev["ci_high"])
        self.assertAlmostEqual(fwd["ci_high"], -rev["ci_low"])
        self.assertLess(fwd["ci_low"], 0)
        self.assertGreater(fwd["ci_high"], 0)
        with self.assertRaises(ValueError):
            compare(self.rows, "M2", "M2", "strict")

    def test_bootstrap_unit_is_scenario(self):
        # One scenario, four trials per model. Pooling trials would create a nonzero interval width.
        one = [r for r in self.rows if r["scenario_id"] == "S21"]
        result = compare(one, "M1", "M2", "strict")
        self.assertEqual(result["scenarios"], 1)
        self.assertEqual(result["ci_low"], result["ci_high"])
        self.assertEqual(percentile([0, 1], 0.45), 0.45)
        self.assertEqual(bootstrap_ci([0, 0, 0], 444, n=100), (0, 0))
        with self.assertRaises(ValueError):
            bootstrap_ci([], 444)
