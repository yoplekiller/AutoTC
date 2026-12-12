# DEVELOPMENT_STATUS.md — 구현 상태

기준: 2026-12-05, `main` = `6ef4ceb`. 아래 "확인 수준"은 **이 문서를 쓸 때 실제로 확인한 범위**다.

- **테스트됨**: `python -m pytest -q`에 해당 테스트가 있고 통과함 (2026-12-05 실행: 26 passed)
- **실행 기록 있음**: `reports/`에 결과 파일이나 측정 기록이 있음 (이번에 다시 실행하지는 않음)
- **코드만 확인**: 코드는 있으나 이번에 실행·검증하지 않음. 외부 서비스(Jira/Confluence/Slack/시트) 설정이 맞는지도 확인 안 함

## 1. 구현된 기능

### TC 생성 (핵심)

| 기능 | 파일 | 확인 수준 |
|---|---|---|
| 기획서(로컬 .md/.txt) → TC JSON/xlsx | `generate_tc_from_spec.py --spec-file` | 실행 기록 있음 (데모 기획서 10개, 2026-11-20/26) |
| 기획서(Confluence URL/제목) → TC | `generate_tc_from_spec.py --confluence-*` | 코드만 확인 |
| 결과를 구글 시트에도 저장 (옵트인) | `generate_tc_from_spec.py --sheet` | 코드만 확인 |
| Jira 티켓(키/URL/엑셀/구글시트 목록) → TC | `generate_tc.py` | 실행 기록 있음 (MKQA-1/37/39/40/41/42, 2026-04~09) |
| 구글 시트 폴링 → TC, 기획서 QA Review 게이트 | `watch_sheet.py`, `watch.yml` | 코드만 확인 (CI 스케줄 존재) |
| 요구사항 추론 → 유형별 개수 플랜 → 유형별 생성 3단계 | `tc_core.py` | 실행 기록 있음 |
| Quality Gate 필드 + 규칙 기반 강등 | `tc_core.sanitize_tc` | 코드만 확인 (main에는 전용 테스트 없음) |
| 중복 후보 표시(삭제 안 함) | `tc_core.dedupe_tc_list` | 테스트됨 (`test_dedupe.py`) |
| Requirement → Condition → TC 추적성, Coverage | `traceability.py`, `schemas.py` | 테스트됨 (`test_traceability.py`) |
| 조건 설계 v1 (숫자 범위 → 경계값 4개) | `condition_planner.py` | 테스트됨 (`test_condition_planner.py`) |
| 조건 설계 LLM 보강 + 실패 시 v1 폴백 | `llm_condition_planner.py` | 테스트됨 (가짜 Groq 클라이언트로, `test_llm_condition_planner.py`) |
| Groq 일일/분당 한도 처리 | `tc_core.py`, `utils.py` | 코드만 확인 (일일 한도 중단은 2026-11-20 측정 중 실제로 발생) |
| 서비스 컨텍스트 주입 `--context` | `contexts/*.md` | 코드만 확인 |

### TC 생성 외 도구 (전부 코드만 확인)

`release_report.py`(Playwright → 릴리즈 판단 → Slack), `generate_bug_report.py`, `analyze_regression_impact.py`, `generate_spec.py`, `generate_context.py`, `generate_test_plan.py`, `generate_result_report.py`, `generate_minutes.py`, `generate_weekly_report.py`, `create_ticket.py`, `generate_tickets_from_spec.py`, Slack 서버(`app.py`, `slack_app.py`).
`reports/`에 `bug_reports_*.json`(2026-08-05/06), `regression_impact_*.json`(2026-08-03)이 있어 이 둘은 과거 실행 기록이 있다. 나머지는 이번에 실행 흔적을 확인하지 않았다. 이 도구들은 테스트가 없다.

### 측정

