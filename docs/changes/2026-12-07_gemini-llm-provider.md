# 2026-12-07 — LLM 제공자 선택(Groq / Gemini) 추가

브랜치 `feat/gemini-llm` (Codex 작업 `codex/fix-cli-usage` 4ed7675 위에서 분기) · 미커밋

## 왜
- 사용자가 Gemini API 키를 받아 AutoTC에 붙이기로 결정.
- Groq 무료 플랜 일일 토큰 한도(TPD)로 데모 기획서 실행이 여러 번 중단된 이력(2026-08, 11-20)이 있어, 다른 제공자로 바꿔 돌릴 수 있는 경로가 필요.

## 무엇을 바꿨나
- `src/llm.py` 신규: `get_llm_client()`가 `LLM_PROVIDER`(기본 `groq`)에 따라 Groq 클라이언트 또는 `GeminiClient`를 돌려줌.
  - `GeminiClient`: OpenAI SDK + Gemini OpenAI 호환 엔드포인트. 같은 `.chat.completions.create` 모양이라 **호출부 코드는 그대로**. 호출부의 `model="openai/gpt-oss-120b"`는 `GEMINI_MODEL`(기본 `gemini-3.8-flash`)로 바꿔 보냄. `reasoning_effort`, `response_format`, `max_tokens`는 그대로 전달.
  - Gemini 일일 쿼터 429(PerDay)는 메시지에 `per day`가 들어간 `DailyQuotaError`로 바꿈 → 기존 호출부의 일일 한도 판정이 그대로 `DailyTokenLimitError`로 처리. 분당 429는 건드리지 않아 기존 재시도가 처리.
- 14개 파일(`src/` 13개 + `app.py`)의 `Groq(api_key=...)` → `get_llm_client()`. 오류 문구 "Groq 일일 토큰 한도 초과" → "LLM 일일 한도 초과".
- `utils.rate_limit_wait_seconds`: Gemini 형식 `"Please retry in 37.5s"`도 읽음(전에는 고정 백오프 65초로 폴백).
- `requirements.txt`에 `openai`(로컬 설치 1.97.1). `.env.example`, `ARCHITECTURE.md` 환경변수 표, `README.md` 환경변수 표에 `LLM_PROVIDER`/`GEMINI_API_KEY`/`GEMINI_MODEL`.
- 기본값이 groq라 **설정을 바꾸지 않으면 동작 변화 없음**(GitHub Actions `watch.yml`도 그대로 Groq).

## 검증 (2026-12-07)
- `python -m pytest -q` 27 → 38 passed. `tests/test_llm.py` 11개(기본 groq, 오타 즉시 실패, 키 없음 안내, 호환 엔드포인트, 모델명 교체·인자 전달, 일일/분당 429 구분, 대기시간 형식 4종).
- 대기시간 Gemini 형식 테스트는 수정 전 `utils.py`에서 실패함을 확인(1 failed).
- 전 파일 `py_compile` 통과. 첫 일괄 치환에서 `app.py`의 함수 안 import가 들여쓰기 없이 들어가 SyntaxError → 발견·수정.
- 실제 호출 1회(짧은 프롬프트, `reasoning_effort=low` + `response_format=json_object`): `gemini-3.8-flash`, finish `stop`, JSON 정상 파싱.
- `gemini-2.5-flash`는 이 키에서 404(신규 사용자 제공 중단) → 기본값을 3.x로 정함.

## 남은 일
- ~~데모 기획서 10개 Gemini 재측정~~ → **2026-12-08 측정함(아래 '재측정 결과')**.
- 사용자가 기획서 1개를 직접 채점해 Claude 판정과 맞는지 확인(블라인드 아님 한계 보완).
- 결과 JSON에 사용한 제공자·모델명을 기록하지 않음 → 어떤 모델 결과인지 파일만으로 구분 불가.
- Gemini 무료 등급의 분당·일일 한도, 비용 미확인.
- 호출부 모델명 상수화, 재시도 로직 공통화(TODO 17 나머지).

## 재측정 결과 (2026-12-08)
- 조건: 이 브랜치 작업트리, 실행 시에만 `LLM_PROVIDER=gemini`(gemini-3.8-flash, `.env` 미변경). 프롬프트·정제 레이어는 기준선(4698263)과 같음. 데모 기획서 10개 × 1회, 약 19분.
- 채점: 11-27 기준선과 같은 기준(`specs/demo/_ANSWER_KEY.md`), 채점자 Claude. **어느 모델 결과인지 알고 채점함(블라인드 아님)**.

| | Groq gpt-oss-120b (11-27) | Gemini gemini-3.8-flash (12-08) |
|---|---|---|
| TC 개수 | 215 | 170 |
| 사용 / 수정 / 삭제 | 38 (18%) / 72 (33%) / 105 (49%) | 92 (54%) / 31 (18%) / 47 (28%) |
| 핵심 경계값 | 17/35 (49%) | 27/35 (77%) |
| 기획 공백 감지 | 2/21 (10%) | 13/21 (62%) |

- 줄어든 패턴: 기대결과 반대/틀림 5건 이상 → 1건(EOLMA-04 새 기간 보유 금액에서 미리 빼둘 금액까지 차감), OMIP-02 없는 기온 구간 창작 사라짐, 오류 문구 변조 거의 없음.
- 남은 패턴: 핵심 누락(EOLMA-01 입력 오류 6종, OMIP-02 복장 구간 경계, OMIP-03 목도리·장갑 TC 0개), 유형 칸 사이 중복, 서버 없는 앱에 로그인 전제 12건·타인 데이터 접근 7건(보안 유형 칸 구조로 추정), 정제 레이어의 ℃·'·' 삭제(코드 버그, `fix/sanitizer-keep-symbols` 미병합).
- 상세 채점표: `reports/demo_eval/gemini_20261208/grading_gemini.md` (reports/는 gitignore라 저장소 밖).
- 첫 실행 실패 원인: 사용자 환경변수 `GEMINI_API_KEY`에 예시 문구가 들어 있어 `.env` 값보다 우선함(UnicodeEncodeError). 실행 셸에서 해당 변수를 지우고 재실행.
