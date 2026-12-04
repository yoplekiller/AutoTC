# CLAUDE.md — AutoTC (Claude Code용)

공통 규칙은 `AGENTS.md`에 있다. Codex와 같은 규칙을 따르기 위해 아래 줄로 그대로 불러온다. 규칙을 바꿀 때는 `AGENTS.md`만 고친다.

@AGENTS.md

---

## Claude Code에서만 해당하는 것

- **응답 언어**: 한국어.
- **환경**: Windows 11. 기본 셸은 PowerShell 5.1이고 Bash(Git Bash)도 쓸 수 있다.
  - PowerShell 5.1에는 `&&`가 없다 → `A; if ($?) { B }`.
  - 한글 출력이 깨지면 Python 쪽 UTF-8 가드(AGENTS.md 3절) 문제인지 먼저 확인한다.
- **git push가 credential manager에서 멈추면** `gh auth setup-git` 후 다시 push.
- **비밀 파일**: `.env`, `credentials.json`은 Read 도구로도 열지 않는다. 필요한 키 이름은 `.env.example`과 `ARCHITECTURE.md`의 환경변수 표를 본다.
- **LLM 실행이 필요한 작업**(데모 기획서 재측정 등)은 시간이 길다(기획서 1개 ≈ 5분). 사용자가 요청하면 백그라운드로 돌리고, 끝나면 다음 행동 전에 결과부터 보고한다.
- **채점 관련**: 데모 기획서·정답지·1차 채점을 Claude가 함께 만들었다("AI가 AI를 채점" 한계). 채점 숫자를 확정된 사실처럼 쓰지 말고 "Claude 채점 기준"임을 밝힌다. 사람의 재채점 검증이 끝나기 전까지 이 표기를 유지한다.
