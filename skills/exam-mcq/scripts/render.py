"""items.json → exam.md(문제지) + answers.md(정답·해설). 문제지에는 정답·해설을 넣지 않는다.

사용: python scripts/render.py items.json --outdir .
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from common import CIRCLED, LETTERS

EMPHASIS = ("옳지 않은", "틀린", "잘못된", "옳은 것만")
TABLE_CHUNK = 10


def _stem(stem: str) -> str:
    stem = stem.replace("<보기>", "〈보기〉")
    for w in EMPHASIS:
        if w in stem:
            return stem.replace(w, f"**<u>{w}</u>**", 1)
    return stem


def render_exam(doc: dict) -> str:
    title = doc.get("meta", {}).get("title", "")
    out = [f"# {title} — 문제지" if title else "# 문제지", ""]
    for it in doc["items"]:
        out.append(f"**{it['id']}.** {_stem(it['stem'])}")
        out.append("")
        if it["type"] == "combo":
            out.append("> **〈보기〉**  ")
            out += [f"> {l}. {it['statements'][l]}  " for l in LETTERS]
            out.append("")
        out += [f"{CIRCLED[k]} {o}  " for k, o in enumerate(it["options"])]
        out += ["", "---", ""]
    return "\n".join(out)


def _truth_marks(it: dict) -> dict[str, bool]:
    """키별 참/거짓 (단일형 '1'~'5', 합답형 'ㄱ'~'ㄹ')."""
    if it["type"] == "combo":
        return {l: l in it["true_statements"] for l in LETTERS}
    ans = it["answer"]
    correct = it["polarity"] == "correct"
    return {str(k): (k == ans) == correct for k in range(1, 6)}


def render_answers(doc: dict) -> str:
    title = doc.get("meta", {}).get("title", "")
    items = doc["items"]
    out = [f"# {title} — 정답 및 해설" if title else "# 정답 및 해설", ""]
    for s in range(0, len(items), TABLE_CHUNK):
        chunk = items[s:s + TABLE_CHUNK]
        out.append("| 문항 | " + " | ".join(str(it["id"]) for it in chunk) + " |")
        out.append("|---" * (len(chunk) + 1) + "|")
        out.append("| 정답 | " + " | ".join(CIRCLED[it["answer"] - 1] for it in chunk) + " |")
        out.append("")
    for it in items:
        fixes = {str(k): v for k, v in it.get("fixes", {}).items()}
        out.append(f"### {it['id']}. 정답 {CIRCLED[it['answer'] - 1]}")
        if it["type"] == "combo":
            out.append(f"정답 조합: {it['options'][it['answer'] - 1]}")
        out.append("")
        marks = _truth_marks(it)
        for key, ok in marks.items():
            if it["type"] == "combo":
                label, text, why = f"{key}.", it["statements"][key], it["rationales"].get(key, "")
            else:
                label, text, why = CIRCLED[int(key) - 1], it["options"][int(key) - 1], it["rationales"][int(key) - 1]
            line = f"- {label} {'⭕' if ok else '❌'} {text}"
            if why:
                line += f"  \n  ↳ {why}"
            if not ok and key in fixes:
                line += f"  \n  ↳ 원문: {fixes[key]}"
            out.append(line)
        if it.get("source"):
            out.append(f"\n출처: {it['source']}")
        out += ["", "---", ""]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="문제지/해설지 생성")
    ap.add_argument("items")
    ap.add_argument("--outdir", default=".")
    args = ap.parse_args(argv)
    doc = json.loads(Path(args.items).read_text(encoding="utf-8-sig"))
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "exam.md").write_text(render_exam(doc), encoding="utf-8")
    (outdir / "answers.md").write_text(render_answers(doc), encoding="utf-8")
    print(f"문제지: {outdir / 'exam.md'}\n해설지: {outdir / 'answers.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
