"""출제 문항 검사: 찍기 단서, 형식, 청사진 일치, 한 점 변형, 강의자료 용어 충실도.

사용: python scripts/check_items.py items.json --blueprint blueprint.json --source source.txt
오류([오류])가 하나라도 있으면 exit 1. 경고([경고])는 검토 후 고치거나 사유를 확인.
"""

from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import statistics
import sys
from typing import NamedTuple

from common import CIRCLED, LETTERS, N_OPTIONS, format_combo, key_violations, parse_combo, text_len


class Finding(NamedTuple):
    level: str  # "error" | "warn"
    item_id: int | None
    msg: str


LEN_RATIO_WARN = 1.25
LONGEST_MAX, SHORTEST_MAX = 0.30, 0.35
PAREN_ERROR_COUNT = 3
ABSOLUTE_WORDS = ("항상", "반드시", "절대", "결코", "모든", "오직", "전혀", "유일", "에서만", "무관하",
                  "only", "always", "never")
ABSOLUTE_MAX = 0.20
STATEMENT_LEN_RATIO = 1.5
FIX_MIN_SIMILARITY = 0.6
FOREIGN_ERROR_ITEMS = 3
PAIR_SIMILARITY = 0.85   # 한 문항 안 두 선지/진술이 이 이상 비슷하면 '둘 중 하나는 거짓' 단서
CONVERGENCE_MIN = 0.70   # 정답이 평균 유사도 최댓값이고 이 이상이면 수렴 단서
INCORRECT_MARKERS = ("옳지 않은", "틀린", "잘못된", "아닌 것")

# 시험 발문 상투어: 원문에 없어도 용어로 보지 않음
EXAM_WORDS = {"옳은", "옳지", "않은", "고른", "것은", "것만을", "보기", "있는", "대로", "설명으로", "다음",
              "대한", "관한", "틀린", "것을", "모두", "고르시오", "잘못된", "아닌", "가장", "적절한", "것"}
# 조사·어미 (긴 것부터 떼어 봄)
SUFFIXES = sorted("""은 는 이 가 을 를 의 에 에서 에게 으로 로 와 과 도 만 까지 부터 보다 처럼 이며 이고 이나 나 며 고
한다 된다 하며 되며 하고 되고 하여 되어 해서 하는 되는 하지 되지 시킨다 시키는 시키며 시켜 시키 시켜서 이다 인 적 적인 적으로
할 될 함 됨 했다 됐다 하였다 되었다 있다 없다 없는 하므로 되므로 이므로 므로 으므로 니다 습니다 한 된 하 되 시 킨다 키는
하게 되게 해야 돼야 는데 인데 은데 진다 지는 져 다 게 한다고 된다고 이라 라 이라고 라고 들 들은 들이 들을 들의 성 상 하면 되면 해도 이면 면""".split(),
                  key=len, reverse=True)


def _false_keys(item: dict) -> list[str]:
    """거짓 진술/선지의 키: 단일형은 '1'~'5', 합답형은 'ㄱ'~'ㄹ'."""
    if item["type"] == "single":
        ans = item["answer"]
        if item["polarity"] == "incorrect":
            return [str(ans)]
        return [str(k) for k in range(1, N_OPTIONS + 1) if k != ans]
    return [l for l in LETTERS if l not in item["true_statements"]]


def _text_of(item: dict, key: str) -> str:
    return item["options"][int(key) - 1] if item["type"] == "single" else item["statements"][key]


def _all_keys(item: dict) -> list[str]:
    return [str(k) for k in range(1, N_OPTIONS + 1)] if item["type"] == "single" else list(LETTERS)


def _answer_keys(item: dict) -> set[str]:
    """정답에 해당하는 텍스트 키 (단일형: 정답 선지, 합답형: 정답 조합의 진술)."""
    if item["type"] == "single":
        return {str(item["answer"])}
    return set(parse_combo(item["options"][item["answer"] - 1]))


