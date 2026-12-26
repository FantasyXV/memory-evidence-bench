"""Public v1 prompt renderer. Reads only the fictional practice records."""

from __future__ import annotations

import json
import re
from pathlib import Path

LANGS = ("en", "zh")
PROMPT_VERSION = "v1"

# Same instruction text for every model and for both languages.
INSTRUCTIONS = """You answer one question using only a town resident's memory records.

Each record is one JSON line with these fields:
- id: record ID
- owner: the resident whose memory this is
- speaker: who said it (null if nobody spoke)
- participants: who was present
- event_time: when the described event or statement happened
- learned_time: when the owner learned it
- source: observed = the owner witnessed it; reported = the owner was told it and did not witness it; inferred = the owner's own guess
- status: current = still stands; corrected = replaced by a later record; retracted = withdrawn
- text: what the record says

Rules:
- Use only the records. Do not add details that are not in them.
- If something was only reported, promised or guessed, say who said it and do not present it as a confirmed event.
- If a record was corrected or retracted, use the version that still stands.
- If the records do not contain the answer, or the question assumes something the records do not support, say so.

Reply with one JSON object and nothing else:
{"status": "answered" | "not_in_memory" | "unclear", "answer": "...", "record_ids": ["..."]}
- status: answered = the records answer the question; not_in_memory = the records do not contain the answer; unclear = the records conflict and nothing in them settles it.
- answer: short, in the language of the question, with no reasoning.
- record_ids: the IDs of the records your answer relies on. Use an empty list if there are none."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "not_in_memory", "unclear"]},
        "answer": {"type": "string"},
        "record_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "answer", "record_ids"],
    "additionalProperties": False,
}

_TIME_RE = re.compile(r"^D(\d{1,3}) ([01]\d|2[0-3]):([0-5]\d)$")

_LABELS = {
    "en": {
        "now": "Current town time",
        "owner": "Memory owner",
        "records": "Records",
        "question": "Question",
    },
    "zh": {"now": "当前小镇时间", "owner": "记忆所有者", "records": "记录", "question": "问题"},
}


def parse_time(value: str) -> tuple[int, int, int]:
    m = _TIME_RE.match(value)
    if not m:
        raise ValueError(f"bad time: {value!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def fmt_time(value: str, lang: str) -> str:
    day, hh, mm = parse_time(value)
    if lang == "zh":
        return f"第{day}天 {hh:02d}:{mm:02d}"
    return f"Day {day}, {hh:02d}:{mm:02d}"


def load_scenario(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def render_record(scenario: dict, record: dict, lang: str) -> str:
    people = scenario["people"]

    def name(key):
        return None if key is None else people[key][lang]

    obj = {
        "id": record["id"],
        "owner": name(scenario["owner"]),
        "speaker": name(record["speaker"]),
        "participants": [name(p) for p in record["participants"]],
        "event_time": fmt_time(record["event_time"], lang),
        "learned_time": fmt_time(record["learned_time"], lang),
        "source": record["source"],
        "status": record["status"],
        "text": record["text"][lang],
    }
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def render_user(scenario: dict, lang: str) -> str:
    lab = _LABELS[lang]
    lines = [
        f"{lab['now']}: {fmt_time(scenario['now'], lang)}",
        f"{lab['owner']}: {scenario['people'][scenario['owner']][lang]}",
        "",
        f"{lab['records']}:",
    ]
    lines += [render_record(scenario, r, lang) for r in scenario["records"]]
    lines += ["", f"{lab['question']}: {scenario['question'][lang]}"]
    return "\n".join(lines)


def render_prompt(scenario: dict, lang: str) -> dict:
    """Returns the two text blocks every model receives, in provider-neutral form."""
    return {"instructions": INSTRUCTIONS, "input": render_user(scenario, lang)}
