# ARCHITECTURE.md — AutoTC 구조와 기술 스택

기준: `main` 브랜치 커밋 `6ef4ceb` (2026-12-05 소스 확인). `fix/sanitizer-keep-symbols` 브랜치의 변경은 반영하지 않았다(미병합, `DEVELOPMENT_STATUS.md` 참고).

## 1. 기술 스택

| 항목 | 사용 기술 | 비고 |
|---|---|---|
| 언어 | Python | 로컬 3.13.3, GitHub Actions 3.11 |
| LLM | Groq API, 모델 `openai/gpt-oss-120b` | 모델명이 각 파일에 하드코딩됨(`llm_condition_planner.py`만 `MODEL` 상수) |
| 이슈 관리 | Jira REST API (`jira` 패키지) | |
| 문서 | Confluence REST API (`requests`) | 기획서 읽기, 테스트계획서·회의록·결과보고서·주간보고 게시 |
| 결과 저장 | 로컬 JSON + 엑셀(`openpyxl`), Google Sheets(`gspread`, 서비스 계정) | |
| 알림/커맨드 | Slack Incoming Webhook, Slack 슬래시 커맨드(Flask + `slack-bolt`) | |
| 기타 연동 | Notion API(티켓 설명의 링크 fetch), `gh` CLI(주간보고 CI 이력), `git diff`(회귀 영향 분석) | |
| 테스트 | `pytest` | LLM 호출 없는 단위 테스트만 |
| CI | GitHub Actions `.github/workflows/watch.yml` | 10분 주기 `watch_sheet.py` 실행. **테스트 실행 잡은 없음** |

의존성: `requirements.txt` (flask, groq, jira, requests, python-dotenv, openpyxl, gspread, google-auth, pyngrok, slack-bolt, slack-sdk, pytest). 버전 고정 없음.

## 2. 디렉터리 구조

```
AutoTC/
├── src/                         # 모든 기능 모듈 (각 파일이 곧 CLI 진입점)
│   ├── tc_core.py               # [핵심] TC 생성 공통 로직: Jira 조회, Groq 3단계 호출, 텍스트 정제, Quality Gate, dedupe
│   ├── generate_tc.py           # [진입점] Jira 티켓(키/URL/엑셀/구글시트) → TC, 엑셀·시트 저장 함수 보유
│   ├── generate_tc_from_spec.py # [진입점] 기획서(로컬 파일/Confluence) → TC. 데모 측정에 쓰는 경로
│   ├── watch_sheet.py           # [진입점] 구글 시트 폴링 → TC 생성 (+ 기획서 QA Review 게이트)
│   ├── traceability.py          # Requirement → TestCondition → TestCase 연결, Coverage 계산
│   ├── condition_planner.py     # 조건 설계 v1 (규칙 기반: 숫자 범위 → 경계값 조건 4개)
│   ├── llm_condition_planner.py # 조건 설계 LLM 보강 (자유서술 요구사항 분할 + TC 매핑, 실패 시 v1 폴백)
│   ├── schemas.py               # Requirement/TestCondition dict 팩토리, 상태값 상수
│   ├── utils.py                 # rate_limit_wait_seconds, sanitize
│   ├── release_report.py        # Playwright JSON → Go/Caution/No-Go 판단 → Slack
│   ├── generate_bug_report.py   # Playwright 실패 → 버그 리포트 초안 → (선택) Jira
│   ├── analyze_regression_impact.py # git diff + 기존 TC JSON → 영향받는 TC 추천
│   ├── generate_spec.py         # Jira 티켓 → 기획서 초안
│   ├── generate_context.py      # 서비스 컨텍스트(contexts/*.md) 초안 생성
│   ├── generate_test_plan.py    # 티켓 묶음 → Confluence 테스트 계획서
│   ├── generate_result_report.py# 티켓 + Playwright 결과 → Confluence 결과보고서 (LLM 미사용)
│   ├── generate_minutes.py      # 회의록(메모 정리 또는 아젠다 초안) → Confluence
│   ├── generate_weekly_report.py# Jira + gh CI 이력 → 주간 QA 보고 → Confluence
│   ├── create_ticket.py         # 자연어 → Jira 티켓 1개
│   ├── generate_tickets_from_spec.py # 기획서 → 에픽 + 하위 티켓
│   └── slack_app.py             # Slack Bolt 커맨드 /tc, /review, /spec-review
├── app.py                       # Flask 서버: /slack/testplan, /slack/ticket, /slack/minutes, /slack/spec-to-tickets + Bolt(/slack/events)
├── tests/                       # pytest (conftest.py가 src/를 sys.path에 추가)
├── contexts/                    # 서비스 도메인 컨텍스트 (eolma, kream, kurly, kurly_signup_spec, mkqa_36/37/42_spec)
├── docs/
│   ├── changes/                 # 변경 기록 (왜/무엇/검증/남은 일)
│   ├── eval/tc-quality-baseline.md  # 측정 기준선 공개용 요약
│   ├── slack_integration.md
│   └── 작업일지_*.md
├── specs/demo/                  # [미커밋] 데모 기획서 10개 + _ANSWER_KEY.md(정답지) + Confluence 업로드 스크립트
├── reports/                     # [gitignore] 생성 결과 JSON/xlsx, demo_eval/(채점), demo_eval_logs/
├── .github/workflows/watch.yml
├── .env.example                 # 환경변수 이름 예시 (일부 누락, 아래 표 참고)
├── sprint_mkqa.xlsx, tickets_batch.xlsx  # 입력 예시 엑셀
├── README.md                    # 외부 공개용
└── AGENTS.md / CLAUDE.md / ARCHITECTURE.md / DEVELOPMENT_STATUS.md / TODO.md / TEST_GUIDE.md
```