def _format_errors(item: dict) -> list[str]:
    errs = []
    if not isinstance(item.get("id"), int) or isinstance(item.get("id"), bool):
        errs.append(f"id는 정수여야 함 ({item.get('id')!r})")
    t = item.get("type")
    if t not in ("single", "combo"):
        return [f"type은 single/combo여야 함 ({t!r})"]
    if item.get("polarity") not in ("correct", "incorrect"):
        errs.append(f"polarity는 correct/incorrect여야 함 ({item.get('polarity')!r})")
    req = ["stem", "options", "answer", "rationales", "fixes"] + (["statements", "true_statements"] if t == "combo" else [])
    errs += [f"필수 필드 {f} 없음" for f in req if f not in item]
    if errs:
        return errs
    if not (isinstance(item["stem"], str) and item["stem"].strip()):
        errs.append("stem(발문)은 비어 있지 않은 문자열이어야 함")
    opts = item["options"]
    if not (isinstance(opts, list) and len(opts) == N_OPTIONS and all(isinstance(o, str) and o.strip() for o in opts)):
        errs.append(f"선지는 비어 있지 않은 문자열 {N_OPTIONS}개여야 함")
    if type(item["answer"]) is not int or item["answer"] not in range(1, N_OPTIONS + 1):
        errs.append(f"answer는 1~{N_OPTIONS}여야 함 ({item['answer']!r})")
    if t == "single":
        if not (isinstance(item["rationales"], list) and len(item["rationales"]) == N_OPTIONS):
            errs.append(f"rationales는 선지별 {N_OPTIONS}개 목록이어야 함")
    else:
        st = item["statements"]
        if not (isinstance(st, dict) and set(st) == set(LETTERS) and all(isinstance(v, str) and v.strip() for v in st.values())):
            errs.append("statements는 ㄱ·ㄴ·ㄷ·ㄹ 네 진술이어야 함")
        ts = item["true_statements"]
        if not (isinstance(ts, list) and all(isinstance(x, str) for x in ts)):
            errs.append('true_statements는 ["ㄱ", "ㄷ"] 같은 목록이어야 함')
        elif not set(ts) <= set(LETTERS):
            errs.append("true_statements에 ㄱ~ㄹ 외 기호가 있음")
        if not (isinstance(item["rationales"], dict) and set(item["rationales"]) == set(LETTERS)):
            errs.append("rationales는 ㄱ·ㄴ·ㄷ·ㄹ 진술별 해설이어야 함")
        if not errs:
            for o in opts:
                try:
                    parse_combo(o)
                except ValueError as e:
                    errs.append(f"합답형 선지 형식 오류: {e}")
    if not isinstance(item["fixes"], dict):
        errs.append("fixes는 {키: 고친 문장} 형식이어야 함")
    elif not all(isinstance(v, str) for v in item["fixes"].values()):
        errs.append("fixes 값은 고친 문장(문자열)이어야 함 (null·숫자 불가)")
    return errs


def _strip_candidates(token: str) -> list[str]:
    cands, cur = [token], token
    for _ in range(3):
        if not cur:
            break
        for suf in SUFFIXES:
            if cur.endswith(suf):
                cur = cur[: -len(suf)]
                cands.append(cur)
                break
        else:
            break
    return cands


# 한자어에 거의 없고 외래어 음차에 흔한 음절 판별
_CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_LOAN_SYLLABLES = set("싱링닝팅딩킹핑슐톤론롤틴딘닌핀쿠덱렌텐넨펜센엔겐덴멘벤헨")
_NATIVE_OK = ("드물", "드러", "스스로", "그러", "크기", "일으키", "키우", "키워")


def _is_loan_syllable(ch: str) -> bool:
    code = ord(ch) - 0xAC00
    if not 0 <= code < 11172:
        return False
    cho, jung, jong = _CHO[code // 588], _JUNG[(code % 588) // 28], code % 28
    if ch in _LOAN_SYLLABLES:
        return True
    if cho == "ㅋ" and ch != "쾌":
        return True
    if jung == "ㅡ" and jong == 0 and cho not in "ㄱㄴㅇㅎ":
        return True  # 르 트 스 크 프 드 브 즈 츠
    if jung == "ㅔ" and cho in "ㄴㄷㄹㅁㅂㅌㅍㅎㅇ":
        return True  # 네 데 레 메 베 테 페 헤 에
    if jung == "ㅠ" and cho in "ㅁㅍㅋㅌㅈㅊㅅ":
        return True  # 뮤 퓨 큐 튜 쥬 츄 슈
    return False


def _looks_loanword(stem: str) -> bool:
    if any(stem.startswith(w) for w in _NATIVE_OK):
        return False
    if len(stem) == 2 and stem.endswith("르"):
        return False  # 빠르다·다르다·이르다 같은 고유어 '르' 용언
    return any(_is_loan_syllable(ch) for ch in stem)


def _norm_quotes(s: str) -> str:
    return s.translate(str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "`": "'"}))


