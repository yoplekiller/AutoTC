# Phase 1b — TC 단계에 원문·예외 케이스 목록 투입, 인용 검증, 원문 기준 커버리지 (2026-12-10)

브랜치 `feat/phase1-foundation`. **LLM 출력 품질에 대한 효과는 측정 전.**

## 왜
- B2: TC 단계(`_call_tc_api`)는 원문 기획서를 못 보고, 보완 단계 LLM이 요약한 요구사항만 봤다.
- 보완 프롬프트가 요구사항을 "기능 3~5개, 예외 2~3개"로 제한 → 12-10 측정에서 REQ 6~9개 vs 기획서 예외 케이스 12~19개. 예외 케이스 커버 60%(Claude 수작업)의 유력한 원인(가설).
- 코드 커버리지 지표는 "REQ → 조건" 기준이라 요약에서 빠진 케이스를 못 봤다.
- 기획서에 적힌 오류 문구를 "오류 문구가 노출됨"으로 뭉갠 TC가 '수정' 판정의 큰 몫(EOLMA-01 3건, 패턴 5).

## 무엇을 바꿨나
| 파일 | 내용 |
|---|---|
| `src/tc_core.py` 보완 프롬프트 | REQ 개수 제한 "(3~5개)", "(2~3개)" → "티켓 설명에 있는 만큼 빠짐없이, 줄이거나 지어내지 말 것" |
| `src/tc_core.py` `_source_block` (신규) | TC 단계 프롬프트에 원문 + 원문 예외 케이스 목록(`EXC-n`, '확인 필요' 케이스는 "기대결과 정하지 말 것" 표시) + `spec_case_refs` 인용 요구. 원문 블록은 Jira·시트 흐름에도 들어감(B2 공통 수정) |
| `src/tc_core.py` | TC JSON 형식에 `spec_case_refs`, 앞 유형 TC 목록에 인용 번호 표시, `generate_test_cases(spec_cases=)` (기본 None — 기존 호출 호환) |
| `src/spec_coverage.py` (신규) | `verify_spec_case_refs`: 케이스 기대 쪽 따옴표 문구가 TC 기대결과에 원문 그대로 없으면 PASS→REVIEW, '확인 필요' 케이스에 기대결과를 정하면 PASS→REVIEW, 숫자는 하나 이상 있는지 표시만. `compute_spec_case_coverage`: 케이스별 COVERED / CLAIMED_UNANCHORED / CLAIMED_MISMATCH / MISSING / OPEN_QUESTION, 인용 기준·검증 기준 비율, 빠진 케이스 목록. REJECT·중복 후보 TC는 커버로 안 셈 |
| `src/generate_tc_from_spec.py` | 원문 예외 케이스를 TC 단계에 넘기고 결과 JSON에 `spec_case_coverage` 추가 |
| `tests/test_spec_coverage.py` (신규, 10개) | 문구 원문 대조, 숫자 앵커, 앵커 없음·확인 필요, 강등 범위, REJECT 유지, 커버리지 상태·비율, 중복 TC 제외, 프롬프트에 원문·목록 포함, 파이프라인 전체 재생 |

## 검증
- `python -m pytest -q` 109 passed.
- 실제 LLM 출력 효과는 미측정. 확인할 것: 예외 케이스 커버(수작업 60% → ?), 새 코드 지표와 Claude 수작업 판정의 일치도, TC 수·검토 부담 증가, 공백 지어냄 재발 여부(원문을 보게 되면서 '확인 필요' 케이스에 기대결과를 정할 위험), 입력 토큰·비용 증가.

## 예상 비용 영향 (추정)
- 데모 기획서 원문 1,400~2,300자 → TC 호출마다 입력 약 1,000~2,000토큰 추가(추정), 기획서당 TC 호출 4~6회 → 기획서당 약 +7~15원(2026 단가). TC 수가 늘면 출력도 증가.
- 10개 재측정 1회 예상 약 1,000~1,500원, 15분 안팎.

## 남은 일
- 10개 재측정 + Claude 채점(승인 후).
- 1c 조건 선설계.