## 3. 핵심 파이프라인: TC 생성

세 진입점(`generate_tc.py`, `generate_tc_from_spec.py`, `watch_sheet.py`)이 모두 `tc_core.py`를 공유하고, 입력을 `issue` dict(`key`, `summary`, `status`, `description`, `issue_type`)로 만든 뒤 같은 흐름을 탄다.

```
입력
 ├ Jira 티켓 → tc_core.fetch_issue()
 ├ 기획서 파일/Confluence → generate_tc_from_spec.build_pseudo_issue()  (issue_type="에픽")
 └ 구글 시트 '티켓 입력' 탭 → watch_sheet (Jira 키 또는 Confluence 기획서 URL)
        │
[1] augment_ticket_spec()          Groq: 원문 → 요구사항 추론 텍스트 (REQ-N 번호 + "확인이 필요한 질문")
        │  → _sanitize_text() 적용                                     ← 정제 버그 위치 (DEVELOPMENT_STATUS 참고)
[2] analyze_spec_for_plan()        Groq: 유형별 TC 개수 결정 {"기능":n, "예외처리":n, "경계값":n, "회귀":n, "보안":n, "UI/UX":n, "상태전이":n}
        │                          실패 시 고정 fallback 값 사용
[3] _call_tc_api() × 유형 수       Groq: 유형별로 따로 TC JSON 배열 생성 (max_tokens 8000, reasoning_effort low)
        │                          입력 = augmented_spec + 서비스 컨텍스트  (※ 원문 기획서는 이 단계에 들어가지 않음)
        │  → sanitize_tc()          텍스트 정제 + tc_id 재부여 + Quality Gate 필드 정규화/규칙 기반 강등
[4] filter_tc_list()               테스트시나리오·기대결과 없는 TC 제거
[5] dedupe_tc_list()               시나리오+기대결과 유사도 ≥ 0.82 → POSSIBLE_DUPLICATE 표시 (삭제 안 함)
[6] 추적성
     parse_requirements() → build_conditions()(condition_planner v1)
     → plan_conditions_with_llm()  Groq 최대 2회 (조건 분할 + TC 매핑), 실패 시 v1 폴백
     → link_test_cases() → compute_coverage_report()
        │
저장: reports/tc_<key>_<YYYYMMDD_HHMMSS>.json + .xlsx  (watch_sheet는 구글 시트 탭)
```