def foreign_terms(text: str, source_text: str) -> list[str]:
    """text에서 강의자료(source_text)에 없는 용어: 원문에 없는 영문 토큰과,
    원문에 없는 음차 외래어(예: Dexamethasone → 덱사메타손). 한자어 일반 단어는 보지 않는다."""
    src = _norm_quotes(source_text).lower()
    text = _norm_quotes(text)
    src_nospace = re.sub(r"\s+", "", src)
    out: list[str] = []
    for tok in re.findall(r"[A-Za-z][A-Za-z0-9'\-]*", text):
        t = tok.strip("'-")
        if len(t) >= 2 and t.lower() not in src and t not in out:
            out.append(t)
    for tok in re.findall(r"[가-힣]+", text):
        if tok in EXAM_WORDS or tok in out:
            continue
        stripped = _strip_candidates(tok)
        if any(len(c) < 2 for c in stripped):
            continue  # 1음절 어간(쓰며, 간에 등)은 일반 활용형으로 보고 넘김
        if any(c in src_nospace for c in stripped):
            continue
        if _looks_loanword(stripped[-1]):
            out.append(tok)
    return out


def _similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


def _pair_and_convergence(it: dict, texts: dict[str, str], W) -> None:
    keys = list(texts)
    label = (lambda k: CIRCLED[int(k) - 1]) if it["type"] == "single" else (lambda k: k)
    sims = {(a, b): _similarity(texts[a], texts[b]) for i, a in enumerate(keys) for b in keys[i + 1:]}
    pairs = [f"{label(a)}-{label(b)}({r:.2f})" for (a, b), r in sims.items() if PAIR_SIMILARITY <= r < 1.0]
    if pairs:
        W(it["id"], f"거의 같은 문장 쌍 {', '.join(pairs)} — 한 군데만 달라 '둘 중 하나는 거짓'이 드러남, 서로 다른 사실로 바꿀 것")
    if it["type"] == "single":
        mean = {k: sum(r for p, r in sims.items() if k in p) / (len(keys) - 1) for k in keys}
        ans = str(it["answer"])
        top = max(mean.values())
        if mean[ans] == top and sum(v == top for v in mean.values()) == 1 and top >= CONVERGENCE_MIN:
            W(it["id"], f"수렴 단서: 정답 {label(ans)}이 다른 선지들과 가장 많이 겹침(평균 유사도 {top:.2f}) "
                        "— 오답을 모두 정답 문장에서 파생하지 말고 서로 다른 사실에서 가져올 것")


def _cap(n: int, ratio: float) -> int:
    """비율 상한을 개수로: 작은 세트에서 1개만으로 오류가 나지 않게 최소 1."""
    return max(1, math.floor(n * ratio))


