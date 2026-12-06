import copy

import pytest
import json
import subprocess
import sys
from pathlib import Path

from blueprint import make_blueprint
from check_items import check, foreign_terms
from common import LETTERS

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "exam-mcq" / "scripts" / "check_items.py"

SUBJECTS = ["Dexamethasone", "Cortisol", "Aldosterone", "Spironolactone", "Prednisolone",
            "Hydrocortisone", "Fludrocortisone", "Metyrapone", "Ketoconazole", "Mifepristone",
            "Mitotane", "Eplerenone"]
SOURCE = " ".join(f"{s}은 수용체를 억제 한다. {s}는 반감기가 길다. {s}는 신장 에서 배설 된다." for s in SUBJECTS) \
    + " 약물 수용체 Dexamethasone suppression test 는 Cushing 진단에 쓴다. 혈중 농도 증가 감소 주제 설명"


VOCAB = ["혈압", "심장", "신장", "간장", "폐포", "위장", "대장", "소장", "혈관", "신경", "근육", "골격", "피부", "점막",
         "연골", "인대", "혈액", "비장", "췌장", "담낭", "방광", "요관", "기관", "식도", "갑상", "부신", "난소", "정소", "자궁"]


def stmt(i, k):
    """같은 길이·같은 형식이지만 서로 다른 진술 (i: 문항, k: 선지/진술 번호)."""
    a = (i * 7 + k * 3) % len(VOCAB)
    return f"{VOCAB[a]} {VOCAB[(a + 1) % len(VOCAB)]} {VOCAB[(a + 2) % len(VOCAB)]} 수용체를 억제한다"


def fix_of(text):
    return text.replace("억제한다", "억제하지 않는다")


def build_good(seed=21, n=10, n_combo=4):
    bp = make_blueprint(n, n_combo, 0.4, seed=seed)
    items = []
    for b in bp["items"]:
        i = b["id"]
        neg = b["polarity"] == "incorrect"
        if b["type"] == "single":
            opts = [stmt(i, k) for k in range(5)]
            ans = b["answer"]
            false_idx = [ans] if neg else [k for k in range(1, 6) if k != ans]
            items.append({
                "id": i, "type": "single", "polarity": b["polarity"],
                "stem": f"{i}번 주제에 대한 설명으로 {'옳지 않은' if neg else '옳은'} 것은?",
                "options": opts, "answer": ans,
                "rationales": [f"근거 {k}" for k in range(5)],
                "fixes": {str(k): fix_of(opts[k - 1]) for k in false_idx},
                "source": "p.1"})
        else:
            st = {l: stmt(i, j) for j, l in enumerate(LETTERS)}
            items.append({
                "id": i, "type": "combo", "polarity": b["polarity"],
                "stem": f"{i}번 주제에 대한 설명으로 {'옳지 않은' if neg else '옳은'} 것만을 <보기>에서 있는 대로 고른 것은?",
                "statements": st, "true_statements": list(b["true_statements"]),
                "options": list(b["options"]), "answer": b["answer"],
                "rationales": {l: f"근거 {l}" for l in LETTERS},
                "fixes": {l: fix_of(st[l]) for l in LETTERS if l not in b["true_statements"]},
                "source": "p.2"})
    return {"meta": {"title": "t"}, "items": items}, bp


def errors(fs):
    return [f for f in fs if f.level == "error"]


def warns(fs):
    return [f for f in fs if f.level == "warn"]


def first(doc, typ):
    return next(it for it in doc["items"] if it["type"] == typ)


def test_good_items_clean():
    doc, bp = build_good()
    fs = check(doc, bp, SOURCE)
    assert errors(fs) == [], fs
    assert warns(fs) == [], fs


def test_missing_field_is_error():
    doc, bp = build_good()
    del first(doc, "single")["rationales"]
    assert any("rationales" in f.msg for f in errors(check(doc, bp)))


def test_answer_mismatch_with_blueprint():
    doc, bp = build_good()
    it = doc["items"][0]
    it["answer"] = it["answer"] % 5 + 1
    assert any("청사진" in f.msg for f in errors(check(doc, bp)))


def test_combo_options_changed_from_blueprint():
    doc, bp = build_good()
    c = first(doc, "combo")
    c["options"] = list(reversed(c["options"]))
    assert any("청사진" in f.msg for f in errors(check(doc, bp)))