**기획서 1개당 Groq 호출 수**: 1(요구사항) + 1(플랜) + 유형 수(최대 7) + 0~2(조건 설계) ≈ 최대 11회.

### watch_sheet.py 전용 동작

- '티켓 입력' 탭 A열(키/URL), B열(기획서 제목, 선택), C열(상태), D열(처리 시각).
- C열이 `TC 생성`(1차) 또는 `QA 확인`(2차)인 행만 처리. 빈 행은 작성 중으로 보고 건너뜀.
- 기획서 URL 행은 먼저 `run_qa_analysis()`로 정책 불명확성을 분석 → 질문이 있으면 `"{제목} QA Review"` 탭에 질문을 남기고 TC 생성을 보류(`QA 확인 필요 (N건)`).
  사람이 답변 후 상태를 `QA 확인`으로 바꾸면 원문 + 확정 답변 블록(`[QA 검토에서 확정된 추가 정책]`)을 합쳐 생성.
- 결과는 티켓/기획서 제목 이름의 시트 탭에 저장, 상태 `생성 완료`, Slack 알림.
- 구 3열 스키마 시트를 만나면 B열을 끼워 넣는 1회성 마이그레이션 수행.

### 경로별 차이 (일관되지 않은 부분)

| 단계 | generate_tc.py | generate_tc_from_spec.py | watch_sheet.py | slack_app.py `/tc` |
|---|---|---|---|---|
| filter | O | O | O | O |
| dedupe | O | O | O | **X** |
| 최종 tc_id 재번호 | X | X | O | X |
| 추적성/Coverage | O | O | O | **X** |
| JSON 저장 | O | O | X(시트) | **X**(xlsx만) |
| 시트 ID 환경변수 | 인자로 받음 | `SPREADSHEET_ID`(`--sheet`) | `SPREADSHEET_ID` | **`GOOGLE_SHEET_ID`** |

## 4. 결과 JSON 형태 (`generate_tc.py`, `generate_tc_from_spec.py`)

파일 하나에 결과 배열. 항목 하나:

```
{
  "key", "summary", "status",
  "augmented_spec": str,          # [1]단계 결과 (정제 후)
  "test_cases": [TC, ...],
  "requirements": [...],          # schemas.make_requirement
  "conditions": [...],            # schemas.make_test_condition (+ coverage status)
  "coverage_report": {"total_conditions", "by_status": {...}, "invalid_references": [...]},
  "url": str                      # generate_tc_from_spec만, 로컬 파일이면 ""
}
```

TC 필드:
- 내용: `tc_id`(TC_001 형식), `대분류`, `소분류`, `테스트유형`, `우선순위`, `위험도`, `자동화가능여부`, `테스트시나리오`, `사전조건`, `테스트단계`, `기대결과`
- Quality Gate: `source_type`, `requirement_refs`, `requirement_status`(OK/NEEDS_CLARIFICATION), `execution_type`(7종), `required_tools`, `execution_note`, `test_design_technique`(6종), `quality_status`(PASS/REVIEW/REJECT), `quality_reason`
- dedupe: `dedupe_status`(UNIQUE/POSSIBLE_DUPLICATE), `duplicate_of`
- 추적성: `link_test_cases()`가 `condition_id`, `invalid_requirement_refs`를 추가

허용값 상수: `tc_core.EXECUTION_TYPES`, `TEST_DESIGN_TECHNIQUES`, `QUALITY_STATUSES`, `schemas.CONDITION_STATUSES`, `CONDITION_PLANNING_STATUSES`, `SOURCE_TYPES`.

## 5. 규칙 기반 이중 체크 (LLM 자기평가를 믿지 않는 부분)

