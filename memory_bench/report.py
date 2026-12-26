"""Recount the released adjudications without looking at a single model answer."""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import fmean

from .bootstrap import bootstrap_ci

ARCHIVE = Path(__file__).resolve().parents[1] / "data" / "verdicts.csv"
COLUMNS = (
    "scenario_id type lang repeat model script_verdict review_group content_ok strict_ok outcome"
).split()
MODELS = tuple(f"M{i}" for i in range(1, 6))
TYPES = {
    "A": "Direct recall",
    "B": "Who",
    "C": "When",
    "D": "Changed facts",
    "E": "Not in memory",
    "F": "Reported or promised",
}
SCENARIOS = {f"S{i + 1:02}": "ABCDEF"[i // 5] for i in range(30)}
SCORES = {
    "pass": ("1", "1"),
    "content": ("0", "0"),
    "excluded_record": ("1", "0"),
    "status": ("1", "0"),
    "record_ids": ("1", "0"),
}


def read_archive(path: Path = ARCHIVE) -> list[dict[str, str]]:
    """Reject partial or inconsistent copies before computing a single proportion."""
    remaining = set(product(SCENARIOS, ("en", "zh"), ("1", "2"), MODELS))
    reviewed = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != COLUMNS:
            raise ValueError("unexpected verdict columns")
        rows = []
        for row in reader:
            where = f"line {reader.line_num}"
            if None in row or None in row.values():
                raise ValueError(f"{where}: malformed row")
            cell = row["scenario_id"], row["lang"], row["repeat"], row["model"]
            if cell not in remaining or row["type"] != SCENARIOS[cell[0]]:
                raise ValueError(f"{where}: duplicate or unknown trial")
            remaining.remove(cell)
            if SCORES.get(row["outcome"]) != (row["content_ok"], row["strict_ok"]):
                raise ValueError(f"{where}: inconsistent outcome")
            if row["script_verdict"] not in {"pass", "fail", "needs_review"}:
                raise ValueError(f"{where}: unknown first-pass verdict")
            group = row["review_group"]
            if group:
                identity = row["scenario_id"], row["lang"], row["content_ok"]
                if (
                    not re.fullmatch(r"R[0-9]{3}", group)
                    or reviewed.setdefault(group, identity) != identity
                ):
                    raise ValueError(f"{where}: inconsistent review group")
            elif row["script_verdict"] != "pass" or row["outcome"] != "pass":
                raise ValueError(f"{where}: unreviewed failure")
            rows.append(row)
    if remaining:
        raise ValueError(f"missing {len(remaining)} trials")
    return rows


def tally(rows: list[dict[str, str]]) -> dict:
    """Keep unread passes visible even in small slices."""
    if not rows:
        raise ValueError("empty slice")
    counts = Counter(r["outcome"] for r in rows)
    groups = [r["review_group"] for r in rows if r["review_group"]]
    return {
        "trials": len(rows),
        "scenarios": len({r["scenario_id"] for r in rows}),
        "content_ok": len(rows) - counts["content"],
        "strict_ok": counts["pass"],
        "gap": counts["excluded_record"] + counts["status"] + counts["record_ids"],
        "reviewed": len(groups),
        "review_groups": len(set(groups)),
        "assumed_correct": len(rows) - len(groups),
        "outcomes": {k: counts[k] for k in SCORES},
    }


def report(rows: list[dict[str, str]], by: str) -> dict:
    """Show counts for a complete or filtered slice and its subdivisions."""
    groups = defaultdict(list)
    for row in rows:
        groups[row[by]].append(row)
    return {
        "total": tally(rows),
        "by": by,
        "groups": {key: tally(items) for key, items in sorted(groups.items())},
    }


def compare(rows: list[dict[str, str]], left: str, right: str, rule: str) -> dict:
    """Use paired scenario means. Each scenario contributes once to the interval."""
    if left == right or {left, right} - set(MODELS):
        raise ValueError("choose two different model labels")
    if rule not in ("strict", "content"):
        raise ValueError("choose strict or content")
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        grouped[row["model"]][row["scenario_id"]].append(int(row[rule + "_ok"]))
    a, b = grouped[left], grouped[right]
    if not a or a.keys() != b.keys():
        raise ValueError("both models must cover the same scenarios")
    diffs = [fmean(a[s]) - fmean(b[s]) for s in sorted(a)]
    # A fixed public seed gives the same resampling indices when the pair is reversed.
    low, high = bootstrap_ci(diffs, "memory-evidence-v1")
    return {
        "left": left,
        "right": right,
        "rule": rule,
        "scenarios": len(diffs),
        "difference": fmean(diffs),
        "ci_low": low,
        "ci_high": high,
    }