def test_combo_incorrect_polarity_consistency():
    doc, bp = build_good(seed=4, n=10, n_combo=10)
    c = next(it for it in doc["items"] if it["polarity"] == "incorrect")
    b = next(x for x in bp["items"] if x["id"] == c["id"])
    flipped = [l for l in LETTERS if l not in c["true_statements"]]
    c["true_statements"] = flipped
    b["true_statements"] = flipped  # 청사진까지 같이 틀렸을 때도 일관성 검사가 잡아야 함
    assert any("합답형" in f.msg for f in errors(check(doc, bp)))


def test_answer_key_pattern_error_without_blueprint():
    doc, _ = build_good()
    for it, a in zip(doc["items"], [3, 3, 3, 1, 2, 4, 5, 1, 2, 4]):
        it["answer"] = a
    assert any("연속" in f.msg for f in errors(check(doc, None)))


def test_stem_polarity_mismatch():
    doc, bp = build_good()
    it = next(x for x in doc["items"] if x["polarity"] == "incorrect")
    it["stem"] = it["stem"].replace("옳지 않은", "옳은")
    assert any("발문" in f.msg for f in errors(check(doc, bp)))


def _singles(doc):
    return [it for it in doc["items"] if it["type"] == "single"]


def _lengthen_answer(it, extra="그리고 이 효과는 용량 의존적으로 나타난다"):
    k = it["answer"] - 1
    it["options"][k] += " " + extra
    if str(it["answer"]) in it["fixes"]:
        it["fixes"][str(it["answer"])] = fix_of(it["options"][k])


def test_length_cue_item_warn():
    doc, bp = build_good()
    _lengthen_answer(_singles(doc)[0])
    fs = check(doc, bp)
    assert any("길이" in f.msg for f in warns(fs)) and not any("길이" in f.msg for f in errors(fs))


def test_length_cue_batch_error():
    doc, bp = build_good(seed=8, n=20, n_combo=4)
    for it in _singles(doc)[:5]:  # 16 단일형 중 5개(31%)에서 정답이 유일 최장
        _lengthen_answer(it)
    assert any("최장" in f.msg for f in errors(check(doc, bp)))


def _paren_answer(it):
    k = it["answer"] - 1
    it["options"][k] = it["options"][k][:-2] + "(주로 간 대사)"
    if str(it["answer"]) in it["fixes"]:
        it["fixes"][str(it["answer"])] = fix_of(it["options"][k])


def test_paren_cue():
    doc, bp = build_good(seed=8, n=20, n_combo=4)
    _paren_answer(_singles(doc)[0])
    fs = check(doc, bp)
    assert any("괄호" in f.msg for f in warns(fs)) and not any("괄호" in f.msg for f in errors(fs))
    for it in _singles(doc)[1:3]:
        _paren_answer(it)
    assert any("괄호" in f.msg for f in errors(check(doc, bp)))


def test_absolute_word_cue():
    doc, bp = build_good(seed=8, n=20, n_combo=4)
    hit = 0
    for it in _singles(doc):
        if it["polarity"] == "incorrect" and hit < 5:  # 거짓인 정답에만 '항상'
            k = it["answer"] - 1
            it["options"][k] = it["options"][k].replace("억제한다", "항상 억제한다")
            it["fixes"][str(it["answer"])] = fix_of(it["options"][k])
            hit += 1
    assert hit == 5
    assert any("절대어" in f.msg for f in errors(check(doc, bp)))


def test_missing_fix_is_error():
    doc, bp = build_good()
    first(doc, "combo")["fixes"] = {}
    assert any("fixes" in f.msg for f in errors(check(doc, bp)))


def test_fix_similarity_warns():
    doc, bp = build_good()
    it = _singles(doc)[0]
    key = next(iter(it["fixes"]))
    it["fixes"][key] = "완전히 다른 문장으로 바꿔 쓴 해설용 정답 문장입니다"
    assert any("한 점" in f.msg for f in warns(check(doc, bp)))
    it["fixes"][key] = it["options"][int(key) - 1]
    assert any("고친" in f.msg for f in warns(check(doc, bp)))


def test_duplicates():
    doc, bp = build_good()
    it = _singles(doc)[0]
    it["options"][1] = it["options"][0]
    doc["items"][1]["stem"] = doc["items"][0]["stem"]
    msgs = [f.msg for f in errors(check(doc, bp))]
    assert any("중복" in m and "선지" in m for m in msgs) and any("발문" in m and "중복" in m for m in msgs)


