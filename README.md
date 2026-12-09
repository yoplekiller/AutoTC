# AutoTC — AI가 만든 테스트 케이스의 품질 측정

AutoTC는 기획서와 Jira 티켓에서 매뉴얼 테스트 케이스(TC) 초안을 생성하는 Python CLI입니다. 데모 기획서 10개로 생성한 TC 215개를 검토한 결과, 38개(18%)는 그대로 사용할 수 있었고 105개(49%)는 삭제 판정을 받았습니다.
이후 모델 교체(Gemini)와 측정에서 나온 결함 2개(정제 필터 버그, 유형 간 중복)를 고친 뒤 같은 10개를 다시 측정하면 그대로 사용 **73%**, 삭제 **15%**입니다(2026-12-10, Claude 채점·1회 — [아래 표](#삭제-원인-1위중복를-고친-뒤-2026-12-10)).

- TC 생성 1회 비용(실측): Groq 약 $0.022 · Gemini 약 $0.052 / 기획서 1개 → [docs/COST.md](docs/COST.md)

## 측정 결과 (기준선, 2026-11)

내가 실제로 만든 앱 3개의 기획서 10개로 TC 215개를 생성하고, 기획서 원문과 미리 작성한 정답지(경계값·기획 공백 목록)를 기준으로 평가했습니다. TC별 사용·수정·삭제 판정과 별도로, 정답지의 경계값 및 공백을 얼마나 잡았는지 집계했습니다.

| 판정 | TC 수 | 비율 |
|---|---|---|
| 그대로 사용 | 38 | **18%** |
| 수정 후 사용 | 72 | 33% |
| 삭제 | 105 | **49%** |

| 검사 항목 | 결과 |
|---|---|
| 정답지의 경계값을 TC로 잡음 | 35개 중 17개 (49%) |
| 기획서 공백(정해지지 않은 동작)을 질문으로 잡음 | **21개 중 2개 (10%)** |

### AI가 반복해서 틀린 패턴 (위험한 순서)

1. **기대결과를 기획서와 반대로 씀** — 정상 앱이 Fail 처리됨. 예: "메뉴 0개면 정산 가능"(기획서는 불가), 기획서에 없는 `WARM` 온도 구간과 −15℃·30℃ 경계를 지어내 기대결과가 틀림
2. **기획 공백을 질문하지 않고 기대결과로 지어냄** — 공백 21개 중 2개만 질문. 질문을 하고도 TC에서 다시 지어낸 경우도 있음
3. **기획서 밖 인프라 창작** — 서버도 로그인도 없는 앱에 로그인 전제·HTTPS·IDOR·암호화 TC 생성 (10개 중 8개 기획서)
4. **핵심 정책은 빠지고 쉬운 케이스만 중복** — 캐시·요청 취소·재실행 시 상태 유지는 누락, "공백 메뉴명" 같은 케이스는 2~5번 반복 → 중복 쪽은 2026-12-10 수정(10개 기준 40건 → 1건), **핵심 누락은 그대로**
5. **문구 변조** — "~해요"→"~합니다", "바람이"→"풍속이", 기획서에 없는 오류 문구 생성

### 도구 자체의 버그도 측정에서 나옴

한자·외국어 혼입을 막으려고 넣은 정제 필터가 허용 문자 목록 방식이라 `−` `℃` `÷` `·`까지 지웠습니다. 그 결과 **"체감 −5℃"가 "5"로 부호가 뒤집혀 최종 TC까지 내려갔습니다.** 방어 장치가 새 오류를 만든 사례입니다.
→ 금지 목록 방식으로 바꾸고 회귀 테스트 17개 추가(구 코드에서 12개 실패 확인), 필터 전 원본도 저장하도록 수정한 브랜치(`fix/sanitizer-keep-symbols`)를 만들었습니다. 2026-12-10 Gemini로 10개 재측정: TC 4개 칸에서 정제 후 사라진 기호 **0건**(OMIP-02 `℃` 34개 유지, "자외선 7 · 높음", "-5.0도" 부호 유지) → main 병합. 합계(사용 52%·삭제 32%)는 12-08(54%·28%)과 1회 실행 흔들림 범위로 보이며, 이 수정의 효과는 기호 보존으로만 확인됨(Claude 채점).

### 측정의 한계

- 기획서·정답지·1차 채점을 모두 AI(Claude)와 함께 만들었습니다. "AI가 AI를 채점"하는 구조라서, 기획서 1개를 사람이 다시 채점하는 검증은 아직 남아 있습니다.
- 그래서 이 숫자는 절대적인 "AI 대체율"이 아니라, **같은 기획서로 고치기 전후를 비교하는 기준선**으로 씁니다.

상세 판정·패턴: [docs/eval/tc-quality-baseline.md](docs/eval/tc-quality-baseline.md)

### 모델만 바꿨을 때 (2026-12-08)

프롬프트·정제 레이어는 그대로 두고 LLM만 바꿔(`LLM_PROVIDER=gemini`) 같은 기획서 10개를 다시 생성·채점했습니다.

| | Groq gpt-oss-120b (11월 기준선) | Gemini gemini-3.8-flash |
|---|---|---|
| TC 수 | 215 | 170 |
| 그대로 사용 | 38 (18%) | **92 (54%)** |
| 수정 후 사용 | 72 (33%) | 31 (18%) |
| 삭제 | 105 (49%) | 47 (28%) |
| 정답지 경계값 | 17/35 (49%) | 27/35 (77%) |
| 기획 공백 감지 | 2/21 (10%) | 13/21 (62%) |

- **모델로 해결된 것**: 기대결과를 반대로 쓰는 오류(5건 이상 → 1건), 없는 온도 구간 창작, 문구 변조.
- **모델을 바꿔도 남은 것**: 핵심 정책 누락(입력 오류 6종 전부, 복장 구간 경계, 목도리·장갑 TC 0개), 서버 없는 앱에 로그인 전제 12건·타인 데이터 접근 7건, 정제 레이어의 `℃`·`·` 삭제(→ 12-10 수정 병합). → 프롬프트 구조(보안 유형 칸)와 코드 버그 문제라서 모델 교체로는 안 고쳐짐.
- 한계: 1회 측정, 채점자 Claude, **어느 모델 결과인지 알고 채점함(블라인드 아님)**. 결과 파일에 모델명이 기록되지 않는 것도 고칠 점.
- 상세: [docs/changes/2026-12-07_gemini-llm-provider.md](docs/changes/2026-12-07_gemini-llm-provider.md)

### 같은 날 두 모델로 생성 + 모델을 가리고 채점 (2026-12-09)

위 비교의 한계(모델을 알고 채점)를 줄이려고, 지금 코드 그대로 시트에 등록된 기획서 3개를 두 모델로 같은 날 생성하고 정답지가 있는 1개(EOLMA-01)를 **블라인드 채점**했습니다.

| | Gemini | Groq |
|---|---|---|
| 생성 TC (기획서 3개 합계) | 47 | 51 |
| EOLMA-01 생성 TC | 15 | 17 |
| EOLMA-01 그대로 사용 | **11 (73%)** | 9 (53%) |
| 정답지 경계값 4개 | **2** | 1 |
| 기획 공백 2개 감지 | **1** | 0 |
| 생성 시간 (기획서 1개) | **84~96초** | 263~298초 |

- 둘 다 놓친 것: "시작일=기준일이면 오류" 경계값, 기획서 예외 13개 중 절반 이상.
- 한계: 기획서 1개 채점·1회 생성, 채점자 Claude(블라인드). 상세·TC별 판정: [docs/eval/2026-12-09_groq-vs-gemini-blind.md](docs/eval/2026-12-09_groq-vs-gemini-blind.md)

### 삭제 원인 1위(중복)를 고친 뒤 (2026-12-10)

Gemini 10개 재측정에서 삭제 57건 중 **40건(70%)이 중복**이었습니다. 원인은 TC를 유형(기능·예외·UI/UX·회귀·상태전이…)마다 따로 요청해서, 뒤 유형이 앞에서 만든 TC를 모른다는 구조였습니다 — 프롬프트에 "중복 금지"가 있어도 지킬 수 없는 지시였습니다.
→ 앞 유형에서 만든 TC 목록을 다음 유형 요청에 넣고 "새 조건이 없으면 0개", 사전조건 예시의 "로그인되어 있음" 제거.

| 기획서 4개 (OMIP-02·MGMK-01·EOLMA-01·EOLMA-02) | 수정 전 | 수정 후 |
|---|---|---|
| TC 수 | 76 | 64 |
| 그대로 사용 | 29 (38%) | **46 (72%)** |
| 수정 후 사용 | 21 (28%) | 10 (16%) |
| 삭제 | 26 (34%) | **8 (13%)** |
| 중복 / 로그인 없는 앱에 로그인 전제 | 20 / 17 | **0 / 0** |
| 정답지 경계값 / 공백 감지 | 10/15, 6/10 | 10/15, 6/10 (잃은 항목 없음) |

같은 날 나머지 6개도 측정해 **10개 전체**로 비교했습니다:

| 기획서 10개 | 11월 기준선 (Groq) | 수정 전 (Gemini) | **수정 후 (Gemini)** |
|---|---|---|---|
| TC 수 | 215 | 178 | 161 |
| 그대로 사용 | 18% | 92 (52%) | **118 (73%)** |
| 수정 후 사용 | 33% | 29 (16%) | 19 (12%) |
| 삭제 | 49% | 57 (32%) | **24 (15%)** |
| 중복 | — | 40 | **1** |
| 정답지 경계값 / 공백 감지 | 17/35, 2/21 | 24/35, 11/21 | 25/35, 11/21 |

- 남은 삭제 24건: 기획서 밖 보안 TC 9(타인 데이터 접근 등 — 프롬프트 금지 문구가 있는데도 나와서 코드 검사로 처리할 예정), **기획 공백을 기대결과로 지어냄 8(그중 7건은 질문까지 해 놓고 TC에서 단정)**, 기획서에 없는 규칙·다른 기획서 범위 6, 중복 1.
- 여전히 빠지는 것: 기획서 예외 케이스 번호 중 TC가 없는 항목이 추가 측정한 6개에서 기획서당 2~5개(핵심 누락, 패턴 4).
- 한계: **각 1회**, 채점자 Claude(수정 여부를 알고 채점), 모델 1개. 실행마다 기획서별로 몇 개씩 흔들림(정제 수정만 다른 12-08→12-10 실행에서 MGMK-01 사용 8→15 — 수정 대상과 무관한 칸). 상세: [docs/changes/2026-12-10_tc-dedupe-across-types.md](docs/changes/2026-12-10_tc-dedupe-across-types.md)

---

## 다음 단계

결함 패턴을 위험한 순서대로 하나씩 고치고, 같은 10개 기획서로 다시 측정해 전후를 비교합니다. 지금 남은 삭제 24건 중 다음 대상은 **기획 공백을 기대결과로 지어냄(8건, 패턴 2)**과 **기획서 밖 보안 TC(9건, 패턴 3)** — 둘 다 프롬프트 문구로는 안 고쳐져서 코드 검사로 처리할 예정입니다. 방향은 "AI가 쓰고 → 코드가 검사(근거 줄번호·원문 문구 대조, 질문 칸 분리, 중복 후보 표시) → 사람은 샘플만 확인"입니다.

---

## 구성 요소

| 영역 | 기능 | 핵심 파일 |
|------|------|----------|
| **TC 생성** | Jira 티켓 → 스펙 추론 → 유형별 TC 자동 생성 | `generate_tc.py`, `watch_sheet.py` |
| **TC 생성(기획서 기반)** | 기획서(Confluence/로컬 파일) → 스펙 추론 → 유형별 TC 자동 생성 (티켓화 전 단계용) | `generate_tc_from_spec.py` |
| **릴리즈 판단** | Playwright 테스트 결과 → 실패 패턴 분석 → Go/Caution/No-Go 권고 | `release_report.py` |
| **협업 자동화** | Slack 슬래시 커맨드로 기획서·회의록·Jira 티켓 생성 | `slack_app.py`, `app.py`, `create_ticket.py`, `generate_tickets_from_spec.py`, `generate_minutes.py`, `generate_test_plan.py` |

아래 내용은 핵심 모듈인 **TC 생성 파이프라인** 기준 설명입니다. 릴리즈 판단 파이프라인은 [QA Ops 파이프라인](#release_reportpy--릴리즈-판단-파이프라인) 섹션 참고.

---

## 사용 이력

- **Jira 티켓 기반**: MKQA 프로젝트 6개 티켓 (MKQA-1, 37, 39, 40, 41, 42)에서 TC 136개 생성
- **기획서 기반**: 데모 기획서 10개에서 TC 215개 생성 → 위 측정에 사용
- **지원 테스트 유형**: 기능 / 예외처리 / 경계값 / 회귀 / 보안 / UI/UX / 상태전이

---

## 왜 만들었나

처음 가설과, 측정해보고 알게 된 것입니다.

| 문제 | 처음 세운 해결책 | 측정해보니 |
|------|------|------|
| TC 초안 작성에 시간이 많이 듦 | AI가 초안 생성 → QA는 검토만 | 절반(49%)은 삭제 대상이라 "검토만"으로는 부족. 어디를 의심할지 목록이 필요 |
| 티켓 설명이 부실해 TC 범위 판단 어려움 | AI가 요구사항 먼저 추론 후 TC 생성 | 추론이 공백을 질문 대신 **지어낸 답**으로 채움(공백 21개 중 2개만 질문) |
| 수동 작성 시 예외/경계값 케이스 누락 | 유형별 분리 생성으로 커버리지 확보 | 경계값은 49%만 잡음. 유형별로 따로 만들다 보니 쉬운 케이스 중복, 핵심 정책 누락 |
| 서비스마다 비즈니스 룰이 다름 | `contexts/` 파일로 도메인 지식 주입 | (유지) 기획서에 없는 로그인·HTTPS 창작을 막는 데도 필요 |

---

## 파이프라인 흐름

```
구글 시트 '티켓 입력' 탭에 Jira 티켓 키 입력
              ↓
watch_sheet.py 폴링 (로컬 or GitHub Actions 10분 주기 — 2026-12-09부터 꺼 둠, 수동 실행)
              ↓
Jira REST API로 티켓 정보 조회
              ↓
[1단계] LLM — 티켓 설명 보완 (요구사항 추론)
              ↓
[2단계] LLM — 스펙 복잡도 분석 → 유형별 TC 수 동적 결정
              ↓
[3단계] LLM — 유형별 분리 TC 생성
         기능 / 예외처리 / 경계값 / 회귀 / 보안 / UI/UX / 상태전이
              ↓
구글 시트에 티켓별 시트 자동 생성 (포맷 포함)
```

---

## 핵심 설계: 동적 TC 플랜

플랜 단계에서 LLM은 추론된 요구사항을 읽고 유형별로 검증 가능한 조건 수를 제안합니다. 근거가 부족한 유형은 0개로 배정하도록 지시하며, 에픽에도 고정 최소 수량을 적용하지 않습니다. 생성 단계에서는 배정 수량을 참고해 독립적으로 검증할 수 있는 TC를 작성합니다.

---

## 주요 기능

### AI 3단계 파이프라인
- **1단계 (요구사항 추론)**: 설명이 빈약한 티켓도 기능 목적 / 요구사항 / 예외 케이스를 먼저 추론
- **2단계 (동적 플랜)**: 스펙 복잡도 기반으로 유형별 TC 수 자동 결정 (고정값 아님)
- **3단계 (유형별 생성)**: 플랜에 따라 유형별로 호출해 TC 초안 생성

### TC 품질 관리
- 기대결과 형식 통일: `~됨` / `~함`으로 끝나는 검증 가능한 문장
- 우선순위 자동 분류 (High / Medium / Low) + 색상 표시
- 결과 입력 드롭다운 자동 생성 (P / F / N/A)
- 유사한 TC를 `dedupe_status`로 표시하고 결과에 남겨 검토할 수 있게 함

### TC Quality Gate (2026-08-24)
기획서만 보고 TC를 뽑으면 요구사항에 근거 없는 케이스, 수동 QA로 바로 실행 불가능한 케이스,
기대결과가 "정상적으로 처리됨" 수준에 머무는 케이스가 섞여 나오는 문제가 있었습니다.
AutoTC를 **AI가 QA를 대신하는 도구가 아니라, QA가 검토할 후보 TC를 사전 정제해주는
Test Design Assistant**로 보고 아래 게이트를 추가했습니다.

- **요구사항 추적**: 티켓/기획서에서 추론한 요구사항에 `REQ-N` 번호를 매기고, 각 TC가 어떤
  REQ를 근거로 삼았는지 명시. 근거가 없으면 `requirement_status: NEEDS_CLARIFICATION`으로
  표시하고 임의로 확정 TC를 만들지 않음
- **실행 가능성 분류**: 수동으로 바로 실행 불가능한 TC(예: 서버 500 강제 응답, Mock 필요)를
  삭제하지 않고 `execution_type`(MANUAL / MANUAL_WITH_TOOL / API_OR_MOCK_REQUIRED /
  AUTOMATION_RECOMMENDED / ENVIRONMENT_SETUP_REQUIRED / NOT_EXECUTABLE /
  REQUIREMENT_CLARIFICATION)으로 분류만 함
- **PASS / REVIEW / REJECT 판정**: 요구사항 근거·실행 가능성·관찰 가능성·중복 여부를
  명시적 기준으로 AI가 자체 판정(`quality_status` + `quality_reason`). REJECT도 결과에서
  지우지 않고 색상으로 구분해 QA가 최종 판단하도록 남겨둠
- **LLM 자기평가 이중 체크**: LLM이 근거 없이 PASS를 자칭하거나("요구사항 근거 없음"인데
  PASS), 기대결과가 "정상적으로"/"올바르게" 같은 추상 표현뿐인데 PASS로 자평하면, 규칙
  기반 코드가 강제로 REVIEW로 강등 (LLM이 자기 출력을 관대하게 평가하는 경향 보완)

> 이 게이트 로직은 `tc_core.py` 공통 모듈에 있어 `generate_tc.py`(Jira 티켓 경로)와
> `watch_sheet.py`(구글 시트 자동 폴링 경로) 양쪽에 동일하게 적용됩니다.

### 요구사항 추적성과 커버리지

Jira CLI, 기획서 CLI와 시트 워처는 요구사항에서 검증 조건을 만들고, 생성된 TC를 조건에 연결합니다. 결과 JSON의 `coverage_report`에 연결 상태와 잘못된 요구사항 참조를 기록합니다. 이 값은 생성 결과의 내부 연결 상태이며, 위 기준선의 경계값 포착률은 별도 정답지로 평가했습니다.

### 기대결과 1개 = TC 1개
같은 시나리오에서 파생되는 값이라도 기대결과를 여러 줄로 나열하지 않고, 값 개수만큼 TC를
분리합니다. 기대결과는 예외 없이 `"1. ...됨"` 한 줄만 허용 — LLM이 이 규칙을 어기고 여러
줄을 반환하면 `sanitize_tc`가 규칙 기반으로 PASS를 REVIEW로 자동 강등합니다(LLM 자기평가를
신뢰하지 않는 이중 체크, 위 Quality Gate와 동일한 패턴).

### 서비스 컨텍스트 주입
- `contexts/{서비스명}.md`에 도메인 정보 작성
- `--context kream` 플래그로 서비스 특화 TC 생성
- 크림(KREAM), 마켓컬리 컨텍스트 내장

### 구글 시트 자동 포맷
- 헤더 색상, 열 너비, URL 하이퍼링크 자동 설정
- 티켓 제목으로 시트명 자동 생성
- 기존 시트 초기화 후 재생성 (중복 방지)

---

## 기술적 챌린지

실제 개발 중 마주한 문제들과 해결 방법입니다.

### 1. Groq Rate Limit 자동 처리
**문제**: 분당 한도 초과(429)와 일일 한도 초과(TPD)가 동일한 에러 코드로 내려옴 → 일일 한도인데도 65초씩 3번 재시도 낭비 후 빈 배열 반환

**해결**: 에러 메시지에서 `"per day"` / `"tpd"` / `"tokens_per_day"` 키워드 감지 시 `DailyTokenLimitError`로 즉시 분기 → 재시도 없이 지금까지 생성된 TC만 저장 후 종료

```python
if "per day" in e_str or "tpd" in e_str or "tokens_per_day" in e_str:
    raise DailyTokenLimitError("일일 토큰 한도 초과")  # 재시도 없이 즉시 종료
```

### 2. Windows 환경 인코딩 오류
**문제**: AI가 가끔 일본어/베트남어 문자를 섞어 생성 → Windows 로컬에서 `cp949` 인코딩 오류로 시트 저장 전 크래시

**해결**: 진입점에서 stdout을 UTF-8로 강제 패치

```python
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
```

### 3. Google Sheets 드롭다운 잔존 버그
**문제**: `ws.clear()`로 시트를 초기화해도 데이터 유효성 검사(드롭다운)는 삭제되지 않음 → 재생성 시 중복 드롭다운 누적

**해결**: `spreadsheets.batchUpdate`로 전체 시트를 초기화한 뒤 K열(테스트 상태)만 재설정

---

## 사용 기술

| 항목 | 기술 |
|------|------|
| AI 모델 | Gemini API (gemini-3.8-flash, 2026-12-09부터 기본) · Groq API (GPT-OSS 120B, `LLM_PROVIDER=groq`로 전환) |
| 이슈 관리 | Jira REST API |
| 결과 저장 | Google Sheets API (gspread) |
| CI/CD | GitHub Actions (10분 스케줄, 2026-12-09부터 비활성 — 수동 실행) |
| 언어 | Python 3.13 |

---

## 프로젝트 구조

```
AutoTC/
├── src/
│   ├── generate_tc.py        # 단일/일괄 TC 생성 (CLI) — 동적 플랜 포함
│   ├── generate_tc_from_spec.py # 기획서(파일/Confluence) → TC 생성 및 로컬 저장
│   ├── watch_sheet.py        # 구글 시트 폴링 + TC 자동 생성 (메인)
│   ├── tc_core.py            # TC 생성 공통 로직(Quality Gate 포함) — generate_tc.py/watch_sheet.py 공유 모듈
│   ├── traceability.py       # 요구사항·검증 조건·TC 연결과 커버리지 집계
│   ├── condition_planner.py  # 규칙 기반 검증 조건 설계
│   ├── llm_condition_planner.py # 조건 설계 보강 및 규칙 기반 폴백
│   ├── schemas.py            # 추적성 데이터 객체 생성
│   ├── release_report.py     # Playwright 결과 → AI 릴리즈 판단 → Slack 전송
│   ├── generate_spec.py      # 티켓 기반 기획서 자동 생성
│   ├── generate_context.py   # 서비스 컨텍스트 초안 AI 생성
│   ├── generate_test_plan.py # 티켓 묶음 → Confluence 테스트 계획서 생성
│   ├── generate_result_report.py # 티켓 + Playwright 결과 → Confluence 결과보고서 생성
│   ├── generate_minutes.py   # 회의록 자동 생성 (--notes-file로 실제 메모 정리 / 없으면 사전 아젠다 초안)
│   ├── create_ticket.py      # 자연어(짧은 설명) → Jira 티켓 1개 자동 생성
│   ├── generate_tickets_from_spec.py # 기획서(파일/Confluence) → 에픽+하위 티켓 여러 개 자동 생성
│   ├── generate_bug_report.py # Playwright 실패 결과 → AI 버그 리포트 초안 → (선택) Jira 티켓 생성
│   ├── analyze_regression_impact.py # git diff 기반 회귀 영향 분석 — 변경사항이 어떤 기존 TC에 영향 주는지 AI 추천
│   ├── generate_weekly_report.py # Jira 티켓 + CI 실행 이력 → 주간 QA 활동 요약 → Confluence 게시
│   ├── slack_app.py          # Slack 슬래시 커맨드 (/tc, /review, /spec-review)
│   └── utils.py              # 공통 유틸
├── app.py                    # Slack 커맨드 서버 (Flask, 로컬 + ngrok)
├── contexts/
│   ├── kream.md               # 크림 서비스 컨텍스트
│   └── kurly.md                # 마켓컬리 서비스 컨텍스트
├── tests/                     # 추적성·검증 조건·중복 처리 단위 테스트
├── reports/                   # TC JSON, 엑셀 출력
├── .github/workflows/
│   └── watch.yml              # GitHub Actions 스케줄 실행 (TC 생성)
├── .env.example
└── requirements.txt
```

---

## 실행 방법

### 로컬 실행

```bash
# 1. 패키지 설치
pip install -r requirements.txt

# 2. 환경변수 설정
cp .env.example .env
# .env에 API 키 입력

# 3. 단일 티켓 TC 생성
python src/generate_tc.py MKQA-1
python src/generate_tc.py MKQA-1 --context kream

# 4. 엑셀 일괄 처리 (A열에 티켓 키 목록)
python src/generate_tc.py --template        # 입력 템플릿 생성
python src/generate_tc.py tickets.xlsx --context kream

# 5. 기획서 기반 TC 생성 (티켓화 전 단계, Jira 티켓 불필요)
python src/generate_tc_from_spec.py --spec-file spec.md
python src/generate_tc_from_spec.py --confluence-url https://xxx.atlassian.net/wiki/spaces/.../pages/123
python src/generate_tc_from_spec.py --confluence-title "월급까지 - Phase 1 기획서"

# 5. 구글 시트 폴링 실행
python src/watch_sheet.py
```

### GitHub Actions 자동 실행

레포 **Settings → Secrets**에 아래 값 설정 후 구글 시트 `티켓 입력` 탭 A열에 티켓 키 입력 → 10분 내 TC 자동 생성

> 2026-12-09부터 워크플로(`TC Auto Generate`)를 **꺼 둔 상태**입니다. Actions 탭에서 "Enable workflow"로 다시 켜거나 "Run workflow"로 한 번만 실행합니다.
> 워크플로는 `LLM_PROVIDER: gemini`로 Gemini를 씁니다(근거: [같은 날 블라인드 비교](docs/eval/2026-12-09_groq-vs-gemini-blind.md)).

| Secret | 설명 |
|--------|------|
| `GEMINI_API_KEY` | Gemini API 키 (워크플로 기본 제공자) |
| `GROQ_API_KEY` | Groq API 키 (`LLM_PROVIDER=groq`로 되돌릴 때) |
| `JIRA_URL` | Jira 도메인 |
| `JIRA_EMAIL` | Jira 계정 이메일 |
| `JIRA_API_TOKEN` | Jira API 토큰 |
| `JIRA_PROJECT_KEY` | 프로젝트 키 (예: MKQA) |
| `SPREADSHEET_ID` | 구글 스프레드시트 ID |
| `GOOGLE_CREDENTIALS_JSON` | 서비스 계정 credentials.json 전체 내용 |

---

## TC 출력 컬럼

**노출 컬럼** (기본으로 펼쳐져 있음)

| TC ID | 대분류 | 소분류 | 테스트유형 | 테스트 시나리오 | 사전 조건 | 테스트 단계 | 기대 결과 | 테스트 상태 | 비고/버그 링크 | 우선순위 | 위험도 | Quality 판정 | 판정 사유 |
|-------|--------|--------|-----------|--------------|---------|------------|---------|-----------|-------------|---------|-------|-------------|---------|

**숨김 컬럼** (자동화/근거 확인용 — 필요할 때만 펼쳐서 확인)

| 자동화 가능여부 | 요구사항 근거 | 요구사항 상태 | 실행 가능성 | 필요 도구 | 실행 메모 | 설계 기법 |
|---------------|-------------|-------------|-----------|---------|---------|---------|

---

## Before / After

| 항목 | 기존 (수동 작성) | AutoTC (AI 생성) |
|------|----------------|-----------------|
| TC 초안 생성 | 작성자가 직접 | AI가 생성 (그대로 쓸 수 있는 비율은 위 측정 참고: 18%) |
| 테스트유형 분류 | 작성자 재량 | 플랜에 따른 유형별 생성 |
| 기대결과 형식 | 불규칙 | `~됨` 형식 통일 |
| 예외/경계값 케이스 | 작성자 역량에 따라 다름 | AI가 유형별로 생성하지만 정답지 경계값의 49%만 잡음 |
| TC 수량 결정 | 작성자 감 | 스펙 복잡도 기반 동적 결정 |
| 우선순위 | 수동 지정 | High/Medium/Low 자동 분류 |
| 저품질 후보 TC 걸러내기 | QA가 전수 검토 | AI가 요구사항 근거/실행가능성/관찰가능성 기준으로 PASS·REVIEW·REJECT 1차 판정 (삭제 아님) |

---

## release_report.py — 릴리즈 판단 파이프라인

TC 생성과는 독립된 모듈로, Playwright 자동화 테스트 결과를 받아 **릴리즈 가능 여부를 AI가 1차 판단**합니다.

```
Playwright 실행 (--reporter=json)
    ↓
results.json 파싱 — 통과/실패/건너뜀, 실패 테스트명 + 에러 메시지
    ↓
Groq AI 분석 — 실패 원인 패턴 → 릴리즈 권고(Go/Caution/No-Go) + 한 줄 요약
    ↓
Slack Block Kit 리포트 전송 (실패 상세 + Playwright Report 링크)
```

```bash
python src/release_report.py playwright-report/results.json
```

[PlaywrightQA](https://github.com/yoplekiller/PlaywrightQA) 레포의 GitHub Actions에서 테스트 종료 후 자동 호출되도록 연동되어 있습니다 (`actions/checkout`으로 본 레포를 함께 체크아웃).

---

## generate_result_report.py — QA 결과보고서 자동 생성

Jira 티켓(검증범위/대상)과 Playwright 테스트 결과(진행결과/결함현황)를 조합해 QA 결과보고서를 Confluence 페이지로 생성합니다.

**1뎁스 구성**: 테스트요약(과제명~결함현황 14개 필드 요약 표) / 테스트 수행일정 / 검증범위 및 특이사항 / 검증대상 / 테스트케이스 진행결과 / 결함현황

```bash
python src/generate_result_report.py MKQA-1 MKQA-2 \
  --title "결제 모듈 개선" --round 1차 --author 임재민 --qa 임재민 \
  --deploy-date 2026-07-20 --start-date 2026-07-14 --end-date 2026-07-18 \
  --env "Chromium / Windows 11" \
  --spec-doc https://example.com/spec --figma https://figma.com/xxx \
  --checklist https://example.com/checklist \
  --playwright-report playwright-report/results.json

# 미리보기만 (Confluence 업로드 안 함)
python src/generate_result_report.py MKQA-1 --title "결제 모듈 개선" --author 임재민 --dry-run
```

`--playwright-report`를 생략하면 테스트케이스 진행결과/결함현황 섹션은 "데이터 없음"으로 표시됩니다.

---

## 한계 및 주의사항

- AI가 서비스 내부 비즈니스 룰은 모름 → `contexts/` 파일에 직접 입력 필요
- 생성된 TC는 초안 수준 — 측정 결과 그대로 사용 18%, 삭제 49% (위 [측정 결과](#측정-결과-기준선-2026-11) 참고)
- 기획 공백은 거의 못 잡음(10%) → 기획 리뷰는 사람이 먼저 해야 함
- Groq 무료 플랜은 하루 10만 토큰 한도 (티켓 3~4개/일). Gemini는 유료 단가 기준 기획서 1개 약 $0.052, 2027-01부터 2배 ([COST](docs/COST.md)). 무료 등급이면 입력이 Google 제품 개선에 쓰일 수 있어 회사 기획서는 등급 확인 후 사용
- 내부 기밀 정보는 AI에 전달하지 말 것
