# AGENTS.md — AutoTC 작업 지침 (Codex · Claude Code 공통)

이 파일이 **두 AI 개발 도구의 공통 규칙 원본**이다. `CLAUDE.md`는 이 파일을 그대로 불러오고(`@AGENTS.md`), 도구별 차이만 덧붙인다.
규칙을 바꿀 때는 이 파일만 고친다. 같은 규칙을 CLAUDE.md에 따로 복사하지 않는다(두 벌이 되면 어긋난다).

함께 읽을 문서:

| 문서 | 내용 |
|---|---|
| `ARCHITECTURE.md` | 구조, 데이터 흐름, 기술 스택, 결과 JSON 형태 |
| `DEVELOPMENT_STATUS.md` | 구현된 것 / 안 된 것, 알려진 버그, 기술 부채, 최근 수정 |
| `TODO.md` | 다음 작업과 우선순위 |
| `TEST_GUIDE.md` | 테스트 실행 방법, 통과 기준 |
| `README.md` | 외부 공개용 소개(측정 결과 중심) |

---

## 1. 이 프로젝트가 무엇인가

- 기획서·Jira 티켓을 Groq LLM(`openai/gpt-oss-120b`)에 넣어 매뉴얼 TC 초안을 만드는 Python CLI 도구 모음.
- **지금 이 레포의 핵심은 생성기가 아니라 측정이다.** 데모 기획서 10개로 TC 215개를 만들어 판정한 기준선
  (그대로 사용 18% / 삭제 49% / 기획 공백 감지 2/21)이 있고, 결함 패턴을 하나씩 고친 뒤 **같은 10개로 다시 측정해 전후를 비교**하는 단계다.
- 따라서 변경의 가치는 "기능이 늘었나"가 아니라 "기준선 대비 측정값이 나아졌나"로 판단한다.

## 2. 절대 규칙

1. **사실만 기록한다.** 실행·측정하지 않은 결과를 문서·커밋 메시지·README에 쓰지 않는다. 구현 안 된 기능을 "완료"로 적지 않는다.
   시간 단축률, 정확도 같은 수치는 레포 안에 근거(측정 기록)가 있을 때만 쓴다.
2. **비밀값을 다루지 않는다.** `.env`, `credentials.json`은 읽지도, 출력하지도, 커밋하지도 않는다(둘 다 `.gitignore` 대상).
   문서에는 환경변수 **이름**만 쓴다. 로그·예제에 토큰, 스프레드시트 ID, 이메일을 붙여 넣지 않는다.
3. **기준선 측정 데이터를 덮어쓰지 않는다.** `reports/`(gitignore)의 `tc_SPEC-*_20261120_*.json`, `tc_SPEC-*_20261126_*.json`,
   `reports/demo_eval/` 아래 채점 파일은 비교 기준이다. 재측정 결과는 새 타임스탬프 파일로 저장된다(코드가 자동으로 그렇게 함).
4. **`specs/demo/`(데모 기획서·정답지)는 수정하지 않는다.** 기획서가 바뀌면 전후 비교가 무의미해진다. 아직 커밋되지 않은 폴더이며, 공개 여부는 사용자가 정한다.
5. **LLM 출력을 믿지 않는 구조를 유지한다.** 규칙 기반 이중 체크(Quality Gate 강등, NEEDS_CLARIFICATION 강제, dedupe 표시)를 약하게 만드는 변경은 하지 않는다.
   중복 TC는 물리 삭제하지 않고 `dedupe_status`로 표시만 한다(2026-09-09 결정, 경계값 TC가 함께 지워지던 문제 때문).
6. **Groq 호출은 비용·한도가 있다.** 무료 플랜 일일 토큰 한도(TPD)에 걸리면 그날은 더 못 돌린다. 기획서 1개 처리에 약 5분.
   LLM을 실제로 호출하는 실행(`generate_tc*.py`, `watch_sheet.py` 등)은 사용자가 요청했을 때만 한다. 단위 테스트는 LLM을 호출하지 않는다.
7. **git**: `main`에 직접 커밋하지 않는다. 기능/수정마다 브랜치를 만든다(예: `fix/...`, `docs/...`). 커밋·push·병합은 사용자가 요청할 때만 한다.
   커밋 메시지는 기존 형식을 따른다: `feat: ...`, `fix: ...`, `docs: ...`, `refactor: ...` + 한국어 설명.

## 3. 코딩 규칙 (현재 코드가 따르는 방식)

