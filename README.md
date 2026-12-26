# Memory Evidence Bench

[Try the browser demo](https://fantasyxv.github.io/projects/memory-benchmark/#demo) · [繁體中文](README.zh-Hant.md) · [Scoring notes](docs/method.md) · [600 verdicts](data/verdicts.csv)

**Can a language model give the right answer for the wrong reason?** A ferry used to leave at 18:00. It now leaves at 17:15. A reply that says “17:15” and cites the morning schedule looks right until someone follows the citation.

I tested five models on 30 fictional town histories. Each history appeared twice in English and twice in Simplified Chinese. Of 600 replies, **572 received credit for content and 535 passed every check**.

[![Six groups of 100 attempts each. Missing information produced the largest gap, with 99 content passes and 78 strict passes.](docs/by-question.svg)](https://fantasyxv.github.io/projects/memory-benchmark/?question=E#scores)

[Inspect the 100 replies about missing information](https://fantasyxv.github.io/projects/memory-benchmark/?question=E#scores). Pick a question language or a model to see how many passed each rule. [Recount the results in Python](https://fantasyxv.github.io/code/?benchmark=1#benchmark).

## Change one record

Clone this repository or download and extract the ZIP. From its root, run the following with Python 3.10 or newer. Everything runs locally using the standard library.

```sh
python -m memory_bench
```

The demo reads three records from the [evening ferry case](cases/practice/P02.json). The answer stays the same.

```text
17:15  +  P02-R32  ->  fail
  required record not cited: P02-R30
  forbidden record cited: P02-R32
17:15  +  P02-R30  ->  pass
```

[Edit a reply](examples/ferry.json), then check it with `python -m memory_bench score P02 examples/ferry.json`. The command reports the exact rule that failed. It can also return `needs_review` when a keyword match leaves room for doubt.

| Case | Try asking | What makes it tricky |
| --- | --- | --- |
| [P01](cases/practice/P01.json) | Who lent Hattie a wheelbarrow? | Another resident owns one too. |
| [P02](cases/practice/P02.json) | When does the evening ferry leave? | A corrected time and a morning schedule compete. |
| [P03](cases/practice/P03.json) | How old is the dog? | The only age given belongs to the cat. |
| [P04](cases/practice/P04.json) | Did Gideon pay the cobbler? | A promise leaves the payment unconfirmed. |

```sh
python -m memory_bench prompt P02 --lang zh
python -m memory_bench score P02 examples/ferry-zh.json --lang zh
python -m memory_bench score P03 examples/dog.json
python -m memory_bench score P04 examples/cobbler.json
```

`prompt` prints all 40 records. Add `--json` for separate instruction and user-message fields. `score` accepts a UTF-8 file or `-` for standard input. Exit codes are `0` for pass, `1` for fail or review, and `2` for command or file errors. The final cobbler example deliberately needs review.

## Recount the 600 attempts

```sh
python -m memory_bench report
python -m memory_bench report --type E --by lang
python -m memory_bench report --by model --json
python -m memory_bench compare M2 M3
```

**Missing information accounted for 21 of the 37 lost passes.** In this group, 99 of 100 answers received content credit. Seven cited an excluded record and 14 used a status the key rejected. That left 78 strict passes. Try `report --type E --by lang` to see the counts for each language.

The four practice scenarios are separate from the 30 scored scenarios. The [CSV](data/verdicts.csv) lets you reproduce the counts and compare scoring rules. It omits model names, raw answers and the scored question bank. The public scorer performs the initial rule check. It cannot reproduce the subsequent judgement of each answer.

### How much should I trust the numbers?

Models assisted with writing, translation and judging. The same model family played several roles, including adjudication, and one of the evaluated models helped settle disagreements. Two judges had a shared working folder. A total of 309 attempts went to review in 244 groups. The other 291 were script passes counted as correct without individual review. These results describe this run. The [methods and limitations](docs/method.md) explain why a ranking would be premature.

## Check the implementation

```sh
python -m unittest
python -m memory_bench.figure
```

The tests compare all eight practice prompts with fingerprints from the original renderer, validate the archive, exercise ambiguous answers and check the published chart. The second command regenerates the figure from the CSV.

[Read the prompt renderer](memory_bench/render.py) · [Inspect the rule checks](memory_bench/scorer.py) · [Trace the counts](memory_bench/report.py) · [More work by Kuan-Ting Lu](https://fantasyxv.github.io/)
