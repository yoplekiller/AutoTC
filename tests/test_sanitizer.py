"""정제 레이어(_sanitize_text) 회귀 테스트.

11-20 데모 기획서 채점에서 화이트리스트 필터가 기획서 기호를 지워
"−5℃ 이하"가 "5 이하"로 부호가 뒤집힌 것을 발견함 (reports/demo_eval/case_01_sanitizer.md).
막아야 할 것(한자·가나 등)과 지키면 안 되는 것(기호·단위·부호)을 같이 검사한다.
"""
import pytest

from tc_core import _sanitize_text, sanitize_tc


# 지워지면 의미가 바뀌는 기획서 표현 (전부 데모 기획서 원문에서 가져옴)
@pytest.mark.parametrize("text, must_contain", [
    ("최저 체감온도 −5℃ 이하", "-5℃ 이하"),        # U+2212 → 부호 보존
    ("체감 -5℃", "-5℃"),                          # ASCII 하이픈
    ("남은 생활비 ÷ 남은 일수", "÷"),
    ("기록·수정·삭제", "기록·수정·삭제"),
    ("28℃ 이상", "28℃ 이상"),
    ("PM2.5 36㎍/㎥", "36㎍/㎥"),
    ("현재 평균 기온과 ±2℃ 이내", "±2℃"),
    ("외출 22:00 → 귀가 02:00", "→"),
    ("민수🍺", "민수🍺"),
    ("선택된 칩에 \"✓\" 표시", "✓"),
])
def test_keeps_spec_symbols(text, must_contain):
    assert must_contain in _sanitize_text(text)


# 원래 막으려던 것: LLM이 섞어 내는 외국 문자
@pytest.mark.parametrize("text, expected", [
    ("예外처리 화면", "예외처리 화면"),             # 기존 교정 규칙 유지
    ("파일 不存在", "파일 존재하지 않음"),
    ("결과가 表示됨", "결과가 됨"),
    ("ログイン 화면", "화면"),
    ("오류 сообщение 표시", "오류 표시"),
])
def test_removes_foreign_scripts(text, expected):
    assert _sanitize_text(text) == expected


def test_unicode_minus_not_before_digit_is_kept():
    # 숫자 앞이 아닌 대시는 건드리지 않음 (문장 부호로 쓰인 경우)
    assert _sanitize_text("A – B 구간") == "A – B 구간"


def test_sanitize_tc_keeps_negative_boundary():
    tc = {"tc_id": "TC_1", "기대결과": "최저 체감온도 −5℃일 때 장갑과 목도리가 표시됨"}
    out = sanitize_tc(tc, "경계값", 1)
    assert "-5℃" in out["기대결과"]
    assert out["기대결과"].startswith("1. ")
