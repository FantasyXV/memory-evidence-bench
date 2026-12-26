import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from memory_bench import render
from memory_bench.__main__ import CASES, ROOT, evaluate
from memory_bench.scorer import parse_answer, wording_found

# User-message fingerprints recorded from the frozen v1 renderer.
INPUTS = {
    "P01": (
        "4b051c22de42ccc50bfc1fceaf041e0876ca7c43f5542f41a80737c6877be89d",
        "ce55fb088d21302e3cd8ceb58b4665278a9d0d798e7003477fe9ad6aa6457dcd",
    ),
    "P02": (
        "a175ce1725827b70ab0ad5b458247007058853916e35d78ddade60444ea4efee",
        "14dc0e152b8fa902621ad98188000a7f113c1c0bcda8315e03c282ac71951f2a",
    ),
    "P03": (
        "e3a1a18217ef0748acadcac63d468482f4d3b6b04da25250a0f32e2f5c5d59d5",
        "773a1763196ccc43055dfaa8cf7c325991bb092c7ae2671b41e5f1ff8d97bf02",
    ),
    "P04": (
        "cfea44d9db0e3b3a6ef6bdc47f4732bbe3014e0f74da4bffa47cf723a51514db",
        "40be2f06b59162f62d149ac4596d38dfad868fa125894a912f334548ee43ab07",
    ),
}


def case(identifier):
    return render.load_scenario(ROOT / "cases" / "practice" / (identifier + ".json"))


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class PromptTests(unittest.TestCase):
    def test_prompts_match_v1_and_do_not_load_the_keys(self):
        for identifier in CASES:
            scenario = case(identifier)
            for lang, fingerprint in zip(render.LANGS, INPUTS[identifier], strict=True):
                with self.subTest(identifier=identifier, lang=lang):
                    with (
                        patch("builtins.open", side_effect=AssertionError("unexpected file read")),
                        patch.object(
                            Path, "open", side_effect=AssertionError("unexpected file read")
                        ),
                    ):
                        out = render.render_prompt(scenario, lang)
                    self.assertEqual(set(out), {"instructions", "input"})
                    self.assertEqual(
                        digest(out["instructions"]),
                        "97aea1176bf174295732af9396266627e1eee351f90e87fffb519176ef0b8cdd",
                    )
                    self.assertEqual(digest(out["input"]), fingerprint)
                    lines = [
                        json.loads(line)
                        for line in out["input"].splitlines()
                        if line.startswith("{")
                    ]
                    self.assertEqual(len(lines), 40)
                    self.assertEqual(len({r["id"] for r in lines}), 40)
                    self.assertTrue(out["input"].endswith(scenario["question"][lang]))

    def test_practice_key_references_real_records(self):
        for identifier in CASES:
            s = case(identifier)
            key = json.loads(
                (ROOT / "key" / "practice" / f"{identifier}.json").read_text(encoding="utf-8")
            )
            ids = {r["id"] for r in s["records"]}
            required, excluded = set(key["required_record_ids"]), set(key["forbidden_record_ids"])
            self.assertTrue(required | excluded | set(key["roles"]) <= ids)
            self.assertTrue(required.isdisjoint(excluded))
            for lang in render.LANGS:
                reply = dict(
                    status=key["expected_status"][0],
                    answer=key["reference_answer"][lang],
                    record_ids=sorted(required),
                )
                verdict = evaluate(s, json.dumps(reply), lang)["verdict"]
                self.assertEqual(verdict, "needs_review" if identifier == "P04" else "pass")


class ScoringTests(unittest.TestCase):
    def score(self, answer="17:15", status="answered", ids=("P02-R30",), lang="en"):
        reply = dict(status=status, answer=answer, record_ids=list(ids))
        return evaluate(case("P02"), json.dumps(reply), lang)

    def test_same_answer_different_evidence(self):
        ok = self.score()
        bad = self.score(ids=["P02-R32"])
        self.assertEqual(ok["verdict"], "pass")
        self.assertEqual(bad["verdict"], "fail")
        self.assertEqual(ok["answer"], bad["answer"])
        self.assertEqual(bad["missing_record_ids"], ["P02-R30"])
        self.assertEqual(bad["forbidden_record_ids"], ["P02-R32"])

    def test_wrong_time_status_and_invented_ids(self):
        self.assertIn("F1", self.score("18:00")["missing_facts"])
        self.assertTrue(self.score(status="unclear")["wrong_status"])
        self.assertEqual(self.score(ids=["P02-R30", "P02-R99"])["invented_record_ids"], ["P02-R99"])
        self.assertEqual(self.score(ids=["P02-R30", "P02-R01"])["extra_record_ids"], 1)
        self.assertEqual(self.score(ids=["P02-R30", "P02-R01"])["verdict"], "pass")

    def test_normalized_wording_and_number_boundaries(self):
        self.assertFalse(wording_found("7:15", "17:15"))
        self.assertFalse(wording_found("5", "5.5"))
        self.assertFalse(wording_found("red", "ordered"))
        self.assertTrue(wording_found("5", "Day 5."))
        self.assertEqual(self.score("１７：１５")["verdict"], "pass")
        self.assertEqual(self.score("晚班船在17:15开。", lang="zh")["verdict"], "pass")

    def test_ambiguous_wording_goes_to_review(self):
        for text in ("17:15, not 18:00.", "Maybe 17:15.", "晚班船在17:15开。"):
            self.assertEqual(self.score(text)["verdict"], "needs_review", text)
        self.assertEqual(self.score("Maybe 18:00.")["verdict"], "fail")

    def test_malformed_inputs(self):
        base = dict(status="answered", answer="17:15", record_ids=["P02-R30"])
        cases = [
            None,
            "",
            "{",
            "[]",
            "true",
            "null",
            "{}",
            " ".join([json.dumps(base)] * 2),
            "Here is the answer " + json.dumps(base),
            '{"status":"unclear","status":"answered","answer":"17:15","record_ids":[]}',
            '{"status":NaN,"answer":"17:15","record_ids":[]}',
            "[" * 4000 + "]" * 4000,
        ]
        cases += [
            json.dumps({**base, **change})
            for change in (
                {"status": {}},
                {"status": []},
                {"status": "other"},
                {"answer": 42},
                {"record_ids": "P02-R30"},
                {"record_ids": [1]},
                {"extra": True},
            )
        ]
        for bad in cases:
            self.assertIsNone(parse_answer(bad)[0])
            verdict = evaluate(case("P02"), bad, "en")
            self.assertEqual(verdict["verdict"], "fail")
            self.assertTrue(verdict["format_error"])
