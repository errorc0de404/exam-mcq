"""출제 청사진 생성: 정답 번호 배열과 합답형 정답 조합·선지 세트를 모델이 쓰기 전에 정한다.

사용: python scripts/blueprint.py --n 20 --combo 8 --incorrect 0.4 [--seed 123] --out blueprint.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import random
import sys
from collections import Counter
from functools import lru_cache

from common import LETTERS, N_OPTIONS, combo_sort_key, format_combo, key_violations

MAX_TRIES = 10_000
ALL_COMBOS: tuple[frozenset[str], ...] = tuple(
    frozenset(c) for r in range(1, len(LETTERS) + 1) for c in itertools.combinations(LETTERS, r)
)
# 정답 조합 크기별 표집 가중치 (2·3개 위주, 1개·전부는 드물게)
SIZE_WEIGHTS = {1: 0.10, 2: 0.40, 3: 0.35, 4: 0.15}
MAX_ALL_RATIO = 0.15     # "ㄱ, ㄴ, ㄷ, ㄹ" 정답 비율 상한 (올림)
MAX_SINGLE_RATIO = 0.25  # 기호 1개 정답 비율 상한 (내림, 최소 1)
LETTER_RATE = (0.3, 0.7) # 합답형 4문항 이상일 때 각 기호가 정답에 포함되는 비율


class BlueprintError(ValueError):
    pass


def make_key(n: int, rng: random.Random) -> list[int]:
    base = [k for k in range(1, N_OPTIONS + 1) for _ in range(n // N_OPTIONS)]
    for _ in range(MAX_TRIES):
        key = base + rng.sample(range(1, N_OPTIONS + 1), n % N_OPTIONS)
        rng.shuffle(key)
        if not key_violations(key):
            return key
    raise BlueprintError(f"정답 배열 생성 실패 (n={n})")


def _options_ok(opts: list[frozenset[str]], answer: frozenset[str]) -> bool:
    cnt = Counter(l for o in opts for l in o)
    if not all(1 <= cnt[l] <= N_OPTIONS - 1 for l in LETTERS):
        return False  # 모든 선지에 있거나 어디에도 없는 기호 = 소거법 단서
    majority = frozenset(l for l in LETTERS if cnt[l] >= 3)
    return majority != answer  # 다수결로 정답이 나오면 단서


@lru_cache(maxsize=None)
def _valid_option_sets(answer: frozenset[str], position: int) -> tuple[tuple[frozenset[str], ...], ...]:
    pool = [c for c in ALL_COMBOS if c != answer]
    out = []
    for distractors in itertools.combinations(pool, N_OPTIONS - 1):
        opts = sorted((answer, *distractors), key=combo_sort_key)
        if opts.index(answer) == position - 1 and _options_ok(opts, answer):
            out.append(tuple(opts))
    return tuple(out)


def make_combo_options(answer_set: frozenset[str], position: int, rng: random.Random) -> list[frozenset[str]] | None:
    choices = _valid_option_sets(frozenset(answer_set), position)
    return list(rng.choice(choices)) if choices else None


def _combo_sets_ok(sets: list[frozenset[str]]) -> bool:
    k = len(sets)
    if sum(len(s) == 4 for s in sets) > math.ceil(k * MAX_ALL_RATIO):
        return False
    if sum(len(s) == 1 for s in sets) > max(1, math.floor(k * MAX_SINGLE_RATIO)):
        return False
    if k >= 4:
        lo, hi = LETTER_RATE
        if not all(lo <= sum(l in s for s in sets) / k <= hi for l in LETTERS):
            return False
    return True


def _sample_answer_set(position: int, rng: random.Random) -> frozenset[str]:
    feasible = [c for c in ALL_COMBOS if _valid_option_sets(c, position)]
    weights = [SIZE_WEIGHTS[len(c)] / sum(len(d) == len(c) for d in feasible) for c in feasible]
    return rng.choices(feasible, weights=weights)[0]


def make_blueprint(n: int, n_combo: int, incorrect_ratio: float, seed: int | None) -> dict:
    if n < 1:
        raise BlueprintError(f"문항 수는 1 이상이어야 함 (n={n})")
    if not 0 <= n_combo <= n:
        raise BlueprintError(f"합답형 문항 수({n_combo})는 0~전체 문항 수({n}) 사이여야 함")
    if not 0 <= incorrect_ratio <= 1:
        raise BlueprintError(f"옳지 않은 것 비율은 0~1 사이여야 함 ({incorrect_ratio})")
    if seed is None:
        seed = random.SystemRandom().randrange(1, 1_000_000)
    rng = random.Random(seed)

    combo_idx = set(rng.sample(range(n), n_combo))
    incorrect_idx = set(rng.sample(range(n), int(n * incorrect_ratio + 0.5)))

    for _ in range(MAX_TRIES):
        key = make_key(n, rng)
        sets = {i: _sample_answer_set(key[i], rng) for i in combo_idx}
        if _combo_sets_ok(list(sets.values())):
            break
    else:
        raise BlueprintError("합답형 정답 조합 배치 실패: 문항 수나 비율을 바꿔 다시 시도")

    items = []
    for i in range(n):
        item = {"id": i + 1, "type": "combo" if i in combo_idx else "single",
                "polarity": "incorrect" if i in incorrect_idx else "correct", "answer": key[i]}
        if i in combo_idx:
            ans = sets[i]
            opts = make_combo_options(ans, key[i], rng)
            true_set = ans if item["polarity"] == "correct" else frozenset(LETTERS) - ans
            item.update(options=[format_combo(o) for o in opts], answer_set=sorted(ans, key=LETTERS.index),
                        true_statements=sorted(true_set, key=LETTERS.index))
        items.append(item)
    return {"seed": seed, "items": items}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="5지선다 출제 청사진 생성")
    ap.add_argument("--n", type=int, default=20, help="전체 문항 수")
    ap.add_argument("--combo", type=int, default=8, help="합답형 문항 수")
    ap.add_argument("--incorrect", type=float, default=0.4, help="'옳지 않은 것' 문항 비율 (0~1)")
    ap.add_argument("--seed", type=int, default=None, help="생략하면 무작위")
    ap.add_argument("--out", default="blueprint.json")
    args = ap.parse_args(argv)
    try:
        bp = make_blueprint(args.n, args.combo, args.incorrect, args.seed)
    except BlueprintError as e:
        print(f"[오류] {e}", file=sys.stderr)
        return 2
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(bp, f, ensure_ascii=False, indent=1)
    key = " ".join(str(i["answer"]) for i in bp["items"])
    print(f"청사진 저장: {args.out} (seed={bp['seed']}, {args.n}문항, 합답형 {args.combo})\n정답 배열: {key}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
