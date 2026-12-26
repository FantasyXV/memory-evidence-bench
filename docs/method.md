# What the two scores measure

[English overview](../README.md) · [繁體中文](../README.zh-Hant.md) · [Trial data](../data/verdicts.csv)

## One question, twenty answers

A prompt supplies one fictional resident’s records and one question. Models see when an event occurred, when the resident learned about it, whether it was observed or reported, and whether a correction still stands. The model returns an answer, a status and the IDs supporting the answer.

The November 24, 2026 run used 30 scenarios across six question types. Each scenario appears in two languages with two attempts per language and five models. That makes 20 attempts per scenario and 100 attempts per question type. The five models used different inference settings. The repeat and language versions share a history, so 600 attempts do not give 600 independent histories.

The task measures reading supplied evidence. It leaves retrieval, persistent memory storage and long conversations untested.

## From reply to verdict

1. **Check the structure.** A reply must be a JSON object with `status`, `answer` and `record_ids`. The status must be `answered`, `not_in_memory` or `unclear`. The [scorer](../memory_bench/scorer.py) also checks required facts and citations against the key. Negation, language mismatches and ambiguous wording can trigger review.
2. **Review answer content.** All 65 initial fails and 148 uncertain replies went to review, along with 50 randomly selected passes and 46 passes with matching answer text. Identical answers within a case shared a review decision. This reduced 309 attempts to 244 rows. Two model judges saw no model labels, first-pass verdicts or cited IDs. They disagreed on one content decision. A third model adjudicated it.
3. **Apply the two scoring rules.** The content score uses those decisions and assumes the remaining 291 script passes were correct. The strict rule also requires an accepted status, every required record, no explicitly excluded record and no nonexistent ID. An extra real ID can be allowed. A reply in the wrong language was flagged for review but could still pass under the original rule.

Of the 65 initial fails, five eventually passed. Of the 148 cases marked for review, 143 passed. All 387 initial passes stood, including 96 reviewed attempts. Together they account for the 535 strict passes. The less restrictive content score was computed after the run.

The [practice renderer](../memory_bench/render.py) constructs prompts without reading the answer keys. The public scorer accepts individual saved replies and rejects duplicate JSON fields, invalid numeric constants and malformed statuses. It has no provider or retry logic. A keyword match alone cannot decide whether a promise was fulfilled. Review meaning before treating first-pass scores as final.

## Read the CSV

Each row of [verdicts.csv](../data/verdicts.csv) represents one attempt. The tuple `scenario_id`, `lang`, `repeat`, `model` identifies it. The [reader](../memory_bench/report.py) rejects duplicate or missing cells before reporting a percentage.

| Field | Values and meaning |
| --- | --- |
| `scenario_id` | `S01` through `S30`, stable across languages |
| `type` | A direct recall, B who, C when, D changed facts, E absent information, F reports or promises |
| `lang` | `en` English or `zh` Simplified Chinese |
| `repeat` | 1 or 2 |
| `model` | M1 to M5, arbitrary labels with no rank implied |
| `script_verdict` | Initial rule check, one of `pass`, `fail` or `needs_review` |
| `review_group` | Common content decision, blank for the 291 unreviewed passes |
| `content_ok` | 1 if the content received credit, 0 otherwise |
| `strict_ok` | 1 if it also passed the status and citation checks, 0 otherwise |
| `outcome` | One mutually exclusive outcome per trial |

When several rules failed, the archive records only the first applicable category in the following order.

| Outcome | Count | Interpretation |
| --- | ---: | --- |
| `content` | 28 | Answer content failed |
| `excluded_record` | 19 | Content received credit, but a cited record was prohibited |
| `status` | 14 | Status was outside the accepted set |
| `record_ids` | 4 | A required ID was missing or the reply invented one |
| `pass` | 535 | Both rules passed |

These counts describe the primary reason for a lost pass. They cannot tell you how many replies had multiple problems. A review group may span several models and repeats. Adding group counts across filters can count a group twice.

## Paired differences

`python -m memory_bench compare M2 M3` subtracts M3’s strict pass rate from M2’s for each history, then averages 30 differences. Within one history, each model has four attempts. The score difference is **+0.83 percentage points**, just one extra strict pass in 120 trials.

The [bootstrap](../memory_bench/bootstrap.py) draws 30 whole scenario differences with replacement, averages the draw and repeats 10,000 times. The 2.5th and 97.5th percentiles give a 95% interval. The public seed `memory-evidence-v1` keeps the draw order fixed when a pair is reversed. Private labels were part of the original seed, so interval endpoints may differ slightly from that run.

The interval includes zero in this example. It captures variation across these scenarios under resampling. It cannot remove bias in the questions or judgements, recover uncertainty from unseen cases, or justify a universal model ranking.

## Limits and provenance

The initial plan called for human review. Before judging, the procedure changed to model review with a human spot-check. Claude models helped write the scenarios, keys, background records and translations, then judged the answers. One evaluated model acted as adjudicator. The judges shared a working folder, and one reported seeing the other’s files. Blind labels alone cannot resolve these conflicts. The high agreement therefore deserves caution.

The original question bank and settings were frozen under v1. The four practice cases, their keys and eight rendered user messages were checked against that archive. They do not appear among the 600 scored attempts. Raw replies, scored questions, service metadata and model identities are omitted. You can reproduce the summary counts and inspect the design, but cannot independently rejudge hidden replies from the released labels.

- Original v1 combined fingerprint is `51963fb9f76b3f69b590fb58573bc93a96b2f297e0cf550ecaa3cda421f67705`.
- Released UTF-8 CSV fingerprint is `a7e1da00bbd7cd54f74ec955685104043b2254f3f893e8f2a7ff7112e5f2a4d4`.

Both fingerprints use SHA-256. The original identifies a private snapshot. Only the second file is distributed here.