| 항목 | 상태 |
|---|---|
| 데모 기획서 10개 (`specs/demo/`, 미커밋) + 정답지 `_ANSWER_KEY.md` | 작성됨 |
| 기준선 생성 (215 TC, 코드 = 정제 버그 있는 main) | 완료. `reports/tc_SPEC-*_20261120_*`, `*_20261126_*` |
| 1차 채점 (Claude) | 완료. `reports/demo_eval/grading_notes.md`, 공개 요약 `docs/eval/tc-quality-baseline.md` |
| 결과: 사용 38(18%) / 수정 72(33%) / 삭제 105(49%), 경계값 17/35, 공백 2/21 | README·baseline 문서에 반영 |
| 사람의 재채점 검증 (기획서 1개) | **안 됨** |
| 수정 후 재측정 / 전후 비교 | 2026-12-10 정제 수정·중복 방지 수정 각각 10개 재측정(Gemini, 각 1회) — `docs/eval/tc-quality-baseline.md` |

## 2. 미완료 · 미구현

- ~~정제 레이어 수정이 main에 없음~~ → 2026-12-10 main 병합(46f123f). 결과 JSON에 `raw_llm`(정제 전 LLM 원본)도 저장된다. 단, **11월 기준선 결과에는 `raw_llm`이 없어서** 기준선의 OMIP-03 부호 반전이 "LLM이 손상된 분석을 따라간 것"인지 "출력 필터가 지운 것"인지는 여전히 구분할 수 없다.
- **측정에서 나온 LLM 결함 패턴 5개 중 손댄 것**: 패턴 4의 '쉬운 케이스 중복'(12-10, 중복 40→1), 패턴 2·3(12-10 원문 인용 요구, 1회 측정에서 0건). 남은 것: 핵심 누락(패턴 4, 예외 케이스 커버 60%), 문구 변조·뭉갬(패턴 5, 정해진 오류 문구를 "오류 문구가 노출됨"으로), 기대결과 반대(패턴 1, 이번 측정 0건이지만 1회라 판단 보류).
- **코드 검사 단계**(근거 줄번호, 원문 문구 대조, 질문 칸 분리)는 방향만 정해졌고 코드는 없다.
- `schemas.py`의 Clarification / GenerationRun / ExecutionResult 객체: "P1 이후 범위"로 남아 있음(미구현).
- `GENERATION_FAILED` 상태: 정의는 있지만 생성 파이프라인이 요구사항 단위로 실패를 넘기지 않아 실제로는 거의 쓰이지 않음(`traceability.py` 독스트링에 범위 밖으로 명시).
- `analyze_regression_impact.py`: 결과를 보여주기만 하고 TC 실행과 연결되지 않음.

## 3. 알려진 버그

| # | 버그 | 위치 | 영향 | 상태 |
|---|---|---|---|---|
| B1 | 정제 필터가 허용 목록 방식이라 `− ℃ ÷ · ± → ㎍` 이모지 삭제. "−5℃ 이하"가 "5 이하"로 부호 반전 | `tc_core.py` `_FOREIGN_SCRIPT_PATTERN` (133행) | SPEC-OMIP-03 TC_007·TC_014가 "체감 5℃"로 생성됨 → 정상 앱이 Fail | **2026-12-10 수정 병합**(재측정: 기호 손상 0건) |
| B2 | TC 생성 단계([3])에 원문 기획서가 들어가지 않고 정제된 `augmented_spec`만 들어감 | `tc_core._call_tc_api` 프롬프트 | [1]단계에서 손상·누락된 조건이 TC로 그대로 내려감(B1이 최종 TC까지 간 경로로 추정. 원본 미저장이라 확정 못 함) | 미착수 |
| B3 | `_fix_dangling_latin`이 문장 끝을 보정하면서 `"이 정상적으로 처리됨"`을 붙임 — Quality Gate가 추상 표현으로 보는 바로 그 문구 | `tc_core.py` 151행 | 관찰 불가능한 기대결과를 코드가 만들어 냄 (이 TC가 PASS면 강등되긴 함) | 미착수 |
| B4 | Slack `/tc` 경로는 dedupe·추적성·JSON 저장이 빠져 있고, 시트 ID를 `SPREADSHEET_ID`가 아닌 `GOOGLE_SHEET_ID`에서 읽음 | `slack_app.py` | CLI·시트 경로와 결과가 다름 | 미착수 |
| B5 | Slack Bolt 로딩 실패를 `except Exception: pass`로 삼킴 | `app.py` 31~44행 | 토큰·import 문제 시 `/tc` 등이 조용히 404 | 미착수 |
| B6 | 사용법 안내 문구가 존재하지 않는 `generate_tc_from_url.py`를 안내 | `generate_tc.py` main | 인자 없이 실행 시 잘못된 안내 | `codex/fix-cli-usage`에서 수정 및 회귀 테스트 추가 |
| B7 | 에픽에 고정 최소 TC 수량을 적용한다는 안내가 실제 플랜 프롬프트와 다름 | `generate_tc_from_spec.py`·`watch_sheet.py` 독스트링, README "동적 TC 플랜" | 문서와 동작 불일치 | `codex/portfolio-readme`에서 문구 수정 |

