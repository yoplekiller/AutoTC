# 2026-12-09 오래된 문서·중복 파일 정리

## 왜
이력서에 링크하기 전 공개 저장소 점검. 지금 상태와 맞지 않는 옛날 기록과 똑같은 파일이 두 개 있었다.

## 무엇을 바꿨나
| 지운 것 | 이유 |
|---|---|
| `docs/작업일지_20260410.md`, `_20260811.md`, `_20260824.md` | 4~8월 작업 메모. 지금 구조·측정 방식과 다르고, 최신 기록은 `docs/changes/`와 `DEVELOPMENT_STATUS.md`에 있음 |
| `sprint_mkqa.xlsx` | `tickets_batch.xlsx`와 안의 내용이 완전히 같음 (행 단위 비교로 확인) |

`ARCHITECTURE.md` 폴더 구조, `DEVELOPMENT_STATUS.md` 최근 수정 표 갱신.

## 검증
- `python -m py_compile app.py src/*.py` 통과 → 안 돌아가는 스크립트 없음
- `pytest`: 38 passed
- 지운 파일을 부르는 코드 없음 (`git grep`)

## 남은 일
없음.
