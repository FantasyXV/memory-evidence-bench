"""Run from the repository root with python -m memory_bench."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import render
from .report import MODELS, TYPES, compare, read_archive, report
from .scorer import score_reply

ROOT = Path(__file__).resolve().parents[1]
CASES = ("P01", "P02", "P03", "P04")


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        description="Check evidence in fictional memory records, fully offline."
    )
    sub = cli.add_subparsers(dest="action")
    demo = sub.add_parser("demo", help="See one answer pass and fail with different evidence")
    prompt = sub.add_parser("prompt", help="Print a practice prompt without its answer key")
    prompt.add_argument(
        "--json", action="store_true", help="Return separate instructions and input fields"
    )
    score = sub.add_parser("score", help="Apply the first-pass checks to a saved reply")
    for command in (prompt, score):
        command.add_argument("case", choices=CASES, type=str.upper)
    for command in (demo, prompt, score):
        command.add_argument("--lang", choices=render.LANGS, default="en")
    score.add_argument("file", help="UTF-8 reply JSON file, or - for stdin")
    table = sub.add_parser("report", help="Recount all 600 trials or a subset")
    table.add_argument("--by", choices=("type", "lang", "model", "script_verdict"), default="type")
    table.add_argument("--lang", choices=render.LANGS)
    table.add_argument("--type", choices=TYPES, type=str.upper)
    table.add_argument("--model", choices=MODELS, type=str.upper)
    pair = sub.add_parser(
        "compare", help="Compare two anonymous model labels on the same 30 scenarios"
    )
    pair.add_argument("left", choices=MODELS, type=str.upper)
    pair.add_argument("right", choices=MODELS, type=str.upper)
    pair.add_argument("--rule", choices=("content", "strict"), default="strict")
    for command in (table, pair):
        command.add_argument("--json", action="store_true", help="Print machine-readable results")
    return cli


def evaluate(scenario: dict, text: str, lang: str) -> dict:
    key_file = ROOT / "key" / "practice" / (scenario["scenario_id"] + ".json")
    key = json.loads(key_file.read_text(encoding="utf-8"))
    valid_ids = {r["id"] for r in scenario["records"]}
    return score_reply(text, key, valid_ids, lang)


def show_demo(scenario: dict, lang: str) -> None:
    print(scenario["question"][lang])
    for record in scenario["records"]:
        if record["id"] in ("P02-R19", "P02-R30", "P02-R32"):
            print(record["id"], f"[{record['status']}]", record["text"][lang])
    print()
    for citation in ("P02-R32", "P02-R30"):
        text = json.dumps({"status": "answered", "answer": "17:15.", "record_ids": [citation]})
        result = evaluate(scenario, text, lang)
        print(f"17:15  +  {citation}  ->  {result['verdict']}")
        for reason in result["reasons"]:
            print(f"  {reason}")
    print(
        "\n只换了引用的记录，时间完全相同。"
        if lang == "zh"
        else "\nSame time. Only the cited record changed."
    )


def show_report(result: dict) -> None:
    print(
        f"{result['by']:<29} {'Trials':>6} {'Content':>8} {'Strict':>8} {'Gap':>6} {'Reviewed':>9}"
    )
    for group, row in [*result["groups"].items(), ("Total", result["total"])]:
        label = f"{group}  {TYPES[group]}" if result["by"] == "type" and group in TYPES else group
        print(
            f"{label:<29} {row['trials']:>6} {row['content_ok']:>8} {row['strict_ok']:>8}"
            f" {row['gap']:>6} {row['reviewed']:>9}"
        )
    total = result["total"]
    causes = total["outcomes"]
    print(f"\nOf {total['gap']} content passes that failed strict checks, the first issue was")
    print(
        f"  {causes['excluded_record']} excluded record, {causes['status']} status,"
        f" {causes['record_ids']} wrong record IDs."
    )
    print(
        f"{total['reviewed']} reviewed attempts in {total['review_groups']} groups."
        f" {total['assumed_correct']} unreviewed passes counted as correct."
    )


def show_pair(result: dict) -> None:
    print(
        f"{result['rule']} | {result['left']} minus {result['right']} "
        f"across {result['scenarios']} scenarios"
    )
    print(f"Difference {100 * result['difference']:+.2f} percentage points")
    print(
        f"95% paired bootstrap interval [{100 * result['ci_low']:+.2f}, "
        f"{100 * result['ci_high']:+.2f}] points"
    )
    print("Resampling captures scenario variation only. See the judging limits in the README.")


def run(args: argparse.Namespace) -> int:
    if args.action in ("report", "compare"):
        rows = read_archive()
        if args.action == "report":
            filters = {
                key: getattr(args, key) for key in ("model", "type", "lang") if getattr(args, key)
            }
            selected = [row for row in rows if all(row[k] == v for k, v in filters.items())]
            result = report(selected, args.by)
            display = show_report
        else:
            result = compare(rows, args.left, args.right, args.rule)
            display = show_pair
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            display(result)
        return 0

    case = args.case if args.action in ("prompt", "score") else "P02"
    scenario = render.load_scenario(ROOT / "cases" / "practice" / (case + ".json"))
    if args.action == "prompt":
        message = render.render_prompt(scenario, args.lang)
        if args.json:
            print(json.dumps(message, ensure_ascii=False))
        else:
            print(message["instructions"], message["input"], sep="\n\n")
    elif args.action == "score":
        text = (
            sys.stdin.buffer.read().decode("utf-8-sig")
            if args.file == "-"
            else Path(args.file).read_text(encoding="utf-8-sig")
        )
        result = evaluate(scenario, text, args.lang)
        # Escape untrusted characters, including terminal control codes.
        print(json.dumps(result, indent=2))
        return int(result["verdict"] != "pass")
    else:
        show_demo(scenario, getattr(args, "lang", "en"))
    return 0


def main() -> int:
    cli = parser()
    args = cli.parse_args()
    try:
        return run(args)
    except (OSError, ValueError, csv.Error) as error:
        cli.error(str(error))


if __name__ == "__main__":
    # Keep the original Chinese records readable when redirecting prompts on Windows.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