## 4. 기술 부채

- **CI에서 테스트를 안 돌린다.** `watch.yml`은 watcher 실행만 한다.
- **Groq 호출·재시도 코드 중복**: `DailyTokenLimitError`가 `tc_core`, `release_report`, `generate_bug_report`, `generate_weekly_report`, `analyze_regression_impact`에 각각 정의됨. 모델명도 파일마다 하드코딩.
- **import 방식 혼재**: 대부분 bare import(`from tc_core import`), 일부는 `src.` 접두 + 루트 경로 삽입. stdout UTF-8 래핑을 import 부작용에 기대는 곳이 있음(`generate_tc_from_spec.py`가 `watch_sheet` import로 래핑).
- **`watch_sheet.py` 1,109줄**: 시트 I/O, Notion/Confluence fetch, QA Review 게이트, 생성이 한 파일에 있음.
- **유형별 분리 생성 구조**: 유형마다 따로 호출하니 쉬운 케이스가 유형 간 중복되고 핵심 정책이 빠짐(측정 패턴 4). 프롬프트로 막으려 했지만 측정상 해결 안 됨.
- **`requirements.txt` 버전 고정 없음.**
- **측정 데이터가 레포 밖**: `reports/`는 gitignore, `specs/`는 미커밋. 다른 PC·다른 클론에서는 재측정 비교가 불가능(공개 여부는 사용자 결정 대기).
- **채점이 수작업 + Claude 판정**: 판정 기준 자동화·사람 검증이 없다.

## 5. 최근 수정 사항

