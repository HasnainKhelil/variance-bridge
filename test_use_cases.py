"""Regression checks for the synthetic walkthroughs in USE_CASES.md."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from variance_bridge import analyze, summary
from variance_flux import NEW, LOST


ROOT = Path(__file__).resolve().parent
PAIR = tuple(ROOT / "examples" / f"subscriptions-{side}.csv"
             for side in ("budget", "actual"))


class PublicExamples(unittest.TestCase):
    def test_translated_subscription_close(self):
        report = analyze(*PAIR, strict=True)
        self.assertEqual(summary(report), {
            "Budget": 165000, "Price": 12100, "Volume": 13200, "Mix": 0,
            "Yield": 0, "Efficiency": 0, NEW: 36000, LOST: -33000,
            "FX": 14300, "Actual": 207600,
        })
        self.assertEqual([r["Item"] for r, d in zip(report, report.details)
                          if d["flag"]], ["Legacy", "Add-on"])
        self.assertEqual(report.margin["Budget"], 652174)
        self.assertEqual(report.margin["Actual"], 636029)
        self.assertEqual(report.margin["Budget"] +
                         sum(report.margin[k] for k in report.drivers),
                         report.margin["Actual"])

    def test_reported_currency(self):
        totals = summary(analyze(*PAIR, constant=False))
        self.assertNotIn("FX", totals)
        self.assertEqual(totals["Price"], 26400)
        self.assertEqual(totals["Actual"], 207600)

    def test_east_cli(self):
        result = subprocess.run(
            [sys.executable, "-m", "variance_bridge", *PAIR, "--slice", "region=East",
             "--absolute", "308", "--percent", "10", "--json"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        data = json.loads(result.stdout)
        self.assertEqual(data["summary"]["Budget"], 132000)
        self.assertEqual(data["summary"]["Actual"], 171600)
        self.assertEqual([r["Item"] for r, flag in zip(data["rows"], data["flagged"])
                          if flag], ["Core"])


class DownloadEvidence(unittest.TestCase):
    def test_replay_dated_baseline(self):
        from examples.download_stats import summary as describe

        saved = ROOT / "examples" / "pypistats-2026-12-17.json"
        self.assertIn("| 2026-12-17 | 401 |", describe(saved.read_bytes()))

    def test_invalid_or_ambiguous_series_is_not_counted(self):
        from examples.download_stats import summary as describe

        row = dict(category="without_mirrors", downloads=1, date="2026-12-17")
        for records in ([], [row, row], [dict(row, downloads=-1)],
                        [dict(row, category="with_mirrors")]):
            response = dict(package="variance-bridge", type="overall_downloads", data=records)
            with self.subTest(records=records), self.assertRaises(ValueError):
                describe(json.dumps(response).encode())
