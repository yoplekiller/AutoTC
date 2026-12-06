# 2026-12-05 환경변수 예제 보완

## 왜

Confluence, Slack, 릴리즈 리포트 코드에서 읽는 선택 환경변수 여섯 개가 예제에 빠져 있었다.

## 무엇을 바꿨나

`.env.example`에 `CONFLUENCE_SPACE_KEY`, `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET`, `GOOGLE_SHEET_ID`, `PLAYWRIGHT_REPORT_URL`, `PORT`를 값이 비어 있는 주석으로 추가했다. `GOOGLE_SHEET_ID`는 Slack `/tc`용으로 표시했고, `PORT`에는 진입점 두 곳의 기본값을 적었다.

## 검증

- 코드에서 여섯 변수의 참조 위치를 확인했다.
- 여섯 변수가 모두 값이 비어 있는 주석으로 한 번씩만 등장하는지 검사했다.
- 변경 전후 `python -m pytest -q`에서 각각 26개 통과했다.

## 남은 일

TODO P2 #12의 예제 보완은 완료했다. 외부 서비스 연결은 실행하지 않았다.