`tc_core.sanitize_tc()`:
- `requirement_refs`가 비면 → `requirement_status=NEEDS_CLARIFICATION` 강제
- NEEDS_CLARIFICATION인데 PASS → REVIEW 강등
- 기대결과가 "정상적으로/올바르게 …됨" 같은 추상 표현뿐인데 PASS → REVIEW 강등
- 기대결과가 2줄 이상인데 PASS → REVIEW 강등
- 스키마 밖 값은 안전한 기본값(MANUAL, requirement_based, REVIEW)으로 보정

`llm_condition_planner`:
- 숫자 범위로 규칙이 이미 분할한 조건(STRUCTURED)과 NEEDS_CLARIFICATION 요구사항은 LLM이 건드리지 않음
- TC 매핑은 그 TC의 `requirement_refs`와 맞는지 검증 후에만 반영

## 6. 텍스트 정제 (`tc_core._sanitize_text`)

순서: 한자 오타 교정(`_TEXT_FIXES`) → 허용 문자 외 삭제(`_FOREIGN_SCRIPT_PATTERN`) → 한글에 붙은 영단어 제거(`_fix_dangling_latin`) → `~한다`체를 `~함`체로(`_normalize_step_ending`).

main의 `_FOREIGN_SCRIPT_PATTERN`은 **허용 목록 방식**(ASCII 출력 문자, 한글, `₩`, 공백류만 허용)이라 `− ℃ ÷ · ± → ㎍` 이모지 등이 지워진다. 알려진 버그다(`DEVELOPMENT_STATUS.md`).

## 7. 환경변수 (이름만, 값은 `.env`)

| 이름 | 쓰는 곳 | `.env.example`에 있음 |
|---|---|---|
| `LLM_PROVIDER` | LLM 제공자 선택 `groq`(기본)/`gemini` (`src/llm.py`) | X |
| `GROQ_API_KEY` | LLM 호출 (`LLM_PROVIDER=groq`) | groq일 때 O |
| `GEMINI_API_KEY` | LLM 호출 (`LLM_PROVIDER=gemini`) | gemini일 때 O |
| `GEMINI_MODEL` | Gemini 모델명, 기본 `gemini-3.8-flash` | X |
| `JIRA_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` | Jira, Confluence(같은 계정·`{JIRA_URL}/wiki`) | O |
| `JIRA_PROJECT_KEY` | 티켓 생성·주간보고 (기본 `MKQA`) | O |
| `SPREADSHEET_ID` | watch_sheet, generate_tc_from_spec `--sheet` | O |
| `GOOGLE_CREDENTIALS_PATH` / `GOOGLE_CREDENTIALS_JSON` | gspread 서비스 계정(로컬 파일 / CI) | O |
| `SLACK_WEBHOOK_URL` | 알림 | O |
| `NOTION_API_KEY` | watch_sheet Notion 링크 fetch | O |
| `CONTEXT_NAME` | watch_sheet 기본 컨텍스트 | O |
| `CONFLUENCE_SPACE_KEY` | Confluence 게시/검색 (기본 `QATEST`) | **X** |
| `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET` | slack_app / app.py | **X** |
| `GOOGLE_SHEET_ID` | slack_app `/tc` 시트 저장 | **X** |
| `PLAYWRIGHT_REPORT_URL` | release_report Slack 링크 | **X** |
| `PORT` | app.py(기본 5000), slack_app 단독(기본 3000) | **X** |

## 8. CI

`.github/workflows/watch.yml`: cron `*/10 * * * *` + 수동 실행. Python 3.11, `pip install -r requirements.txt`, `python src/watch_sheet.py`. 시크릿은 7절의 이름으로 주입.
처리할 행이 없으면 Groq를 호출하지 않고 끝난다. **pytest를 실행하는 워크플로는 없다.**

외부 연동: PlaywrightQA 레포의 Actions가 이 레포를 체크아웃해 `release_report.py`를 호출한다(README 기재, 이번에 PlaywrightQA 쪽은 확인하지 않음).