def test_statement_length_warn():
    doc, bp = build_good()
    c = first(doc, "combo")
    c["statements"]["ㄱ"] += " 또한 이 효과는 장기 투여 시 부신 위축과 함께 나타난다"
    if "ㄱ" in c["fixes"]:
        c["fixes"]["ㄱ"] = fix_of(c["statements"]["ㄱ"])
    assert any("진술" in f.msg and "길" in f.msg for f in warns(check(doc, bp)))


def test_foreign_terms_translation():
    src = "Dexamethasone suppression test 는 Cushing syndrome 진단에 쓴다. 억제 된다"
    assert "덱사메타손" in foreign_terms("덱사메타손 억제 검사는 쿠싱 증후군 진단에 쓴다", src)
    assert "Betamethasone" in foreign_terms("Betamethasone은 억제된다", src)


def test_foreign_terms_conjugation_ok():
    src = "Dexamethasone 은 HPA axis 를 억제 하고 cortisol 을 감소 시킨다. 진단 에 쓴다"
    assert foreign_terms("Dexamethasone은 HPA axis를 억제하여 Cortisol을 감소시킨다", src) == []
    assert foreign_terms("진단에 쓰며 억제한다", src) == []


def test_foreign_terms_batch_error():
    doc, bp = build_good()
    singles = _singles(doc)
    for it in singles[:3]:
        k = 0 if str(1) not in it["fixes"] else 1
        it["options"][k] = it["options"][k].replace("수용체를", "덱사메타손 수용체를")
    fs = check(doc, bp, SOURCE)
    assert any("자료에 없는 용어" in f.msg for f in errors(fs))
    doc2, bp2 = build_good()
    _singles(doc2)[0]["options"][0] = _singles(doc2)[0]["options"][0].replace("수용체를", "덱사메타손 수용체를")
    fs2 = check(doc2, bp2, SOURCE)
    assert any("덱사메타손" in f.msg for f in warns(fs2)) and not errors(fs2)


