"""exam-mcq 공통 규칙: 합답형 기호, 조합 표기, 정답 배열 규칙, 길이 측정."""

from __future__ import annotations

import math
import re
from collections import Counter

LETTERS: tuple[str, ...] = ("ㄱ", "ㄴ", "ㄷ", "ㄹ")
CIRCLED = ("①", "②", "③", "④", "⑤")
N_OPTIONS = 5

MAX_RUN = 2          # 같은 번호 최대 연속 개수
MAX_SEQUENTIAL = 3   # 1,2,3 / 5,4,3 처럼 1씩 변하는 최대 길이
PERIOD_WINDOW = 6    # 주기 2·3 반복이 이 길이 이상 이어지면 위반


def parse_combo(s: str) -> frozenset[str]:
    parts = [p for p in re.split(r"[,\s]+", s.strip()) if p]
    if not parts:
        raise ValueError(f"빈 조합: {s!r}")
    bad = [p for p in parts if p not in LETTERS]
    if bad:
        raise ValueError(f"합답형 기호가 아님: {bad} (허용: {', '.join(LETTERS)})")
    if len(set(parts)) != len(parts):
        raise ValueError(f"기호 중복: {s!r}")
    return frozenset(parts)


def format_combo(combo: frozenset[str] | set[str] | list[str]) -> str:
    return ", ".join(l for l in LETTERS if l in combo)


def combo_sort_key(combo: frozenset[str]) -> tuple:
    return (len(combo), tuple(LETTERS.index(l) for l in LETTERS if l in combo))


def _longest_run(key: list[int], step: int) -> tuple[int, int]:
    """key[i+1] - key[i] == step 이 이어지는 최장 구간 (길이, 시작 index)."""
    best, best_start, cur, start = 1 if key else 0, 0, 1, 0
    for i in range(1, len(key)):
        if key[i] - key[i - 1] == step:
            cur += 1
        else:
            cur, start = 1, i
        if cur > best:
            best, best_start = cur, start
    return best, best_start


def key_violations(key: list[int]) -> list[str]:
    """정답 번호 배열이 찍기 단서를 주는지 검사. 빈 리스트면 통과."""
    out: list[str] = []
    n = len(key)
    if n == 0:
        return out
    if any(k not in range(1, N_OPTIONS + 1) for k in key):
        out.append(f"정답 번호는 1~{N_OPTIONS}이어야 함: {key}")
        return out

    lo, hi = n // N_OPTIONS, math.ceil(n / N_OPTIONS)
    counts = Counter(key)
    skewed = {k: counts.get(k, 0) for k in range(1, N_OPTIONS + 1) if not lo <= counts.get(k, 0) <= hi}
    if skewed:
        dist = ", ".join(f"{CIRCLED[k - 1]} {counts.get(k, 0)}개" for k in range(1, N_OPTIONS + 1))
        out.append(f"정답 번호 편중: {dist} (각 {lo}~{hi}개여야 함)")

    run, start = _longest_run(key, 0)
    if run > MAX_RUN:
        out.append(f"같은 정답 {CIRCLED[key[start] - 1]}이 {start + 1}번부터 {run}번 연속")

    for step, name in ((1, "오름"), (-1, "내림")):
        run, start = _longest_run(key, step)
        if run > MAX_SEQUENTIAL:
            seq = ",".join(str(k) for k in key[start:start + run])
            out.append(f"정답 번호 순차({name}) 패턴: {start + 1}번부터 {seq}")

    for p in (2, 3):
        streak = p  # 처음 p개는 비교 대상 없이 시작
        for i in range(p, n):
            streak = streak + 1 if key[i] == key[i - p] else p
            if streak >= PERIOD_WINDOW and len(set(key[i - streak + 1:i + 1])) > 1:
                seg = ",".join(str(k) for k in key[i - streak + 1:i + 1])
                out.append(f"정답 번호 주기 {p} 반복 패턴: {i - streak + 2}번부터 {seg}")
                break
    return out


def text_len(s: str) -> int:
    return len(re.sub(r"\s+", "", s))
