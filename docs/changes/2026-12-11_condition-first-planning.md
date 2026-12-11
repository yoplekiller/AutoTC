# Phase 1c — 테스트 조건을 TC보다 먼저 설계해 유형별 TC 단계에 넣기 (2026-12-11)

브랜치 `feat/phase1-foundation`. **LLM 출력 품질에 대한 효과는 측정 전.**

## 왜
- 조건 설계(`condition_planner` 규칙 + `llm_condition_planner` LLM 분할)는 TC를 다 만든 **뒤**에 추적성 계산용으로만 돌았다.
  TC 단계는 "무엇을 검증할지" 목록 없이 유형 이름(기능·예외처리·경계값…)만 보고 썼다.
- 결과로 쉬운 케이스는 유형마다 겹치고 핵심 정책은 빠지는 패턴 4가 남았다(TODO #7, OMIP-02 복장 경계 3회 연속 0개 — 1b 원문 투입 후 4개 측정에서는 해소, 10개 측정 전).
- 사후 매핑(`assign_test_cases_with_llm`)은 TC가 어느 조건을 검증하는지 LLM이 다시 추측하는 호출이라, TC가 직접 인용하면 필요 없다.

## 무엇을 바꿨나
| 파일 | 내용 |
|---|---|
| `src/generate_tc_from_spec.py` | 순서 변경: 보완 → **조건 설계(규칙 + LLM 분할)** → 플랜 → 유형별 TC. 조건 목록을 `generate_test_cases(conditions=)`로 넘김. 사후 매핑은 인용 없는 TC만 |
| `src/tc_core.py` `_condition_block` (신규) | 유형별 TC 프롬프트에 조건 목록 + `condition_refs` 인용 요구. 정책 미확정(NEEDS_CLARIFICATION) 조건은 "기대결과를 정하지 말 것" 표시. 목록 밖 조건 지어내기 금지 |
| `src/tc_core.py` | TC JSON 형식에 `condition_refs`, `sanitize_tc`가 리스트로 정규화(리스트 아니면 빈 배열), 앞 유형 TC 목록에 인용한 조건 번호 표시. `conditions` 기본값 None — Jira·시트 흐름(`generate_tc.py`, `watch_sheet.py`)은 동작 그대로 |
| `src/traceability.py` `assignments_from_condition_refs` (신규) | TC 인용을 믿지 않고 "있는 조건 + TC가 참조한 요구사항 소속"만 받아들임. 탈락 번호는 `invalid_condition_refs`에 남김(TC는 안 지움). 최종 연결은 기존 `link_test_cases` 검증을 한 번 더 거침 |
| `src/llm_condition_planner.py` `assign_uncited_test_cases` (신규) | 인용한 TC는 그대로, 인용 없는 TC만 사후 매핑 호출. 전부 인용하면 호출 0회 |
| `tests/test_condition_first.py` (신규, 7개) | 프롬프트에 조건 목록·미확정 표시, `condition_refs` 정규화, 유효하지 않은 인용 버림, 호출 순서(조건 설계가 플랜보다 먼저), 인용 시 사후 매핑 호출 없음, 인용 조건 연결·커버 집계 |

### 기존 테스트 기대값 변경 (1건)
- `tests/test_replay_pipeline.py::test_replay_pipeline_tags_every_call_with_a_stage`: 호출 순서 기대값을
  `augment, plan, tc…, condition…` → `augment, condition:refine, plan, tc…, condition…`으로 바꿈.
  이 변경의 목적 자체가 조건 설계를 TC 앞으로 옮기는 것이라서다. 단계 태그 누락(`unknown`) 검사는 그대로.

## 검증
- `python -m pytest -q` 120 passed (113 → 120), 분할 버그 수정 후 122. 새 테스트는 수정 전 코드에서 import 실패로 전부 실패함을 확인.
- 실제 LLM 출력 효과는 미측정. 확인할 것: 조건 인용률(로그 "조건 인용: TC n/m"), 조건 커버(`coverage_report`), 1b 대비 사용·삭제·예외 케이스 커버, TC 수 변화, 조건 목록에 끌려 근거 없는 TC가 늘지 않는지, 입력 토큰·비용.

## 1차 측정 (OMIP-02, 2026-12-11, 1회) — 조건 분할이 동작하지 않음, 버그 발견
- 결과: TC 22개, 22/22가 유효한 조건 번호 인용, 예외 케이스 14/19(인용 기준, 1b와 같음), 123초, 160원(1b 147원).
- 하지만 **LLM 조건 분할 응답이 잘려 파싱 실패 → 조건 38개 전부 '요구사항당 1개'로 폴백**. TC 22개가 조건 10개에 몰림(COND-REQ-5에 7개).
  즉 1c의 핵심(조건 단위 목록)이 실제로는 들어가지 않은 측정이다. 채점하지 않음.
- 원인: 확정 REQ 32개를 한 번에 요청 → 출력 2,496/2,500 토큰에서 JSON이 끊김. **1b 측정 로그에도 같은 경고**가 있었다
  (그때는 조건 설계가 추적성용이라 TC에는 영향 없었음).
- 수정: 요구사항을 6개씩 묶어 호출(`REFINE_BATCH_SIZE`), 묶음당 출력 상한 4,000, 묶음 하나가 실패해도 나머지 묶음 결과는 유지.
  테스트 2개 추가(수정 전 코드에서 2개 모두 실패 확인). pytest 122.
- 호출 수 증가: OMIP-02 기준 조건 설계 1회 → 약 6회(입력은 묶음마다 짧아짐).

## 예상 비용 영향 (추정)
- 조건 설계 호출이 TC 생성 뒤에서 앞으로 옮겨졌을 뿐 횟수는 같다(규칙으로 안 쪼개진 확정 요구사항이 있을 때 1회).
- 조건 목록이 TC 호출마다 들어가 입력이 늘고(조건 10~30줄 추정), 인용이 잘 되면 사후 매핑 호출 1회가 빠진다.
- 기획서 1개 측정 약 150원 안팎(1b 4개 528원 기준 추정), 10개 약 1,500원 안팎.

## 남은 일
- 기획서 1개 측정(승인 후) → 결과 보고 10개 재측정 여부 결정.
- Jira·시트 흐름에도 조건 선설계를 넣을지(지금은 기획서 흐름만).
