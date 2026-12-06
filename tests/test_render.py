import subprocess
import sys
import json
from pathlib import Path

from common import CIRCLED, LETTERS
from render import render_answers, render_exam
from test_check_items import build_good

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "exam-mcq" / "scripts" / "render.py"


def doc_with_markers():
    doc, _ = build_good(seed=5, n=10, n_combo=4)
    for it in doc["items"]:
        it["rationales"] = ({l: f"해설비밀{it['id']}{l}" for l in LETTERS} if it["type"] == "combo"
                            else [f"해설비밀{it['id']}-{k}" for k in range(5)])
        it["fixes"] = {k: f"고친문장비밀{it['id']}{k}" for k in it["fixes"]}
    return doc


def test_exam_hides_answers_and_explanations():
    doc = doc_with_markers()
    exam = render_exam(doc)
    assert "해설비밀" not in exam and "고친문장비밀" not in exam
    assert "정답" not in exam and "p.1" not in exam


def test_exam_lists_all_items_and_options():
    doc = doc_with_markers()
    exam = render_exam(doc)
    for it in doc["items"]:
        assert f"**{it['id']}.**" in exam
        for k, o in enumerate(it["options"]):
            assert f"{CIRCLED[k]} {o}" in exam


def test_exam_combo_box():
    doc = doc_with_markers()
    exam = render_exam(doc)
    combos = [it for it in doc["items"] if it["type"] == "combo"]
    assert exam.count("〈보기〉") >= len(combos)
    assert "<보기>" not in exam  # HTML 태그로 해석되지 않게
    for it in combos:
        for l in LETTERS:
            assert f"{l}. {it['statements'][l]}" in exam


def test_exam_emphasizes_negation():
    doc = doc_with_markers()
    exam = render_exam(doc)
    assert "**<u>옳지 않은</u>**" in exam
    assert "옳지 않은 것" not in exam.replace("**<u>옳지 않은</u>**", "")


def test_answers_table_and_fixes():
    doc = doc_with_markers()
    ans = render_answers(doc)
    for it in doc["items"]:
        assert f"| {CIRCLED[it['answer'] - 1]} " in ans or f"|{CIRCLED[it['answer'] - 1]}|" in ans
        for k, fx in it["fixes"].items():
            assert fx in ans
        assert it["source"] in ans
    row = [l for l in ans.splitlines() if l.startswith("| 정답")][0]
    assert [c.strip() for c in row.strip("|").split("|")][1:11] == [CIRCLED[it["answer"] - 1] for it in doc["items"]]


def test_cli_writes_two_files(tmp_path):
    doc = doc_with_markers()
    p = tmp_path / "items.json"
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(p), "--outdir", str(tmp_path / "out")],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "out" / "exam.md").exists() and (tmp_path / "out" / "answers.md").exists()


def test_cli_reads_bom(tmp_path):
    doc = doc_with_markers()
    p = tmp_path / "items.json"
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8-sig")
    r = subprocess.run([sys.executable, str(SCRIPT), str(p), "--outdir", str(tmp_path)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
