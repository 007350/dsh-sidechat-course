"""Synthetic counterexamples and independent regression expectations."""
import csv
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from analysis.ingest import flag, load, phase_one, read_rows
from analysis.metrics import costs, dynamics, strategies, summary
from analysis.models import qwerty
from analysis.reproduce import run

HERE = Path(__file__).resolve().parent
DATA = HERE.parent/"experiments"/"data"
SAMPLE = HERE/"fixtures"/"synthetic.json"


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.source = self.data/"phase1.json"
        self.rows = read_rows(SAMPLE)
        self.source.write_bytes(SAMPLE.read_bytes())

    def save(self):
        self.source.write_text(json.dumps(self.rows), encoding="utf-8")

    def test_real_type_and_immutable(self):
        item = load(self.data)[0]
        self.assertIs(type(item), qwerty)
        self.assertEqual(type(item).__name__, "qwerty")
        with self.assertRaises(FrozenInstanceError):
            item.correct = True
        with self.assertRaises(TypeError):
            summary([vars(item)])

    def test_none_zero_and_false(self):
        first, second = load(self.data)
        self.assertIs(first.correct, False)
        self.assertEqual(first.latency_ms, 0)
        self.assertIsNone(second.latency_ms)
        self.assertIsNone(second.correct)
        self.assertIsNone(first.supported)
        self.assertIs(flag("0"), False)
        self.assertIs(flag("true"), True)
        with self.assertRaises(ValueError):
            flag("unknown")

    def test_observation_is_not_request_and_e4_unscored(self):
        self.rows.extend([{"kind": kind} for kind in ("main", "title", "sidechat-initialization")])
        self.save()
        group = strategies(load(self.data))[0]
        self.assertEqual((group["observations"], group["requests"], group["scored"]), (2, 4, 1))
        self.assertEqual((group["correct"], group["total_fields"], group["evidence_n"]), (0, 2, 0))
        self.assertIsNone(group["supported_correct"])

    def test_invalid_strategy_counts_and_field_bounds(self):
        for patch in (dict(strategy="Z"), dict(modelRequests=-1), dict(correctFields=3),
                      dict(searchCalls=-1), dict(inputTokens=-1), dict(recentCalls=1.25)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                phase_one({**self.rows[0], **patch})

    def test_token_balance(self):
        with self.assertRaisesRegex(ValueError, "buckets"):
            replace(load(self.data)[0], uncached=10, cached=1, written=0, output=5)

    def test_json_and_csv_count_once_and_conflict_reports_row(self):
        def export():
            with (self.data/"phase1.csv").open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(self.rows[0]))
                writer.writeheader()
                writer.writerows(self.rows)
        export()
        self.assertEqual(len(load(self.data)), 2)
        self.rows[0]["modelRequests"] = 5
        export()
        with self.assertRaisesRegex(ValueError, "phase1.csv row 1: conflicting duplicate"):
            load(self.data)

    def test_repeated_question_round_and_attempt_are_distinct(self):
        self.rows.append(dict(self.rows[0], round=2))
        self.rows.append(dict(self.rows[0], attempt=2))
        self.save()
        self.assertEqual(len(load(self.data)), 4)

    def test_end_to_end_and_counterfactual(self):
        out = self.data/"out"
        run(self.data, out)
        before = read_rows(out/"strategy_summary.csv")[0]
        self.assertEqual((before["correct"], before["tokens"]), ("0", "96"))
        self.rows[0].update(fullyCorrect=True, correctFields=2)
        self.save()
        run(self.data, out)
        after = read_rows(out/"strategy_summary.csv")[0]
        self.assertEqual((after["correct"], after["tokens"]), ("1", "96"))
        self.assertIn("|A|1|1|2|2|", (out/"tables.md").read_text(encoding="utf-8"))

    def test_e9_running_and_both_growth_conditions(self):
        rows = [dict(id=f"E9-Q{k}-A", strategy="A", experiment="E9", questionId=f"E9-Q{k}",
                     parentRunning=active, roundPreGrowth=pre, parentRevisionAtSend=3,
                     parentRevisionAfterRound=end)
                for k, (active, pre, end) in enumerate(
                    [(False, True, 4), (True, False, 4), (True, True, 3), (True, True, 4)], 1)]
        (self.data/"phase2.json").write_text(json.dumps(rows), encoding="utf-8")
        rounds, _ = dynamics(load(self.data))
        self.assertEqual([r["strict"] for r in rounds], [False, False, False, True])
        self.assertTrue(all(r["exclusion"] for r in rounds[:3]))


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = load(DATA)

    def test_formal_and_field_denominators(self):
        self.assertEqual(len(self.items), 68)
        first = [r for r in strategies(self.items) if r["stage"] == 1]
        self.assertEqual([r["correct"] for r in first], [6, 8, 8, 8])
        self.assertEqual([r["queries"] for r in first], [2, 8, 5, 2])
        self.assertEqual([r["correct_fields"] for r in first], [11, 18, 18, 18])
        self.assertTrue(all((r["scored"], r["total_fields"]) == (8, 18) for r in first))
        e1 = strategies([x for x in self.items if x.experiment == "E1"])
        self.assertEqual([r["queries"] for r in e1], [0, 3, 0, 0])

    def test_search_timing_and_cost(self):
        rows = [x for x in self.items if x.experiment == "E8"]
        self.assertEqual([x.tokens for x in rows], [13316, 46199, 47226, 13982])
        self.assertEqual([x.requests for x in rows], [1, 3, 3, 1])
        self.assertTrue(all(x.search_same_step and x.search_overlap is False for x in rows[1:3]))
        self.assertEqual([x.correct for x in rows], [False, True, True, True])

    def test_e9_two_denominators(self):
        rounds, comparisons = dynamics(self.items)
        self.assertEqual([r["strict"] for r in rounds], [False]*3+[True])
        self.assertEqual([(r["hints"], r["queries"]) for r in comparisons if r["strategy"] in "BC"],
                         [(4, 5), (2, 5), (1, 2), (1, 2)])

    def test_e10_evidence_is_not_query_count(self):
        a, _, _, d = [x for x in self.items if x.question == "E10-Q1"]
        self.assertEqual((a.correct, a.queries, a.supported, a.source), (True, 0, False, "old_memory"))
        self.assertEqual((d.correct, d.queries, d.supported, d.source), (True, 0, True, "workspace"))

    def test_overrun_is_retained(self):
        ledger, budgets = costs(self.items, read_rows(DATA/"ledger.json"))
        self.assertEqual([(x["observed"], x["tokens"]) for x in ledger if x["scope"] == "total"],
                         [(83, 1297632), (103, 1527268)])
        self.assertEqual([(x["requests"], x["tokens"]) for x in ledger if x["scope"] == "formal"],
                         [(61, 994460), (51, 763331)])
        self.assertEqual((budgets["2"]["overage"], budgets["2"]["within_limit"]), (3, False))
        self.assertEqual(ledger[-1]["titles"], 3)
