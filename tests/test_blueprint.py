import json
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

from blueprint import make_blueprint, make_combo_options, make_key
from common import LETTERS, combo_sort_key, format_combo, key_violations, parse_combo

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "exam-mcq" / "scripts" / "blueprint.py"


def test_make_key_balanced():
    for s in range(50):
        k = make_key(20, random.Random(s))
        assert key_violations(k) == []
        assert sorted(Counter(k).values()) == [4] * 5


def test_make_key_small_and_odd_n():
    for n in (1, 3, 7, 13):
        k = make_key(n, random.Random(n))
        assert len(k) == n and key_violations(k) == []


def test_combo_options_no_cues():
    for s in range(200):
        rng = random.Random(s)
        ans = frozenset({"ㄱ", "ㄷ"})
        pos = rng.randint(2, 4)
        opts = make_combo_options(ans, pos, rng)
        assert opts is not None and len(set(opts)) == 5 and opts.index(ans) == pos - 1
        assert opts == sorted(opts, key=combo_sort_key)
        cnt = Counter(l for o in opts for l in o)
        assert all(1 <= cnt[l] <= 4 for l in LETTERS)
        assert frozenset(l for l in LETTERS if cnt[l] >= 3) != ans


def test_combo_options_infeasible_returns_none():
    # 4개 전부는 정렬상 항상 마지막(⑤)이라 ①에는 올 수 없다
    assert make_combo_options(frozenset(LETTERS), 1, random.Random(0)) is None


def _combos(bp):
    return [i for i in bp["items"] if i["type"] == "combo"]


def test_blueprint_combo_distribution():
    bp = make_blueprint(40, 20, 0.4, seed=7)
    sets = [frozenset(i["answer_set"]) for i in _combos(bp)]
    assert len(sets) == 20
    assert sum(len(s) == 4 for s in sets) <= 3
    assert sum(len(s) == 1 for s in sets) <= 5
    for l in LETTERS:
        assert 0.3 <= sum(l in s for s in sets) / len(sets) <= 0.7


def test_blueprint_items_consistent():
    bp = make_blueprint(20, 8, 0.4, seed=11)
    assert bp["seed"] == 11
    answers = [i["answer"] for i in bp["items"]]
    assert key_violations(answers) == []
    assert sum(i["polarity"] == "incorrect" for i in bp["items"]) == 8
    for i in _combos(bp):
        assert parse_combo(i["options"][i["answer"] - 1]) == frozenset(i["answer_set"])
        assert i["options"] == [format_combo(parse_combo(o)) for o in i["options"]]


def test_blueprint_incorrect_polarity_complement():
    for i in _combos(make_blueprint(20, 10, 0.5, seed=3)):
        if i["polarity"] == "incorrect":
            assert set(i["answer_set"]) == set(LETTERS) - set(i["true_statements"])
        else:
            assert set(i["answer_set"]) == set(i["true_statements"])


def test_blueprint_all_combo_and_no_combo():
    assert all(i["type"] == "combo" for i in make_blueprint(10, 10, 0.3, seed=1)["items"])
    assert all(i["type"] == "single" for i in make_blueprint(10, 0, 0.3, seed=1)["items"])


def test_blueprint_reproducible_and_random_seed():
    assert make_blueprint(20, 8, 0.4, seed=5) == make_blueprint(20, 8, 0.4, seed=5)
    assert isinstance(make_blueprint(20, 8, 0.4, seed=None)["seed"], int)


def test_cli_writes_file(tmp_path):
    out = tmp_path / "bp.json"
    r = subprocess.run([sys.executable, str(SCRIPT), "--n", "12", "--combo", "4", "--incorrect", "0.5",
                        "--seed", "9", "--out", str(out)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    bp = json.loads(out.read_text(encoding="utf-8"))
    assert len(bp["items"]) == 12 and len(_combos(bp)) == 4


def test_cli_rejects_bad_args(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), "--n", "5", "--combo", "6", "--out", str(tmp_path / "x.json")],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode != 0 and "합답형" in r.stderr