- **언어**: Python 3.11+ (로컬 3.13.3, CI 3.11). 타입 힌트는 `str | None` 형식을 쓴다.
- **import 방식**: `src/` 안의 모듈은 `from tc_core import ...`처럼 **src/ 기준 bare import**를 쓴다(`python src/xxx.py`로 직접 실행하는 전제).
  `tests/conftest.py`가 `src/`를 `sys.path`에 넣는다. 예외: `generate_tc_from_spec.py`, `slack_app.py`, `app.py`는 `src.` 접두 import를 섞어 쓴다 — 새 코드는 bare import를 따른다.
- **데이터 구조**: dataclass 대신 **plain dict**를 쓴다(`schemas.py`의 `make_*` 팩토리 참고). 결과는 그대로 `json.dump` 된다.
- **TC 필드명**: 한국어 키(`테스트시나리오`, `기대결과`, `사전조건`, `테스트단계`, `테스트유형` …)와 영어 키(`requirement_refs`, `quality_status` …)가 섞여 있다. 기존 키 이름을 바꾸지 않는다(엑셀·시트 출력과 테스트가 이 이름에 의존).
- **TC 문장 규칙**: 기대결과는 `"1. ...됨"` **한 줄**(기대결과 1개 = TC 1개). 사전조건·테스트단계는 `"1. ..."` 번호 매김, `~함/~됨` 체.
- **공통 로직 위치**: TC 생성·정제·Quality Gate는 `src/tc_core.py`에만 둔다. `generate_tc.py`와 `watch_sheet.py`에 복사하지 않는다(과거 3차례 drift 발생 후 2026-08-25 통합).
- **stdout UTF-8**: 진입점에서 `sys.stdout`을 UTF-8 `TextIOWrapper`로 감싼다. **이미 utf-8이면 다시 감싸지 않는다**(두 번 감싸면 "I/O operation on closed file"). 기존 가드(`if sys.stdout.encoding ... != "utf-8"`)를 따른다.
- **Groq 오류 처리**: 일일 한도(`per day`/`tpd`/`tokens_per_day`)는 `DailyTokenLimitError`로 즉시 중단, 분당 한도(429)는 `utils.rate_limit_wait_seconds()`로 대기 후 최대 3회 재시도. 새 LLM 호출도 이 패턴을 따른다.
- **LLM 부가 단계의 실패**: `llm_condition_planner.py`처럼 부가 단계는 실패 시 규칙 기반 결과로 조용히 폴백하고 전체 처리를 깨뜨리지 않는다.
- **주석**: "왜 이렇게 했는지"(겪은 버그, 날짜)를 남기는 기존 스타일을 유지한다.

## 4. 변경 기록 규칙

- 코드나 동작이 바뀌는 변경마다 `docs/changes/YYYY-MM-DD_<주제>.md`를 하나 쓴다. 형식: **왜 / 무엇을 바꿨나 / 검증 / 남은 일**.
  예시: `docs/changes/2026-12-02_readme-measured-results.md` (main), `docs/changes/2026-11-27_sanitizer_keep_symbols.md` (`fix/sanitizer-keep-symbols` 브랜치).
- 변경 후 `DEVELOPMENT_STATUS.md`의 "최근 수정 사항"과 `TODO.md`를 함께 갱신한다.
- 측정 결과가 바뀌면 `docs/eval/tc-quality-baseline.md`와 README 측정 표를 갱신한다. 이때 기준선 숫자는 지우지 말고 전후를 나란히 둔다.

## 5. 작업 전 확인 순서

1. `git status -sb`, `git branch -a` — 지금 어느 브랜치인지, 미커밋 파일이 무엇인지 확인(`specs/`는 원래 미커밋).
2. `DEVELOPMENT_STATUS.md` → `TODO.md`에서 현재 우선순위 확인.
3. `python -m pytest -q` 로 시작 상태가 초록인지 확인(`TEST_GUIDE.md`).
4. 수정 → 테스트 추가/갱신 → `python -m pytest -q` → 변경 기록 작성.

## 6. 완료 기준 (Definition of Done)

- `python -m pytest -q` 전부 통과. 기존 테스트를 지우거나 기대값을 바꿔서 통과시키지 않는다(바꿔야 한다면 이유를 변경 기록에 남긴다).
- 버그 수정은 **수정 전 코드에서 실패하는 테스트**를 먼저 만들고, 수정 후 통과를 확인한다(정제 레이어 수정 때 17개 중 12개가 구 코드에서 실패함을 확인한 방식).
- LLM 출력 품질에 관한 수정은 단위 테스트만으로 "개선됨"이라고 하지 않는다. 같은 데모 기획서 10개 재측정 + 채점 전에는 "측정 전"으로 기록한다.
- 변경 기록(`docs/changes/`)과 상태 문서가 갱신돼 있다.
