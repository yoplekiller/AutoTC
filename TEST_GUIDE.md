# TEST_GUIDE.md — 테스트 실행과 검증 기준

AutoTC의 검증은 두 층이다.

1. **단위 테스트 (pytest)** — 코드 규칙이 맞는지. LLM·외부 서비스를 호출하지 않는다. 언제든 돌린다.
2. **품질 측정 (데모 기획서 10개 재생성 + 채점)** — LLM 출력이 나아졌는지. Groq 토큰을 쓰고 오래 걸린다. 사용자가 요청할 때만 한다.

단위 테스트 통과는 "출력 품질이 좋아졌다"는 뜻이 아니다. 품질 개선은 2번으로만 주장한다.

---

## 1. 단위 테스트

### 준비

```bash
pip install -r requirements.txt   # pytest 포함
```

`.env`가 없어도 된다. 테스트는 Groq/Jira/시트를 호출하지 않는다(`llm_condition_planner` 테스트는 가짜 클라이언트를 쓴다).
단, 테스트가 import하는 모듈이 `groq`, `jira`, `dotenv` 패키지를 import하므로 패키지 설치는 필요하다.

### 실행 (레포 루트에서)

```bash
python -m pytest -q                       # 전체
python -m pytest -q tests/test_traceability.py
python -m pytest -q -k dedupe             # 이름으로 골라서
```

`tests/conftest.py`가 `src/`를 `sys.path`에 넣으므로 테스트 안에서 `from tc_core import ...`처럼 bare import를 쓴다.

### 현재 상태 (2026-12-05, main `6ef4ceb`, Python 3.13.3)

```
26 passed
```

| 파일 | 개수 | 검사 대상 |
|---|---|---|
| `test_condition_planner.py` | 5 | 숫자 범위 패턴 파싱, 경계값 4조건 분할, 자유서술·NEEDS_CLARIFICATION은 분할 안 함 |
| `test_dedupe.py` | 2 | 유사한 경계값 TC가 둘 다 보존(삭제 아님), 다른 TC는 UNIQUE |
| `test_llm_condition_planner.py` | 7 | LLM 분할 대상 선별, 실패·잘못된 응답 시 v1 폴백, 매핑 검증 |
| `test_traceability.py` | 12 | REQ 파싱, 조건 생성, Coverage 상태(MISSING_TC/INVALID_REFERENCE/REJECT 미포함 등), TC 0건 = 미완료 |

`fix/sanitizer-keep-symbols` 브랜치에는 `tests/test_sanitizer.py` 17개가 더 있다(브랜치 기록상 43 passed). 이 브랜치를 병합하면 기준이 43개가 된다.

**테스트가 없는 영역**: `sanitize_tc`의 Quality Gate 강등 규칙(main), Groq 호출·재시도, 엑셀/시트 저장, watch_sheet 상태 전이, Slack/Confluence/Jira 연동 도구 전부.

### 통과 기준

- 전부 통과. skip·xfail로 넘기지 않는다.
- 기존 테스트의 기대값을 바꿔서 통과시키지 않는다. 바꿔야 하면 이유를 `docs/changes/`에 적는다.
- **버그 수정**: 수정 전 코드에서 실패하는 테스트를 먼저 추가 → 실패 확인 → 수정 → 통과. 변경 기록에 "구 코드에서 N개 실패"를 남긴다.
- 정제(`_sanitize_text`) 관련 변경은 두 방향을 같이 검사한다: **막아야 할 것**(한자·가나 등 혼입)과 **지켜야 할 것**(`− ℃ ÷ · ± → ㎍`, 이모지, 숫자 부호).
- LLM을 부르는 함수를 테스트할 때는 가짜 클라이언트를 쓴다(`test_llm_condition_planner.py`의 방식). 실제 API를 부르는 테스트를 추가하지 않는다.

---

## 2. 품질 측정 (재측정 · 전후 비교)

**사용자가 요청했을 때만 실행한다.** Groq 무료 플랜 일일 토큰 한도 때문에 하루 5개 안팎, 기획서 1개당 약 5분.

### 입력과 기준선

| 무엇 | 위치 | 비고 |
|---|---|---|
| 데모 기획서 10개 | `specs/demo/SPEC-*.md` | 미커밋. **수정 금지** |
| 정답지 (경계값·기획 공백 목록) | `specs/demo/_ANSWER_KEY.md` | 미커밋. 수정 금지 |
| 기준선 결과 | `reports/tc_SPEC-*_20261120_*.json`, `reports/tc_SPEC-*_20261126_*.json` | gitignore. 덮어쓰지 않음 |
| 채점 기록 | `reports/demo_eval/grading_notes.md`, `case_01_sanitizer.md`, `dump.py` | gitignore |
| 공개용 요약 | `docs/eval/tc-quality-baseline.md` | 커밋됨 |

### 실행

```bash
# 기획서 1개 (서비스 컨텍스트 없이 — 기준선과 같은 조건)
python src/generate_tc_from_spec.py --spec-file "specs/demo/SPEC-OMIP-03_챙길것_외출환경정보.md" --key SPEC-OMIP-03
```

- `--key`는 기준선과 같은 `SPEC-<앱>-<번호>`로 준다. 결과는 `reports/tc_<key>_<타임스탬프>.json/.xlsx`로 새로 저장된다.
- 기준선은 `--context`, `--sheet` 없이 만들었다. 비교하려면 같은 조건으로 돌린다.
- `[일일 한도 초과]`가 나오면 그 기획서는 실패로 보고 다음 날 다시 돌린다(부분 결과를 채점에 쓰지 않는다).

### 채점 기준 (기준선과 동일하게)

TC 하나마다 판정:
- **사용**: 그대로 실행 가능하고 기대결과가 기획서와 일치
- **수정**: 의도는 맞지만 기대결과·사전조건·문구를 고쳐야 함
- **삭제**: 기획서와 반대, 기획서에 없는 기능·인프라, 중복, 도달 불가

기획서마다 추가로:
- **경계값**: 정답지 경계값 중 TC로 잡힌 개수
- **공백**: 정답지 기획 공백 중 질문(확인 필요)으로 잡힌 개수. 기대결과로 지어낸 것은 잡은 것으로 세지 않는다.

### 결과 기록

- 기준선 표 옆에 "수정 후" 열을 추가한다. 기준선 숫자는 지우지 않는다.
- 어떤 패턴을 고친 측정인지(브랜치·커밋)를 표에 함께 적는다.
- 채점자가 Claude면 "Claude 채점 기준"이라고 표시한다(사람 검증 전).
- 갱신 대상: `reports/demo_eval/grading_notes.md` → `docs/eval/tc-quality-baseline.md` → README 측정 표 → `DEVELOPMENT_STATUS.md`.

---

## 3. 외부 연동 수동 확인 (필요할 때만)

Jira/Confluence/시트/Slack을 쓰는 도구는 자동 테스트가 없다. 확인이 필요하면 사용자에게 먼저 묻고, 가능한 곳은 `--dry-run`을 쓴다
(`generate_test_plan.py`, `generate_minutes.py`, `generate_result_report.py`, `generate_weekly_report.py`, `generate_tickets_from_spec.py`, `generate_bug_report.py`, `analyze_regression_impact.py`가 지원).
실제 Jira 티켓·Confluence 페이지를 만드는 실행은 되돌리기 어려우므로 사용자 승인 없이 하지 않는다.
