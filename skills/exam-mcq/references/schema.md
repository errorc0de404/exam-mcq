# items.json 형식

```json
{
  "meta": {"title": "부신피질 약물", "source": "lecture.pdf", "seed": 4821},
  "items": [
    {
      "id": 1, "type": "single", "polarity": "incorrect",
      "stem": "Dexamethasone suppression test에 대한 설명으로 옳지 않은 것은?",
      "options": [
        "선별검사는 1 mg을 밤 11시에 경구 투여한다",
        "선별검사에서 다음 날 아침 plasma cortisol을 측정한다",
        "Cushing's disease는 low dose에서 억제된다",
        "Ectopic ACTH syndrome은 high dose에서도 억제되지 않는다",
        "우울·불안 환자에서는 선별검사 결과를 신뢰하기 어렵다"
      ],
      "answer": 3,
      "rationales": [
        "p.2: 1 mg, 11 PM 경구",
        "p.2: 아침 plasma cortisol 측정",
        "p.2: Cushing's disease는 high dose에서 50% 이상 억제되고, low dose에서는 억제되지 않는다",
        "p.2: ectopic ACTH-producing tumor는 suppression 없음",
        "p.2: depression, anxiety 환자에서 not reliable"
      ],
      "fixes": {"3": "Cushing's disease는 high dose에서 억제된다"},
      "source": "p.2"
    },
    {
      "id": 2, "type": "combo", "polarity": "correct",
      "stem": "Dexamethasone suppression test 결과 해석으로 옳은 것만을 <보기>에서 있는 대로 고른 것은?",
      "statements": {
        "ㄱ": "선별검사 후 아침 plasma cortisol > 5 mcg/dL이면 Cushing's syndrome을 의심한다",
        "ㄴ": "High dose에서 억제되지 않고 ACTH가 낮으면 ectopic ACTH-producing tumor를 시사한다",
        "ㄷ": "High dose에서 50% 감소하면 Cushing's disease를 시사한다",
        "ㄹ": "선별검사에서 정상인의 plasma cortisol은 10 mcg/dL 미만이다"
      },
      "true_statements": ["ㄱ", "ㄷ"],
      "options": ["ㄱ", "ㄱ, ㄷ", "ㄴ, ㄹ", "ㄱ, ㄴ, ㄷ", "ㄴ, ㄷ, ㄹ"],
      "answer": 2,
      "rationales": {
        "ㄱ": "p.2: > 5 mcg/dL → Cushing's syndrome",
        "ㄴ": "p.2: ACTH가 낮으면 cortisol-producing tumor, 높으면 ectopic",
        "ㄷ": "p.2: Cushing's DZ: 50% reduction",
        "ㄹ": "p.2: Normal < 3 mcg/dL"
      },
      "fixes": {
        "ㄴ": "High dose에서 억제되지 않고 ACTH가 높으면 ectopic ACTH-producing tumor를 시사한다",
        "ㄹ": "선별검사에서 정상인의 plasma cortisol은 3 mcg/dL 미만이다"
      },
      "source": "p.2"
    }
  ]
}
```

## 필드 규칙
- `type`, `polarity`, `answer`: 청사진 값 그대로. 합답형은 `options`, `true_statements`도 청사진 값 그대로.
- `options`: 5개. 합답형 선지는 `"ㄱ, ㄷ"`처럼 쉼표와 공백으로 구분.
- `rationales`: 단일형은 선지 순서대로 5개 목록, 합답형은 ㄱ~ㄹ 키. 쪽 번호와 근거를 적는다.
- `fixes`: **거짓인 선지/진술마다 필수.** 키는 단일형 `"1"`~`"5"`, 합답형 `"ㄱ"`~`"ㄹ"`. 값은 그 문장을 자료대로 고친 참 문장.
  - 단일형 correct → 정답이 아닌 4개가 키 / 단일형 incorrect → 정답 1개가 키.
  - 합답형 → `true_statements`에 없는 진술이 키.
- `source`: 근거 쪽수.
