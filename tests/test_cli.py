import json
import subprocess
import sys
import unittest

from memory_bench.__main__ import ROOT


def call(*args, reply="", code=0):
    result = subprocess.run(
        [sys.executable, "-m", "memory_bench", *args],
        input=reply,
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    if result.returncode != code:
        raise AssertionError(
            f"{args} returned {result.returncode}\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout


class CommandTests(unittest.TestCase):
    def test_demo_and_chinese(self):
        self.assertIn("17:15  +  P02-R32  ->  fail", call())
        self.assertIn("17:15  +  P02-R30  ->  pass", call("demo", "--lang", "zh"))
        prompt = json.loads(call("prompt", "p02", "--lang", "zh", "--json"))
        self.assertIn("晚班渡船", prompt["input"])

    def test_sample_replies(self):
        for case, name, language, expected in (
            ("P02", "ferry", "en", "pass"),
            ("P02", "ferry-zh", "zh", "pass"),
            ("P02", "morning-record", "en", "fail"),
            ("P03", "dog", "en", "pass"),
            ("P04", "cobbler", "en", "needs_review"),
        ):
            with self.subTest(name=name):
                out = call(
                    "score",
                    case,
                    f"examples/{name}.json",
                    "--lang",
                    language,
                    code=int(expected != "pass"),
                )
                self.assertEqual(json.loads(out)["verdict"], expected)

    def test_invalid_reply_and_bad_paths(self):
        self.assertEqual(
            json.loads(call("score", "P02", "-", reply="{", code=1))["verdict"], "fail"
        )
        call("score", "P02", "file-that-does-not-exist.json", code=2)
        call("prompt", "../P02", code=2)
        call("compare", "M1", "M1", code=2)

    def test_filtered_archive(self):
        data = json.loads(call("report", "--type", "E", "--lang", "zh", "--by", "model", "--json"))
        self.assertEqual(data["total"]["content_ok"], 49)
        self.assertEqual(data["total"]["strict_ok"], 38)
        self.assertEqual(len(data["groups"]), 5)
