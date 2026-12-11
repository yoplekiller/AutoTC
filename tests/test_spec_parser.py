"""기획서 원문 예외 케이스·범위 밖 추출 (2026-12-10, Phase 1a). 합성 기획서만 사용(specs/demo 미공개)."""

from spec_parser import (
    extract_numbers,
    extract_out_of_scope,
    extract_quotes,
    extract_spec_cases,
    normalize_number,
)

SPEC = """# 닉네임 설정

## 3. 입력값 유효성 규칙
1. 이 목록은 예외 절이 아니므로 뽑히면 안 됨

## 5. 예외/에러 케이스

1. 빈 값으로 저장 → "닉네임을 입력해주세요."
2. 닉네임 1자 → "2자 이상 입력해주세요."
3. 잔액 10,000원 / 3명 → 1인 3,333원 (버림)
4. 체감온도 −5℃ → 장갑 추천
5. 서버 저장 실패 → 처리 방식 확인 필요
6. 화면 회전 시 입력값 유지

## 6. 범위 밖 (Out of Scope)
- 닉네임 변경 이력
- 욕설 필터
"""


def test_extracts_only_numbered_items_in_exception_section():
    cases = extract_spec_cases(SPEC)
    assert [c["number"] for c in cases] == [1, 2, 3, 4, 5, 6]
    assert [c["case_id"] for c in cases][:2] == ["EXC-1", "EXC-2"]
    assert all(c["section"] == "예외/에러 케이스" for c in cases)


def test_splits_input_and_expected_on_arrow():
    case = extract_spec_cases(SPEC)[0]
    assert case["input"] == "빈 값으로 저장"
    assert case["expected"] == '"닉네임을 입력해주세요."'
    assert extract_spec_cases(SPEC)[5]["expected"] == ""  # 화살표 없는 항목


def test_anchors_numbers_and_quotes_normalized():
    cases = extract_spec_cases(SPEC)
    assert cases[0]["quotes"] == ["닉네임을 입력해주세요."]
    assert cases[2]["numbers"] == ["10000", "3", "1", "3333"]
    assert cases[3]["numbers"] == ["-5"]  # 유니코드 마이너스


def test_open_question_items_are_marked_not_specified():
    statuses = [c["status"] for c in extract_spec_cases(SPEC)]
    assert statuses[4] == "OPEN_QUESTION"
    assert statuses.count("OPEN_QUESTION") == 1


def test_spec_without_exception_section_returns_empty():
    assert extract_spec_cases("# 제목\n\n## 1. 개요\n1. 항목\n") == []
    assert extract_spec_cases("") == []


def test_out_of_scope_items():
    assert extract_out_of_scope(SPEC) == ["닉네임 변경 이력", "욕설 필터"]


def test_number_normalization():
    assert normalize_number("28.0") == "28"
    assert normalize_number("27.90") == "27.9"
    assert normalize_number("10,000,000") == "10000000"
    assert extract_numbers("UV 2 / 3 / 2") == ["2", "3"]


def test_quote_styles():
    assert extract_quotes('“기준일은 오늘 이후여야 해요.” 와 \'확인\'') == ["기준일은 오늘 이후여야 해요.", "확인"]
