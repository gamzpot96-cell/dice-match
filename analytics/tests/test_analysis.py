import json
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from run_analysis import OUTPUTS, run
from data_loader import DEFAULT_DATA_DIR
from statistical_analysis import analyze, comparison, holm, lead_comparison
from validate_data import EVENT, MATCH, validate


class AnalysisTests(unittest.TestCase):
    def fixture(self):
        matches = pd.DataFrame([[1, 42, "hard", "easy", 0, None, True,
                                 20, 20, 1, 1, 1, False, False, 0, 0, 1, 0]], columns=MATCH)
        events = pd.DataFrame([[1, 1, 0, "start_shield", 3, float("nan")]], columns=EVENT)
        return matches, events, {"baseSeed": 42, "succeeded": 1, "failed": 0,
                                 "eventRows": 1, "conditions": {"matches": 1}}, []

    def test_valid_draw_and_optional_nulls(self):
        self.assertEqual(validate(*self.fixture(), official=False)["failed"], [])

    def test_bad_reference(self):
        matches, events, meta, failures = self.fixture()
        events.loc[0, "match_id"] = 2
        self.assertIn("event_reference", validate(matches, events, meta, failures, False)["failed"])

    def test_bad_reroll(self):
        matches, events, meta, failures = self.fixture()
        events.loc[0, "event_type"] = "reroll_candidate"
        events.loc[0, "original_value"] = 3
        self.assertIn("reroll_original", validate(matches, events, meta, failures, False)["failed"])

    def test_win_denominators_and_wilson(self):
        r = comparison(6, 2, 2)
        self.assertEqual(r["a_all"]["rate"], .6)
        self.assertEqual(r["a_decisive"]["rate"], .75)
        self.assertLess(r["a_decisive"]["ci"][0], .75)
        self.assertAlmostEqual(r["p"], .2890625)

    def test_holm(self):
        rows = [{"p": v} for v in (.04, .01, .03)]
        holm(rows)
        self.assertEqual([r["p_holm"] for r in rows], [.06, .03, .06])

    def test_first_player_is_a_seat(self):
        m = pd.DataFrame({"winner": [1, 0, None], "first_player": [1, 1, 0],
                          "is_draw": [False, False, True]})
        self.assertEqual(lead_comparison(m)["a_all"]["wins"], 1)
        self.assertEqual(lead_comparison(m)["b_all"]["wins"], 1)

    @unittest.skipUnless(all((DEFAULT_DATA_DIR / name).is_file() for name in ("matches.csv", "dice_events.csv", "metadata.json", "failures.json")), "Official input missing; see analytics/README.md for reproduction")
    def test_integration_and_reproducibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run(out)
            initial = {name: (out / name).read_bytes() for name in OUTPUTS}
            stats = json.loads(initial["statistics.json"])
            self.assertEqual(stats["rq3"]["n"], 274051)
            self.assertEqual(stats["rq1"]["easy-hard"]["a"], "hard")
            self.assertEqual(stats["rq1"]["easy-hard"]["n"], 2000)
            self.assertTrue(all(initial[name].startswith(b"\x89PNG\r\n\x1a\n") for name in OUTPUTS if name.endswith(".png")))
            run(out)
            for name in ("statistics.json", "summary.csv", "validation.json"):
                self.assertEqual(initial[name], (out / name).read_bytes())
