# 2026-12-10 — REQ 원문 근거 대조 (지어낸 요구사항을 근거로 단 TC 강등)

## 왜
- 중복 방지 후 10개 재측정에서 남은 삭제 24건 중 **보안 창작 9 + 기획 공백을 기대결과로 지어냄 8 = 17건(71%)**.
- 이 중 6개 기획서의 삭제 TC 12개를 도구 판정과 대조: **9개가 Quality Gate PASS**, 3개만 REVIEW.
- 원인: TC는 REQ 번호를 근거로 달았지만, 그 REQ 자체를 기획서 보완 단계(`augment_ticket_spec`)에서 LLM이 지어냄.
  - EOLMA-03 REQ-8 "토스 사용자 고유 식별자 기반 데이터 격리·통신 암호화"
  - MGMK-03 REQ-9 "권한 거부 시 저장 실패 안내 + 설정 안내" (기획서에 없는 공백)
  - OMIP-03 REQ-5 "환경 데이터 수신 실패 시 대체 문구, 잘못된 추천 방지" (기획서 #16은 "처리 방식 확인 필요")
- `traceability.parse_requirements`는 REQ-N을 전부 "명시적 요구사항(OK)"으로 취급했고, TC 검사는 "참조한 REQ가 존재하나"만 봤다 → 지어낸 REQ를 근거로 단 TC가 통과.
- 패턴 2(공백 지어냄)와 패턴 3(보안 창작)이 같은 구멍에서 나온다고 판단.

## 무엇을 바꿨나
| 위치 | 변경 |
|---|---|
| `tc_core.augment_ticket_spec` 프롬프트 | REQ마다 `(근거: "원문 그대로 복사")`, 원문에 없으면 `(근거: 추론)`. 보안·권한은 원문에 언급이 있을 때만. 정해지지 않은 동작은 REQ가 아니라 질문으로 |
| `traceability.find_unverified_requirements` (신규) | REQ 인용이 원문에 있는지 대조. 문자·숫자만 남겨 비교(공백·문장부호·따옴표·표 기호 무시), 6자 미만 인용은 근거로 안 봄, `…`로 나눈 조각은 모두 원문에 있어야 함. 의미 판단은 안 함 |
| `traceability.parse_requirements(source_text=)` | 확인 안 된 REQ → `status=NEEDS_CLARIFICATION`, `source_type=INFERRED_REQUIREMENT`(schemas에 추가). 원문을 안 주면 기존 동작 |
| `tc_core.apply_req_source_check` (신규) + `generate_test_cases` 끝에서 호출 | 근거 REQ가 **전부** 확인 안 된 TC → `requirement_status=NEEDS_CLARIFICATION`, PASS면 REVIEW, `quality_reason`에 사유. 확인된 REQ가 하나라도 있으면 유지. TC는 지우지 않음(AGENTS.md 규칙 5). 모든 TC에 `unverified_requirement_refs` 필드 |
| `generate_tc_from_spec` · `generate_tc` · `watch_sheet` | `parse_requirements`에 원문 전달(한 줄씩) |

## 검증
- `tests/test_req_source_check.py` 14개 — 수정 전 코드에서 수집 단계 실패(함수 없음) 확인 후 구현.
- `python -m pytest -q` 75 passed (기존 61 + 14).

## 측정 (같은 날, Gemini 10개 각 1회, Claude 채점) — 상세 [docs/eval/2026-12-10_req-source-check.md](../eval/2026-12-10_req-source-check.md)
| | 중복 방지 후 | 이 수정 후 |
|---|---|---|
| TC 개수 | 161 | 140 |
| 사용 / 수정 / 삭제 | 73% / 12% / 15% | **91% / 9% / 1%** |
| 경계값 / 공백 | 25/35, 11/21 | 29/35(엄격 26), 15/21 |
| 예외 케이스 커버 | (안 셈) | 81/136 (60%) |
| 10개 시간 / 비용 | — | 758초 / 807원 |

- 보안 창작·공백 지어냄 삭제 17건 → 0. 원문에 없는 REQ가 0개였음 → **효과는 프롬프트 쪽**, 대조기는 잡을 게 없었음.
- **측정 중 대조기 버그 3건 발견 → 6b208c0 수정**(실패 테스트 4개 먼저 확인, pytest 79):
  1. LLM이 `- REQ-2.`로 쓰자 REQ 경계를 못 찾아 6개 기획서에서 REQ가 2~3개만 파싱 → 나머지는 대조·추적성에서 빠짐
  2. 인용 안에 따옴표가 또 있으면(`""새 정산 시작하기" → …"`) 인용을 못 읽음 → 오탐
  3. 인용에 `\n` 두 글자 → 'n'이 남아 원문과 불일치 → 오탐
  - 당시 강등 11건 전부 오탐 → 같은 출력에 수정 대조기를 다시 적용하면 1건(이것도 오탐: 인용에 원문에 없는 "오류 문구:" 라벨).
- 대가: TC 수 감소. OMIP-02 복장 구간 경계 TC 3회 연속 0개, EOLMA-02 "어제 지출 → 배정액 감소" 누락 등 핵심 누락(패턴 4)은 그대로.

## 남은 일 / 영향
- 대조기 오탐 1건 유형(인용에 라벨을 덧붙임) — 조각 일부 일치 허용은 지어낸 인용도 통과시킬 수 있어 보류. 오탐이면 REVIEW 표시만 되므로 비용은 작음.
- 다음 측정 대상: 핵심 누락(커버 60%) — 기획서 5절 번호마다 TC가 있는지 코드로 대조하는 방향 검토.
- Jira 티켓 흐름(`watch_sheet`)은 티켓 설명이 짧아 추론 REQ가 많다 → REVIEW TC가 크게 늘 수 있음. 의도한 방향("원문에 없는 건 사람이 확인")이지만 시트에서 체감이 바뀜.
- 강등은 표시일 뿐, LLM이 지어낸 기대결과 자체를 막지는 않는다. 다음 단계 후보: 질문 칸에 걸린 조건은 TC 생성 대상에서 빼기.
