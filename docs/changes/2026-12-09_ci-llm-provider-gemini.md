# 2026-12-09 — 시트 자동 감시(GitHub Actions)의 LLM을 Gemini로 전환

## 왜
- 같은 날 같은 코드로 두 모델을 비교·블라인드 채점한 결과(EOLMA-01) 그대로 사용 Groq 53% → Gemini 73%, 생성 시간 약 3분의 1(`docs/eval/2026-12-09_groq-vs-gemini-blind.md`). 사용자 결정으로 기본 제공자를 Gemini로 전환.

## 무엇을 바꿨나
- `.github/workflows/watch.yml`: `LLM_PROVIDER: gemini`, `GEMINI_API_KEY` Secret 주입 추가. `GROQ_API_KEY`는 되돌리기용으로 유지.
- 저장소 Secret `GEMINI_API_KEY` 등록(값은 로컬 사용자 환경변수에서 바로 넘김, 문서·로그에 남기지 않음).
- 이 PC: `.env`에 `LLM_PROVIDER=gemini` (저장소에 올라가지 않음).
- 코드 기본값(`src/llm.py`의 `groq`)은 바꾸지 않음 — 키 없이 실행하는 환경에서 갑자기 다른 키를 요구하지 않도록.

## 검증
- `watch_sheet.py`가 `llm.get_llm_client()`를 쓰므로 `LLM_PROVIDER`로 전환됨을 코드로 확인.
- 워크플로 수동 실행 결과는 아래 "실행 확인"에 기록.

## 남은 일
- Gemini 유료 등급 단가는 2027-01-01부터 2배(`docs/COST.md`). 무료 등급이면 보낸 기획서가 Google 제품 개선에 쓰일 수 있음 — 회사 기획서를 넣기 전 등급 확인 필요.
- `tc_core.py`·`llm_condition_planner.py`의 `from groq import Groq`는 타입 힌트용으로 남아 있음(동작에는 영향 없음, 정리 후보).

## 실행 확인
- 2026-12-09 수동 실행 run 48323975593: success. 단, 시트에 처리할 행이 없어 "미처리 티켓 없음 - 종료"로 끝남 → **CI에서 Gemini 실제 호출은 아직 확인 안 됨**. 시트에 'TC 생성' 행이 처음 들어올 때 확인 필요.
