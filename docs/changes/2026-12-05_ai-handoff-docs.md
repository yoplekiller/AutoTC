# 2026-12-05 AI 개발 도구 인수인계 문서 추가

## 왜
Claude Code뿐 아니라 OpenAI Codex에서도 이어서 개발할 수 있게, 두 도구가 같은 구조·코딩 규칙·테스트 기준을 따르도록 문서를 정리했다.

## 바꾼 것 (코드 변경 없음)
- `AGENTS.md`: 공통 규칙 원본 (Codex가 읽음)
- `CLAUDE.md`: `@AGENTS.md`로 공통 규칙을 불러오고 Claude Code 전용 메모만 추가 — 규칙이 두 벌로 갈라지지 않게 함
- `ARCHITECTURE.md`, `DEVELOPMENT_STATUS.md`, `TODO.md`, `TEST_GUIDE.md`
- 모두 main `6ef4ceb` 소스를 읽고 작성. `fix/sanitizer-keep-symbols`는 미병합 브랜치로 따로 표기

## 검증
- `python -m pytest -q` → 26 passed (main, Python 3.13.3)
- 기준선 실행 로그(`reports/demo_eval_logs/`)에서 `--context` 없이 실행된 것 확인
- 문서에는 환경변수 이름만 적고 값·ID·이메일은 넣지 않음

## 문서를 쓰면서 새로 찾은 것 (코드는 안 고침, DEVELOPMENT_STATUS B2~B7)
- TC 생성 단계에 원문 기획서가 안 들어가고 정제된 분석 결과만 들어감
- `_fix_dangling_latin`이 추상 표현 "정상적으로 처리됨"을 붙임
- Slack `/tc` 경로는 dedupe·추적성·JSON 저장 없음, 시트 ID 변수명이 다름
- `app.py`가 Bolt 로딩 실패를 삼킴
- `generate_tc.py` 사용법 안내가 없는 파일명을 가리킴
- 독스트링·README의 "에픽 최소 TC 수량"이 실제 플랜 프롬프트("최소 개수 없음")와 다름
- `.env.example`에 변수 6개 누락, CI에 pytest 없음

## 남은 것
- 커밋 여부는 사용자 결정 (main 직접 커밋 대신 `docs/` 브랜치 권장)
