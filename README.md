# exam-mcq

강의 PDF·필기·교재를 주면 **실제 시험처럼 미묘한 한 군데를 틀리게 만든 5지선다**를 출제하는 Claude 스킬입니다.

- 단일형: "옳은 것은?" / "옳지 않은 것은?"
- 합답형: 〈보기〉 ㄱ·ㄴ·ㄷ·ㄹ에서 "있는 대로 고른 것은?" ("모두 고르시오" 스타일)
- 과목 무관 (의대 약리·병리·미생물·기생충 자료로 테스트)

## 왜 만들었나
그냥 Claude에게 문제를 내 달라고 하면 이런 일이 생깁니다.

| 흔한 문제 | 이 스킬의 대응 |
|---|---|
| 정답 번호가 쏠리거나 연속·패턴이 생김 | 정답 배열을 **스크립트가 먼저 정함** (번호별 균등, 3연속·순차·주기 반복 금지) |
| 합답형 정답이 "ㄱ, ㄴ, ㄷ, ㄹ"로 쏠림, 소거법으로 풀림 | 정답 조합과 선지 5개도 스크립트가 정함 |
| 정답 선지만 길고 자세하거나 괄호 설명이 붙음 | 검사기가 길이·괄호 단서를 수치로 잡음 |
| 오답이 "절대 금기", "~에서만"처럼 대놓고 틀림 | 오답마다 **고친 원문 문장**을 쓰게 하고 유사도로 '한 점만 바꿨는지' 검사 |
| 오답이 정답 문장의 변형이라 겹치는 걸 고르면 정답 | 수렴 단서·거의 같은 선지 쌍 검사 |
| 자료의 `Dexamethasone`을 "덱사메타손"으로 멋대로 번역 | 강의자료 원문과 대조해 자료에 없는 용어를 잡음 |

## 설치

**Claude Code**
```bash
npx skills add errorc0de404/exam-mcq
```
또는 `skills/exam-mcq` 폴더를 `~/.claude/skills/exam-mcq`로 복사합니다.

**Claude 앱 (claude.ai / 데스크톱)**
1. [Releases](https://github.com/errorc0de404/exam-mcq/releases)에서 `exam-mcq.zip`을 받습니다.
2. 설정 → 기능(Capabilities) → 코드 실행을 켜고, 스킬(Skills) → 스킬 업로드로 zip을 올립니다.

## 사용
강의 PDF를 주고 이렇게 말하면 됩니다.
> 이 PDF로 5지선다 20문항 내줘. 합답형 8개 넣어서.

기본값은 20문항 · 합답형 8 · '옳지 않은 것' 40%입니다. 문제지(`exam.md`)를 먼저 보여주고, 해설지(`answers.md`)는 다 푼 뒤에 보여줍니다.
자료가 짧으면 자료 밖 지식으로 채우지 않고 문항 수를 줄입니다.

## 구성
```
skills/exam-mcq/
  SKILL.md                     워크플로와 선지 작성 규칙
  references/distractor-craft.md  미묘한 오답 만드는 법
  references/schema.md         items.json 형식
  scripts/extract_text.py      PDF → 쪽 표시 텍스트 (pymupdf 또는 pypdf)
  scripts/blueprint.py         정답 배열·합답형 조합 사전 결정
  scripts/check_items.py       찍기 단서·형식·용어 검사
  scripts/render.py            문제지/해설지 분리 출력
tests/                         pytest (python -m pytest tests -q)
```
스크립트는 Python 3.10+ 표준 라이브러리만 씁니다 (PDF 추출만 pymupdf 또는 pypdf 필요).

## 한계
- 문항의 학술적 정확성과 정답 유일성은 Claude가 자료와 대조해 확인하지만 기계적으로 보장하지는 않습니다. 해설지의 출처 쪽수로 확인하세요.
- 용어 검사는 영문 토큰과 음차 외래어만 잡습니다. 한자어 번역(예: Plasma → 혈장)은 스킬 지침으로만 막습니다.

## License
MIT
