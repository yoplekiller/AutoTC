# Phase 1 기반 작업 — 사용량·비용 기록, 재생(replay) 테스트, CI pytest (2026-12-10)

브랜치: `feat/phase1-foundation`. 품질 고도화 Phase 1(원문 기준 커버리지 → TC 단계 원문 투입 → 조건 선설계)의 전후 비교를 위한 기반. **TC 생성 결과(프롬프트·판정 규칙)는 바꾸지 않음.**

## 왜
- 12-10 10개 측정의 시간·토큰·비용은 저장소 밖 스크립트로 얻었다 → 측정할 때마다 같은 스크립트가 있어야 재현 가능. 코드 안으로 옮긴다.
- Phase 1에서 프롬프트·파이프라인을 바꾸면 단계 연결이 깨져도 단위 테스트로는 안 잡힌다(LLM 단계는 테스트 대상 밖이었음). LLM 없이 기획서 1개 전체를 돌리는 테스트가 필요하다.
- 테스트 79개가 로컬에서만 돌았다(CI는 시트 감시 워크플로뿐, TODO #10).

## 무엇을 바꿨나
| 파일 | 내용 |
|---|---|
| `src/llm_usage.py` (신규) | `UsageTracker`: 클라이언트의 `.chat.completions.create`만 감싸 호출마다 단계·성공 여부·시간·입력/출력/생각/캐시 토큰 기록. 실패 호출도 기록(재시도 비용). `llm_stage()` contextvar로 단계 이름 부여. 비용 = 입력 × 입력 단가 + (total − prompt) × 출력 단가(생각 토큰 포함), 캐시 단가는 설정돼 있을 때만 적용 |
| `config/pricing.toml` (신규) | 단가·환율 설정. Gemini 3.8 Flash 2026/2027 단가, Groq gpt-oss-120b. 출처·확인 날짜 기록. 실행 날짜 기준으로 단가 선택 |
| `src/tc_core.py` | `augment` · `plan` · `tc:<유형>` 단계 이름 부여(동작 변경 없음) |
| `src/llm_condition_planner.py` | `condition:refine` · `condition:assign` 단계 이름(`_chat_json`에 `stage` 인자, 기본값 있어 기존 호출 호환) |
| `src/generate_tc_from_spec.py` | 클라이언트를 `UsageTracker`로 감싸고 결과 JSON에 `usage` 키 추가(기존 키 유지), 실행 끝에 사용량 한 줄 출력 |
| `tests/fakes.py` (신규) | `ReplayClient`: 단계 이름별로 미리 적은 응답을 돌려줌(네트워크 없음), 오류 주입 가능 |
| `tests/test_llm_usage.py` (신규, 9개) | 단계 중첩, 생각 토큰 = 출력 단가, 캐시 단가, 실패 호출, 날짜별 단가(2027 2배), 단가 없는 모델 |
| `tests/test_replay_pipeline.py` (신규, 3개) | 합성 기획서 1개로 `process_spec` 전체 재생: TC·REQ·CLARIFY·커버리지, 추론 REQ만 근거인 TC 강등, 모든 호출에 단계 이름 |
| `.github/workflows/test.yml` (신규) | push(main)·PR마다 `pytest`. 시크릿 불필요 |

- 데모 기획서(`specs/demo`, 미공개)를 테스트 픽스처에 쓰지 않음 — 커밋하면 사실상 공개가 되므로 작은 합성 기획서를 씀.
- `generate_tc.py`·`watch_sheet.py`(Jira·시트 흐름)는 아직 사용량을 기록하지 않음 — 측정 경로(`generate_tc_from_spec`)부터.

## 측정 중 알게 된 것 (코드 변경 없음)
- 12-10 측정에서 생각 토큰이 거의 **보완(augment) 단계에서만** 나왔다(10회 평균 1,641개, 나머지 단계 0~4개). 다른 단계는 `reasoning_effort="low"`를 넘기는데 `augment_ticket_spec`만 안 넘기기 때문으로 보임. 생각 설정은 임의로 바꾸지 않기로 했으므로 그대로 둠 — 바꿀지는 품질 비교 후 결정.

## 검증
- `python -m pytest -q` 91 passed (기존 79 + 12). 재생 테스트 3개는 단계 이름을 붙이기 전 `tc_core.py`·`llm_condition_planner.py`로 되돌려 돌리면 3개 모두 실패함을 확인(단계가 "unknown"이라 재생 응답을 못 찾음).
- 실제 LLM 호출로는 아직 확인 안 함 — 다음 10개 측정 때 `usage` 값과 12-10 외부 스크립트 측정값의 형식을 대조.

## 남은 일
- Phase 1a: 기획서 원문의 예외 케이스 목록 추출 + 원문 기준 커버리지 지표.
- CI 첫 실행 결과 확인(push 후).
