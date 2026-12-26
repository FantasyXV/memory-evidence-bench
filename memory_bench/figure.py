"""Regenerate the README figure from the public verdicts with python -m memory_bench.figure."""

from pathlib import Path
from xml.sax.saxutils import escape

from .report import TYPES, read_archive, report

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "by-question.svg"


def figure(rows: list[dict]) -> str:
    summary = report(rows, "type")
    total = summary["total"]
    if any(r["trials"] != 100 for r in summary["groups"].values()):
        raise ValueError("the chart needs the full 100 trials per type")
    ink, muted, rule = "#fffaf1", "#c4d0e0", "#334156"
    both, gap, error = "#73d6cd", "#ff9968", "#98a4b9"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="478" viewBox="0 0 1024 478" '
        'role="img" aria-labelledby="t d">',
        '<title id="t">Where correct answers lost credit</title>',
        f'<desc id="d">Each row contains 100 attempts. Of {total["trials"]} attempts, '
        f"{total['strict_ok']} passed both rules, {total['gap']} passed content alone and "
        f"{total['outcomes']['content']} had incorrect content.</desc>",
        '<rect width="1024" height="478" rx="14" fill="#0b1524"/>',
        '<g font-family="Segoe UI, Arial, sans-serif">',
    ]

    def label(x, y, text, size=17, color=ink, weight=400, align="start"):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" '
            f'font-weight="{weight}" fill="{color}">{escape(str(text))}</text>'
        )

    label(36, 52, "Where correct answers lost credit", 32, weight=600)
    label(984, 51, "100 attempts per row", 17, muted, align="end")
    for x, color, text in (
        (36, both, f"{total['strict_ok']} passed both checks"),
        (318, gap, f"{total['gap']} passed content only"),
        (598, error, f"{total['outcomes']['content']} incorrect answers"),
    ):
        svg.append(f'<rect x="{x}" y="78" width="13" height="15" fill="{color}"/>')
        label(x + 23, 92, text, 18)
    label(36, 143, "Question type", 16, muted, 600)
    for x, text in ((829, "Content"), (913, "Strict"), (988, "Gap")):
        label(x, 143, text, 16, muted, 600, "end")
    svg.append(f'<path stroke="{rule}" d="M36 155H988"/>')
    for index, (code, row) in enumerate(summary["groups"].items()):
        center = 183 + index * 43
        if code == "E":
            svg.append(
                f'<rect x="21" y="{center - 20}" width="982" height="40" rx="4" fill="#1e2a3e"/>'
            )
        label(36, center + 6, TYPES[code], 18, weight=600 if code == "E" else 400)
        x = 230
        for n, color in (
            (row["strict_ok"], both),
            (row["gap"], gap),
            (row["outcomes"]["content"], error),
        ):
            if n:
                # One four-pixel dash per attempt, in a constant five-pixel pitch.
                svg.append(
                    f'<path d="M{x} {center}h{5 * n}" stroke="{color}" stroke-width="20" stroke-dasharray="4 1"/>'
                )
                x += n * 5
        for x, key in ((829, "content_ok"), (913, "strict_ok"), (988, "gap")):
            label(x, center + 6, row[key], 19, gap if key == "gap" else ink, 600, "end")
    svg.append(f'<path stroke="{rule}" d="M36 426H988"/>')
    label(
        36,
        457,
        f"{total['reviewed']} attempts reviewed by models. "
        f"{total['assumed_correct']} unreviewed passes counted as correct.",
        17,
        muted,
    )
    svg.extend(("</g>", "</svg>"))
    return "\n".join(svg) + "\n"


if __name__ == "__main__":
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(figure(read_archive()), encoding="utf-8", newline="\n")