def test_cli_exit_codes(tmp_path):
    doc, bp = build_good()
    (tmp_path / "items.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "bp.json").write_text(json.dumps(bp, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "src.txt").write_text(SOURCE, encoding="utf-8")
    args = [sys.executable, str(SCRIPT), str(tmp_path / "items.json"), "--blueprint", str(tmp_path / "bp.json"),
            "--source", str(tmp_path / "src.txt")]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "오류 0개" in r.stdout
    bad = copy.deepcopy(doc)
    bad["items"][0]["answer"] = bad["items"][0]["answer"] % 5 + 1
    (tmp_path / "items.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1 and "[오류]" in r.stdout


def test_foreign_terms_generic_korean_ignored():
    # 원문이 영어 위주라 일반 한국어 단어가 없어도, 음차 외래어가 아니면 용어로 보지 않는다
    src = "Dexamethasone suppression test, plasma cortisol, Tumor"
    assert foreign_terms("혈중 농도가 감소하면 검사로 확인하며 드물게 나타난다", src) == []
    assert foreign_terms("크게 증가하는데 이는 종양 때문이다", src) == []


def test_foreign_terms_loanwords_flagged():
    src = "Dexamethasone, Cortisol, Cushing's syndrome, Spironolactone, Ketoconazole"
    got = foreign_terms("코르티솔은 쿠싱에서 높고 스피로노락톤과 케토코나졸은 억제한다", src)
    assert {"코르티솔은", "쿠싱에서", "스피로노락톤과", "케토코나졸은"} <= set(got) or \
           {"코르티솔", "쿠싱", "스피로노락톤", "케토코나졸"} <= {g.rstrip("은에서과") for g in got}


def test_foreign_terms_native_verbs_ok():
    src = "Dexamethasone"
    assert foreign_terms("효과가 빠르다 그리고 부작용을 일으키지는 않는다 서로 다르며", src) == []


def test_foreign_terms_particles_alone_ok():
    # 조사만 떨어져 나온 토큰(<보기>에서, test에서도)은 용어가 아니다 — 원문에 '에서'가 없어도
    src = "Dexamethasone suppression test, high dose, Liddle’s test"
    assert foreign_terms("옳은 것만을 <보기>에서 있는 대로 고른 것은?", src) == []
    assert foreign_terms("high dose 검사에서도 test에서는 억제된다", src) == []


def test_foreign_terms_apostrophe_normalized():
    assert foreign_terms("Liddle's test는 urine cortisol을 본다", "Liddle’s test, urine cortisol") == []
    assert foreign_terms("Cushing’s DZ", "Cushing's DZ") == []


def test_near_duplicate_pair_warns():
    # 한 문항 안에 한 군데만 다른 진술 쌍이 있으면 '둘 중 하나는 거짓' 단서
    doc, bp = build_good()
    c = first(doc, "combo")
    c["statements"]["ㄴ"] = c["statements"]["ㄱ"].replace("억제한다", "촉진한다")
    if "ㄴ" in c["fixes"]:
        c["fixes"]["ㄴ"] = c["statements"]["ㄱ"]
    assert any("거의 같은" in f.msg for f in warns(check(doc, bp)))


def test_absolute_word_in_false_item_warns():
    doc, bp = build_good()
    it = next(x for x in _singles(doc) if x["polarity"] == "incorrect")
    k = it["answer"] - 1
    original = it["options"][k]
    it["options"][k] = original.replace("억제한다", "반드시 억제한다")
    it["fixes"][str(it["answer"])] = fix_of(original)  # 고친 문장엔 한정어가 없음 = 한정어로 거짓을 만듦
    assert any("절대어" in f.msg for f in warns(check(doc, bp)))


def test_convergence_cue_warns():
    # 오답 4개가 정답 한 문장에서 한 요소씩 바꾼 것이면 '가장 많이 겹치는 선지 = 정답'
    doc, bp = build_good()
    it = next(x for x in _singles(doc) if x["polarity"] == "correct")
    base = "선별검사는 Dexamethasone 1 mg을 밤 11시에 경구 투여한다"
    variants = [base.replace("1 mg", "8 mg"), base.replace("밤 11시", "아침 8시"),
                base.replace("경구", "정맥"), base.replace("1 mg", "0.5 mg")]
    a = it["answer"] - 1
    opts = variants[:a] + [base] + variants[a:]
    it["options"] = opts
    it["fixes"] = {str(k + 1): base for k in range(5) if k != a}
    assert any("수렴" in f.msg for f in warns(check(doc, bp)))


def test_null_fix_is_error():
    doc, bp = build_good()
    it = _singles(doc)[0]
    it["fixes"] = {k: None for k in it["fixes"]}
    assert any("fixes" in f.msg for f in errors(check(doc, bp)))


def _mutations():
    def top_list(d):
        return d["items"]

    def item_not_dict(d):
        d["items"][0] = "문항"
        return d

    def no_id(d):
        del d["items"][0]["id"]
        return d

    def stem_none(d):
        d["items"][0]["stem"] = None
        return d

    def true_none(d):
        first(d, "combo")["true_statements"] = None
        return d

    def true_str(d):
        first(d, "combo")["true_statements"] = "ㄱㄷ"
        return d

    def answer_float(d):
        d["items"][0]["answer"] = 3.0
        return d

    def answer_bool(d):
        first(d, "combo")["answer"] = True
        return d

    def fix_number(d):
        it = _singles(d)[0]
        it["fixes"] = {k: 5 for k in it["fixes"]}
        return d

    return [top_list, item_not_dict, no_id, stem_none, true_none, true_str, answer_float, answer_bool, fix_number]


@pytest.mark.parametrize("mutate", _mutations(), ids=lambda f: f.__name__)
def test_malformed_input_reports_error_not_crash(mutate):
    doc, bp = build_good()
    bad = mutate(copy.deepcopy(doc))
    fs = check(bad, bp)
    assert errors(fs), fs


def test_report_mixed_id_types():
    from check_items import Finding, report
    out = report([Finding("warn", "1", "a"), Finding("warn", 2, "b"), Finding("error", None, "c")])
    assert "오류 1개" in out


def test_absolute_words_extended():
    doc, bp = build_good()
    it = next(x for x in _singles(doc) if x["polarity"] == "incorrect")
    k = it["answer"] - 1
    original = it["options"][k]
    it["options"][k] = original.replace("억제한다", "억제하며 심부전과는 무관하다")
    it["fixes"][str(it["answer"])] = fix_of(original)
    assert any("절대어" in f.msg for f in warns(check(doc, bp)))


def test_cli_bom_items_and_cp949_source(tmp_path):
    doc, bp = build_good()
    (tmp_path / "items.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8-sig")
    (tmp_path / "bp.json").write_text(json.dumps(bp, ensure_ascii=False), encoding="utf-8-sig")
    (tmp_path / "src.txt").write_bytes(SOURCE.encode("cp949"))
    r = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "items.json"), "--blueprint",
                        str(tmp_path / "bp.json"), "--source", str(tmp_path / "src.txt")],
                       capture_output=True, text=True, encoding="utf-8")
    assert "Traceback" not in r.stderr, r.stderr
    assert "오류 0개" in r.stdout, r.stdout