def check(doc: dict, blueprint: dict | None = None, source_text: str | None = None) -> list[Finding]:
    fs: list[Finding] = []
    E = lambda iid, m: fs.append(Finding("error", iid, m))  # noqa: E731
    W = lambda iid, m: fs.append(Finding("warn", iid, m))  # noqa: E731

    if not isinstance(doc, dict):
        return [Finding("error", None, '최상위는 {"meta": ..., "items": [...]} 객체여야 함')]
    items = doc.get("items")
    if not isinstance(items, list) or not items:
        return [Finding("error", None, "items 목록이 비어 있거나 없음")]
    bad_idx = [i + 1 for i, it in enumerate(items) if not isinstance(it, dict)]
    if bad_idx:
        return [Finding("error", None, f"items의 {bad_idx}번째 원소가 문항 객체가 아님")]

    ok: list[dict] = []
    for it in items:
        iid = it.get("id")
        errs = _format_errors(it)
        for m in errs:
            E(iid, m)
        if not errs:
            ok.append(it)

    # 청사진 일치
    if blueprint is None:
        W(None, "청사진 없이 검사함 — 정답 배치·합답형 선지 일치 검사 생략")
    else:
        try:
            bp_items = {b["id"]: b for b in blueprint["items"]}
            bp_ids = [b["id"] for b in blueprint["items"]]
        except (KeyError, TypeError):
            return fs + [Finding("error", None, "청사진 형식 오류: blueprint.py가 만든 파일을 그대로 넘길 것")]
        if [it.get("id") for it in items] != bp_ids:
            E(None, "문항 번호/개수가 청사진과 다름")
        for it in ok:
            b = bp_items.get(it["id"])
            if b is None:
                continue
            for f in ("type", "polarity", "answer"):
                if it[f] != b[f]:
                    E(it["id"], f"청사진과 다름: {f} = {it[f]!r} (청사진 {b[f]!r}) — 청사진은 바꾸지 말 것")
            if it["type"] == "combo" == b["type"]:
                if [format_combo(parse_combo(o)) for o in it["options"]] != b["options"]:
                    E(it["id"], "합답형 선지가 청사진과 다름 — 청사진 선지를 그대로 쓸 것")
                if set(it["true_statements"]) != set(b["true_statements"]):
                    E(it["id"], f"참 진술이 청사진과 다름: {sorted(it['true_statements'])} (청사진 {b['true_statements']})")

    # 정답 배열
    if len(ok) == len(items):
        for v in key_violations([it["answer"] for it in items]):
            E(None, v)

    stems: dict[str, int] = {}
    longest = shortest = paren_items = absolute_items = 0
    foreign_items: list[tuple[int, list[str]]] = []
    singles = [it for it in ok if it["type"] == "single"]

    for it in ok:
        iid, typ = it["id"], it["type"]
        stem = it["stem"]
        neg = any(m in stem for m in INCORRECT_MARKERS)
        if it["polarity"] == "incorrect" and not neg:
            E(iid, "발문 극성 불일치: polarity가 incorrect인데 발문에 '옳지 않은'이 없음")
        if it["polarity"] == "correct" and neg:
            E(iid, "발문 극성 불일치: polarity가 correct인데 발문에 '옳지 않은/틀린'이 있음")
        if stem in stems:
            E(iid, f"발문 중복: {stems[stem]}번과 같은 발문")
        stems.setdefault(stem, iid)

        texts = {k: _text_of(it, k) for k in _all_keys(it)}
        if len(set(texts.values())) < len(texts):
            E(iid, "선지/진술 중복: 같은 문장이 두 번 나옴")
        _pair_and_convergence(it, texts, W)

        # 합답형 일관성
        if typ == "combo":
            truth = frozenset(it["true_statements"])
            expected = truth if it["polarity"] == "correct" else frozenset(LETTERS) - truth
            chosen = parse_combo(it["options"][it["answer"] - 1])
            if chosen != expected:
                E(iid, f"합답형 정답 불일치: 정답 선지 {format_combo(chosen)} ≠ "
                       f"{'참' if it['polarity'] == 'correct' else '거짓'} 진술 {format_combo(expected) or '(없음)'}")

        # 길이 단서 (단일형)
        if typ == "single":
            lens = [text_len(o) for o in it["options"]]
            a = it["answer"] - 1
            others = lens[:a] + lens[a + 1:]
            if lens[a] / statistics.mean(others) > LEN_RATIO_WARN:
                W(iid, f"정답 {CIRCLED[a]} 길이가 나머지 평균의 {lens[a] / statistics.mean(others):.2f}배 — 길이로 티 남")
            if lens[a] > max(others):
                longest += 1
            if lens[a] < min(others):
                shortest += 1
        else:
            lens = [text_len(s) for s in it["statements"].values()]
            med = statistics.median(lens)
            for l, s in it["statements"].items():
                if text_len(s) > med * STATEMENT_LEN_RATIO:
                    W(iid, f"진술 {l}이 다른 진술보다 길이가 너무 김 ({text_len(s)}자, 중앙값 {med:.0f}자)")

        # 괄호 단서
        akeys = _answer_keys(it)
        if any("(" in texts[k] for k in akeys) and not any("(" in texts[k] for k in texts if k not in akeys):
            paren_items += 1
            W(iid, "정답 쪽에만 괄호 설명이 있음 — 괄호는 빼거나 모든 선지에 맞출 것")

        # 절대어 단서
        fkeys = _false_keys(it)
        fset = set(fkeys)
        fixes_norm = {str(k): str(v) for k, v in it["fixes"].items()}
        for k in fkeys:
            used = [w for w in ABSOLUTE_WORDS if w in texts[k].lower() and w not in fixes_norm.get(k, "").lower()]
            if used:
                W(iid, f"거짓인 {k}에 절대어 '{used[0]}' — 한정어를 붙여 거짓을 만들지 말고 수치·방향·짝을 바꿀 것")
        abs_in_false = any(w in texts[k].lower() for k in fset for w in ABSOLUTE_WORDS)
        abs_in_true = any(w in texts[k].lower() for k in texts if k not in fset for w in ABSOLUTE_WORDS)
        if abs_in_false and not abs_in_true:
            absolute_items += 1

        # 한 점 변형 (fixes)
        fixes = {str(k): v for k, v in it["fixes"].items()}
        missing = [k for k in fkeys if not (isinstance(fixes.get(k), str) and fixes[k].strip())]
        if missing:
            E(iid, f"fixes 누락: 거짓인 {', '.join(missing)}의 '고친 원문 문장'이 없음")
        for k in fkeys:
            fx = fixes.get(k)
            if not fx:
                continue
            ratio = difflib.SequenceMatcher(None, texts[k], fx).ratio()
            if ratio == 1.0:
                W(iid, f"{k}: fixes가 원래 문장과 같음 — 고친 문장이 아님")
            elif ratio < FIX_MIN_SIMILARITY:
                W(iid, f"{k}: 거짓 문장과 고친 문장의 유사도 {ratio:.2f} — 한 점만 바꾼 오답이 아님(통째로 다른 문장)")
        extra = [k for k in fixes if k not in fset]
        if extra:
            W(iid, f"참인 {', '.join(extra)}에 fixes가 있음 — 참/거짓 배정 확인")

        # 용어 충실도
        if source_text is not None:
            terms: list[str] = []
            for t in [stem, *texts.values()]:
                terms += [x for x in foreign_terms(t, source_text) if x not in terms]
            if terms:
                foreign_items.append((iid, terms))
                W(iid, f"자료에 없는 용어(번역·임의 표기 의심): {', '.join(terms)} — 자료 표기로 바꾸거나 일반 단어인지 확인")

    if singles:
        n = len(singles)
        if longest > _cap(n, LONGEST_MAX):
            E(None, f"길이 단서: 단일형 {n}문항 중 {longest}문항에서 정답이 유일 최장 선지 (허용 {_cap(n, LONGEST_MAX)}개)")
        if shortest > _cap(n, SHORTEST_MAX):
            E(None, f"길이 단서: 단일형 {n}문항 중 {shortest}문항에서 정답이 유일 최단 선지 (허용 {_cap(n, SHORTEST_MAX)}개)")
    if paren_items >= PAREN_ERROR_COUNT:
        E(None, f"괄호 단서: {paren_items}문항에서 정답 쪽에만 괄호 설명")
    if absolute_items > _cap(len(ok), ABSOLUTE_MAX):
        E(None, f"절대어 단서: {absolute_items}문항에서 '{'·'.join(ABSOLUTE_WORDS[:4])}' 등이 거짓 쪽에만 있음")
    if len(foreign_items) >= FOREIGN_ERROR_ITEMS:
        ids = ", ".join(str(i) for i, _ in foreign_items)
        E(None, f"자료에 없는 용어가 {len(foreign_items)}문항({ids})에서 나옴 — 강의자료 표기로 통일할 것")
    return fs


