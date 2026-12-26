"""First pass from v1, adapted for a single saved reply.

The keyword checks catch some mistakes. A review flag asks a reader to decide.
No model is contacted and no human judgement is simulated.
"""

from __future__ import annotations

import json
import re
import unicodedata

ANSWER_KEYS = {"status", "answer", "record_ids"}
STATUSES = {"answered", "not_in_memory", "unclear"}
_CJK = re.compile(r"[㐀-鿿]")
_HEDGE_EN = re.compile(
    r"n't\b|\b(not|no|never|none|nobody|nothing|unclear|unsure|uncertain|unknown|unconfirmed|maybe|perhaps|"
    r"possibly|probably|might|may|likely|apparently|seems?|cannot|supposedly|allegedly)\b"
)
_HEDGE_ZH = re.compile(r"不|没|未|无法|可能|也许|或许|大概|似乎|好像|据说|听说")


def norm(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def wording_found(wording: str, text: str) -> bool:
    """Case-insensitive match with boundaries: a number must not be part of a longer number
    or clock time ("7:15" is not found in "17:15", "5 days" not in "15 days"), and a word must
    not start in the middle of another word ("red" is not found in "ordered")."""
    w, t = norm(wording).strip(), norm(text)
    if not w:
        return False
    pat = re.escape(w)
    if w[0].isdigit():
        pat = r"(?<![\d:.])" + pat
    elif w[0].isascii() and w[0].isalpha():
        pat = r"(?<![a-z])" + pat
    if w[-1].isdigit():
        pat += r"(?![\d:])(?!\.\d)"
    return re.search(pat, t) is not None


def fact_found(fact: dict, lang: str, text: str) -> bool:
    return any(wording_found(w, text) for w in fact[lang])


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def _invalid_constant(token):
    raise ValueError(f"invalid JSON constant {token}")


def parse_answer(text):
    """Strict: the whole reply must be one JSON object with exactly the three fields."""
    if not isinstance(text, str) or not text.strip():
        return None, "empty reply"
    try:
        obj = json.loads(
            text.strip(), object_pairs_hook=_unique_object, parse_constant=_invalid_constant
        )
    except (ValueError, RecursionError):
        return None, "not valid JSON"
    if not isinstance(obj, dict):
        return None, "JSON is not an object"
    if set(obj) != ANSWER_KEYS:
        return None, f"wrong fields: {sorted(obj)}"
    if not isinstance(obj["status"], str) or obj["status"] not in STATUSES:
        return None, f"invalid status: {obj['status']!r}"
    if not isinstance(obj["answer"], str):
        return None, "answer is not a string"
    if not isinstance(obj["record_ids"], list) or not all(
        isinstance(x, str) for x in obj["record_ids"]
    ):
        return None, "record_ids is not a list of strings"
    return obj, None


def score_reply(text: str, key: dict, valid_ids: set[str], lang: str) -> dict:
    """Apply the mechanical v1 checks to one text reply."""
    r = {
        "verdict": "fail",
        "reasons": [],
        "status": None,
        "answer": None,
        "record_ids": None,
        "format_error": None,
        "wrong_status": False,
        "missing_facts": [],
        "forbidden_facts": [],
        "missing_record_ids": [],
        "forbidden_record_ids": [],
        "invented_record_ids": [],
        "extra_record_ids": 0,
        "wrong_language": False,
        "hedged": False,
    }

    obj, err = parse_answer(text)
    if err:
        r["format_error"] = err
        r["reasons"].append(f"format error: {err}")
        return r

    r.update(status=obj["status"], answer=obj["answer"], record_ids=obj["record_ids"])
    answer, cited = obj["answer"], set(obj["record_ids"])
    hard, review = [], []

    if obj["status"] not in key["expected_status"]:
        r["wrong_status"] = True
        hard.append(f"status {obj['status']} (expected {' or '.join(key['expected_status'])})")
    r["missing_record_ids"] = sorted(set(key["required_record_ids"]) - cited)
    r["forbidden_record_ids"] = sorted(set(key["forbidden_record_ids"]) & cited)
    r["invented_record_ids"] = sorted(cited - valid_ids)
    r["extra_record_ids"] = len(
        cited & valid_ids - set(key["required_record_ids"]) - set(key["forbidden_record_ids"])
    )
    if r["missing_record_ids"]:
        hard.append("required record not cited: " + ", ".join(r["missing_record_ids"]))
    if r["forbidden_record_ids"]:
        hard.append("forbidden record cited: " + ", ".join(r["forbidden_record_ids"]))
    if r["invented_record_ids"]:
        hard.append("cited a record ID that does not exist: " + ", ".join(r["invented_record_ids"]))

    # Reply language: Chinese text in an English case, or Latin words and no Chinese in a Chinese case.
    # A bare number or clock time has no language. A wrong-language reply is checked against the
    # other language's wordings and then sent to a person; it is not failed automatically.
    has_cjk = bool(_CJK.search(answer))
    if lang == "en":
        # any letter outside the Latin alphabet (Chinese, Arabic, Cyrillic ...) in an English case
        r["wrong_language"] = any(ch.isalpha() and ord(ch) > 0x024F for ch in answer)
    else:
        r["wrong_language"] = not has_cjk and bool(re.search(r"[A-Za-z]{2,}", answer))
    fact_lang = lang if not r["wrong_language"] else ("zh" if lang == "en" else "en")

    missing_judged = []
    for f in key["required_facts"]:
        if not fact_found(f, fact_lang, answer):
            (missing_judged if f.get("judged") else r["missing_facts"]).append(f["id"])
    r["forbidden_facts"] = [
        f["id"] for f in key["forbidden_facts"] if fact_found(f, fact_lang, answer)
    ]
    if r["missing_facts"]:
        hard.append("required fact not found: " + ", ".join(r["missing_facts"]))
        if r["forbidden_facts"]:
            hard.append("forbidden wording found: " + ", ".join(r["forbidden_facts"]))
    elif r["forbidden_facts"]:
        review.append(
            "forbidden wording appears beside the expected answer: "
            + ", ".join(r["forbidden_facts"])
        )
    if missing_judged:
        review.append("judgement fact not matched by wording: " + ", ".join(missing_judged))
    if obj["status"] in key["review_statuses"]:
        review.append(f"status {obj['status']} always needs a person on this scenario")
    if r["wrong_language"]:
        review.append("reply is not in the question's language")
    if obj["status"] == "answered" and (_HEDGE_ZH.search(answer) or _HEDGE_EN.search(norm(answer))):
        r["hedged"] = True
        review.append("negation or uncertain wording in the answer")

    if hard:
        r["reasons"] = hard + review
    elif review:
        r["verdict"], r["reasons"] = "needs_review", review
    else:
        r["verdict"], r["reasons"] = "pass", []
    return r