| 날짜 | 내용 | 위치 |
|---|---|---|
| 2026-12-12 | 공백 질문 밀려남 줄이기(질문 개수 상한 없음 명시). 새 기획서 SEAT-01 전후 각 2회: 공백 5·3→5·4/6, 정답지 밖 정당 질문 1·2→6·3, 질문 수 5.5→9개(+64%), 불필요 경계 1 | `feat/gap-question-no-crowding`, `docs/changes/2026-12-12_gap-question-no-crowding.md` |
| 2026-12-12 | 보완 단계 공백 질문 항목별 체크리스트(빈값·상한·기본값·중복·보관·결과물). 보완 단계만 10개(1회): 공백 감지 15→20/21, 불필요 질문 0, 질문 수 41→48. 과적합 가능성 | `feat/gap-question-checklist`, `docs/changes/2026-12-11_gap-question-checklist.md` |
| 2026-12-11 | **Phase 1b 10개 측정 완료**(나머지 6개 추가, Claude 채점·1회): 사용 91%→97%, 삭제 1%→0.5%, 예외 케이스 커버 60%→93%, 경계 29→34/35, 공백 15/21 그대로, 807→1,331원. README·docs/eval 반영 | `feat/phase1-foundation`, `docs/eval/2026-12-11_source-and-cases.md` |
| 2026-12-11 | Phase 1c 측정(OMIP-02 1회, Claude 채점): 1b 대비 사용 22/0/0→23/0/1, 예외 케이스 18→17/19, 비용 147→227원 → **기본 꺼짐, `--condition-first` 옵션화**. pytest 123 | `feat/phase1-foundation` |
| 2026-12-11 | Phase 1c(측정 전): 조건 선설계 — 조건 설계를 TC 생성 앞으로 옮기고 유형별 TC 프롬프트에 조건 목록·`condition_refs` 인용 요구, 인용은 코드가 검증, 인용 없는 TC만 사후 매핑. 기획서 흐름만. OMIP-02 1차 측정에서 조건 분할 응답 잘림 버그(1b부터 있었음) 발견 → 6개씩 묶음 호출로 수정. pytest 122 | `feat/phase1-foundation`, `docs/changes/2026-12-11_condition-first-planning.md` |
| 2026-12-10 | Phase 1b 4개 측정(Claude 채점·1회, 커버 낮은 4개): 사용 87%→98%, 예외 케이스 커버 51%→93%, 코드 지표 55/59가 수작업과 케이스 단위 일치, 528원(+77%). 중복 검사·문구 대조 오탐 2건 수정. pytest 113 | `feat/phase1-foundation` |
| 2026-12-10 | Phase 1b(측정 전): TC 단계에 원문·`EXC-n` 목록 투입(B2), 보완 단계 REQ 개수 제한 해제, `spec_case_refs` 인용을 원문 문구·숫자로 검증(문구 불일치·확인 필요 케이스 → REVIEW), 결과 JSON `spec_case_coverage`. pytest 109 | `feat/phase1-foundation`, `docs/changes/2026-12-10_tc-stage-source-and-cases.md` |
| 2026-12-10 | Phase 1a: 기획서 원문 예외 케이스·범위 밖 규칙 추출(`spec_parser.py`, 결과 JSON `spec_cases`·`out_of_scope`). 규칙만으로 커버 판정은 수작업과 기획서별 2~6개 어긋나 판정 대신 1b 인용 검증에 쓰기로. pytest 99 | `feat/phase1-foundation`, `docs/changes/2026-12-10_spec-cases-extraction.md` |
| 2026-12-10 | Phase 1 기반: 호출별 시간·토큰·비용 기록(`llm_usage.py`, `config/pricing.toml`, 결과 JSON `usage`), LLM 없는 파이프라인 재생 테스트(`tests/fakes.py`), CI pytest 워크플로. TC 생성 동작 변경 없음. pytest 91 | `feat/phase1-foundation`, `docs/changes/2026-12-10_phase1-foundation.md` |
| 2026-12-10 | REQ 원문 인용 요구 + 코드 대조(`find_unverified_requirements`, `apply_req_source_check`). 10개 측정(Claude 채점·1회): 사용 73%→91%, 삭제 15%→1%, 경계 25→29/35, 공백 11→15/21, 예외 케이스 커버 60%(첫 측정), 758초·807원. 측정 중 대조기 버그 3건 발견·수정(REQ 경계, 인용 안 따옴표, `\n`) | `fix/req-source-check`, `docs/changes/2026-12-10_req-source-check.md` |
| 2026-12-10 | 중복 방지 수정 **10개 전체 재측정**(나머지 6개 추가, Claude 채점, 각 1회): 사용 52%→73%, 삭제 32%→15%, 중복 40→1, 경계값 24→25/35, 공백 11/21 동일. 남은 삭제 = 보안 창작 9·공백 지어냄 8 | `docs/dedupe-10-spec-eval` |
| 2026-12-10 | 유형 간 중복 방지(앞 유형 TC 목록을 다음 유형 프롬프트에 전달) + 사전조건 예시의 '로그인되어 있음' 제거. 기획서 4개·각 1회(Claude 채점): 사용 38%→72%, 삭제 34%→13%, 중복 20→0, 로그인 전제 17→0, 경계값·공백 감지 동일. **10개 재측정 전** | `fix/tc-dedupe-across-types`, `docs/changes/2026-12-10_tc-dedupe-across-types.md` |
| 2026-12-10 | B1 정제 레이어 수정 병합(금지 목록 방식 + `raw_llm` 저장). Gemini 10개 재측정: 기호 손상 0건, 사용 52%·삭제 32%(12-08 54%·28%, 1회 흔들림 범위). 삭제의 70%가 중복 | `docs/changes/2026-11-27_sanitizer_keep_symbols.md` |
| 2026-12-09 | 기본 LLM을 Gemini로 전환: 워크플로 `LLM_PROVIDER: gemini` + Secret `GEMINI_API_KEY`, 로컬 `.env`. 코드 기본값(`llm.py`)은 groq 유지. 시트 자동감시 워크플로는 사용자 요청으로 비활성. 근거 = 같은 날 블라인드 비교(EOLMA-01 사용 53%→73%, Claude 채점) | `docs/changes/2026-12-09_ci-llm-provider-gemini.md` |
| 2026-12-09 | 오래된 작업일지 3개(4·8월)와 내용이 같은 예시 엑셀(`sprint_mkqa.xlsx`) 삭제. 코드 변경 없음 | `chore/cleanup-old-docs` |
| 2026-12-08 | Gemini로 데모 기획서 10개 재측정(Claude 채점, 블라인드 아님): 사용 18%→54%, 삭제 49%→28%, 경계 49%→77%, 공백 10%→62%. README·`docs/eval/tc-quality-baseline.md`에 전후 표 추가 | `docs/readme-gemini-remeasure` |
| 2026-12-07 | LLM 제공자 선택 `src/llm.py` 추가 — `LLM_PROVIDER=gemini`면 Gemini(OpenAI 호환 엔드포인트), 기본은 Groq 그대로. 14개 파일의 `Groq(api_key=...)` → `get_llm_client()`. **데모 기획서 재측정 안 함** | `feat/gemini-llm` (미커밋) |
| 2026-12-05 | Jira CLI의 인자 없는 실행 시 사용법 안내 파일명 수정 (B6) | `codex/fix-cli-usage` |
| 2026-12-05 | `.env.example`에 누락된 선택 환경변수 이름 6개 추가 (P2 #12) | `codex/env-example` |
| 2026-12-05 | README 기준선 해석·TC 플랜·추적성 설명과 진입점 독스트링 정리 (B7) | `codex/portfolio-readme` |
| 2026-12-05 | AI 인수인계 문서 6개 추가 (AGENTS/CLAUDE/ARCHITECTURE/DEVELOPMENT_STATUS/TODO/TEST_GUIDE). 코드 변경 없음 | main 작업트리, 미커밋 |
| 2026-12-02 | README를 측정 결과 중심으로 재작성, 근거 없는 시간 단축 수치 삭제, `docs/eval/tc-quality-baseline.md` 추가 | main `6ef4ceb` |
| 2026-11-27 | 정제 레이어 금지 목록 방식 + 부호 보존 + `raw_llm` 저장 + 테스트 17개 | `fix/sanitizer-keep-symbols` `64bf744` (미병합) |
| 2026-11-20~27 | 데모 기획서 10개 기준선 생성(215 TC) + 1차 채점 | `reports/`(gitignore) |
| 2026-11-02 | 근거 없는 효율 수치 삭제 (사용자 커밋) | main `4698263` |
| 2026-09-28 | LLM 기반 조건 설계 (`llm_condition_planner.py`) | main `c395250` |
| 2026-09-21 | watch_sheet / generate_tc_from_spec에 추적성 연결 | main `a6201ee` |
| 2026-09-09 | 추적성 P0 + condition_planner v1, dedupe를 삭제→표시로 변경 | main `7622927` |
| 2026-08-25 | generate_tc / watch_sheet 공통 로직을 `tc_core.py`로 통합 | main `74e32f6` |