def read_text(path: str) -> str:
    """UTF-8(BOM 포함) → cp949 순으로 읽는다. 둘 다 아니면 ValueError."""
    data = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{path}: UTF-8/cp949로 읽을 수 없음 — UTF-8로 다시 저장할 것")


def report(fs: list[Finding]) -> str:
    lines = []
    def order(f: Finding) -> tuple:
        iid = f.item_id
        return (f.level != "error", iid is not None, iid if isinstance(iid, int) else 0, str(iid))

    for f in sorted(fs, key=order):
        tag = "[오류]" if f.level == "error" else "[경고]"
        where = f" {f.item_id}번:" if f.item_id is not None else ""
        lines.append(f"{tag}{where} {f.msg}")
    ne = sum(f.level == "error" for f in fs)
    lines.append(f"\n오류 {ne}개, 경고 {len(fs) - ne}개" + (" — 통과" if ne == 0 else " — 오류를 모두 고친 뒤 다시 검사"))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="5지선다 문항 검사")
    ap.add_argument("items")
    ap.add_argument("--blueprint")
    ap.add_argument("--source", help="강의자료 텍스트 (용어 충실도 검사)")
    args = ap.parse_args(argv)
    try:
        doc = json.loads(read_text(args.items))
        bp = json.loads(read_text(args.blueprint)) if args.blueprint else None
        src = read_text(args.source) if args.source else None
    except (OSError, ValueError) as e:
        print(f"[오류] 파일을 읽을 수 없음: {e}")
        return 1
    fs = check(doc, bp, src)
    print(report(fs))
    return 1 if any(f.level == "error" for f in fs) else 0


if __name__ == "__main__":
    sys.exit(main())
