"""기획서 예외 케이스 인용 검증·원문 기준 커버리지 (2026-12-10, Phase 1b). LLM 호출 없음."""

from fakes import ReplayClient
from generate_tc_from_spec import process_spec
from spec_coverage import check_case_ref, compute_spec_case_coverage, verify_spec_case_refs
from spec_parser import extract_spec_cases
from tc_core import _existing_tc_block, _source_block

SPEC = """# 닉네임 설정

## 3. 입력값 유효성 규칙
- 닉네임은 2자 이상 10자 이하

## 5. 예외/에러 케이스

1. 빈 값으로 저장 → "닉네임을 입력해주세요."
2. 닉네임 11자 → "10자 이하로 입력해주세요."
3. 화면 회전 시 입력값 유지
4. 서버 저장 실패 → 처리 방식 확인 필요
"""
CASES = extract_spec_cases(SPEC)


def _tc(tc_id, expected, refs, steps="1. 값을 입력함", status="PASS"):
    return {"tc_id": tc_id, "테스트시나리오": "시나리오", "사전조건": "1. 화면이 열려 있음", "테스트단계": steps,
            "기대결과": expected, "requirement_refs": ["REQ-1"], "requirement_status": "OK",
            "quality_status": status, "quality_reason": "", "spec_case_refs": refs}


def test_quote_must_appear_verbatim_in_expected_result():
    exact = _tc("TC_001", '1. "닉네임을 입력해주세요." 문구가 노출됨', ["EXC-1"])
    vague = _tc("TC_002", "1. 오류 문구가 노출됨", ["EXC-1"])
    assert check_case_ref(exact, CASES[0]) == "VERIFIED"
    assert check_case_ref(vague, CASES[0]) == "QUOTE_MISMATCH"


def test_number_anchor_checked_in_tc_body():
    with_num = _tc("TC_001", '1. "10자 이하로 입력해주세요." 문구가 노출됨', ["EXC-2"], steps="1. 11자 닉네임을 입력함")
    assert check_case_ref(with_num, CASES[1]) == "VERIFIED"
    # 문구는 맞지만 11이 없음 — 문구 안의 10은 케이스 숫자[11, 10]와 겹치므로 통과 (한 케이스를 여러 TC로 나누는 경우 허용)
    no_input_num = _tc("TC_002", '1. "10자 이하로 입력해주세요." 문구가 노출됨', ["EXC-2"], steps="1. 긴 닉네임 입력")
    assert check_case_ref(no_input_num, CASES[1]) == "VERIFIED"


def test_unanchored_and_open_question_cases():
    assert check_case_ref(_tc("TC_001", "1. 입력값이 유지됨", ["EXC-3"]), CASES[2]) == "UNANCHORED"
    assert check_case_ref(_tc("TC_002", "1. 재시도 버튼이 노출됨", ["EXC-4"]), CASES[3]) == "OPEN_QUESTION"


def test_verify_downgrades_quote_mismatch_and_open_question_only():
    tcs = [
        _tc("TC_001", '1. "닉네임을 입력해주세요." 문구가 노출됨', ["EXC-1"]),
        _tc("TC_002", "1. 오류 문구가 노출됨", ["EXC-1"]),
        _tc("TC_003", "1. 재시도 버튼이 노출됨", ["EXC-4"]),
        _tc("TC_004", "1. 입력값이 유지됨", ["EXC-3"]),
        _tc("TC_005", "1. 저장됨", ["EXC-99"]),
        _tc("TC_006", "1. 저장됨", "EXC-1"),  # 리스트가 아니면 무시
    ]
    verify_spec_case_refs(tcs, CASES)
    status = {t["tc_id"]: t["quality_status"] for t in tcs}
    assert status == {"TC_001": "PASS", "TC_002": "REVIEW", "TC_003": "REVIEW",
                      "TC_004": "PASS", "TC_005": "PASS", "TC_006": "PASS"}
    assert tcs[2]["requirement_status"] == "NEEDS_CLARIFICATION"
    assert tcs[4]["spec_case_checks"] == {"EXC-99": "INVALID_REFERENCE"}
    assert tcs[5]["spec_case_refs"] == []


def test_reject_status_is_never_upgraded():
    tc = _tc("TC_001", "1. 오류 문구가 노출됨", ["EXC-1"], status="REJECT")
    verify_spec_case_refs([tc], CASES)
    assert tc["quality_status"] == "REJECT"


def test_coverage_statuses_and_ratios():
    tcs = verify_spec_case_refs([
        _tc("TC_001", '1. "닉네임을 입력해주세요." 문구가 노출됨', ["EXC-1"]),
        _tc("TC_002", "1. 오류 문구가 노출됨", ["EXC-2"]),
        _tc("TC_003", "1. 입력값이 유지됨", ["EXC-3"]),
    ], CASES)
    cov = compute_spec_case_coverage(CASES, tcs)
    by_case = {c["case_id"]: c["status"] for c in cov["cases"]}
    assert by_case == {"EXC-1": "COVERED", "EXC-2": "CLAIMED_MISMATCH", "EXC-3": "CLAIMED_UNANCHORED",
                       "EXC-4": "OPEN_QUESTION"}
    assert cov["specified_cases"] == 3
    assert cov["coverage_ratio"] == round(2 / 3, 3) and cov["verified_ratio"] == round(1 / 3, 3)
    assert cov["missing_case_ids"] == ["EXC-2"]


def test_duplicate_or_rejected_tc_does_not_cover():
    tc = _tc("TC_001", '1. "닉네임을 입력해주세요." 문구가 노출됨', ["EXC-1"])
    verify_spec_case_refs([tc], CASES)
    tc["dedupe_status"] = "POSSIBLE_DUPLICATE"
    assert compute_spec_case_coverage(CASES, [tc])["by_status"]["MISSING"] == 3


def test_source_block_contains_original_and_case_list():
    block = _source_block({"description": SPEC}, CASES)
    assert "닉네임은 2자 이상 10자 이하" in block  # 원문(B2)
    assert "- EXC-1: 빈 값으로 저장" in block
    assert "EXC-4 (처리 방식 확인 필요" in block
    assert _source_block({"description": ""}, None) == ""


def test_existing_block_shows_case_refs():
    block = _existing_tc_block([{"테스트유형": "예외처리", "테스트시나리오": "빈 값", "기대결과": "1. 문구 노출됨",
                                 "spec_case_refs": ["EXC-1"]}])
    assert "[예외처리] (EXC-1) 빈 값" in block


def test_pipeline_passes_cases_to_tc_stage_and_reports_coverage():
    responses = {
        "augment": "2. 주요 기능 요구사항\nREQ-1. 닉네임 길이 제한 (근거: \"닉네임은 2자 이상 10자 이하\")\n5. 확인이 필요한 질문\n없음",
        "plan": {"예외처리": 2},
        "tc:예외처리": [
            _tc("TC_001", '1. "닉네임을 입력해주세요." 문구가 노출됨', ["EXC-1"]),
            _tc("TC_002", "1. 오류 문구가 노출됨", ["EXC-2"]),
        ],
    }
    client = ReplayClient(responses)
    result = process_spec(client, SPEC, "SPEC-TEST")
    tc_prompt = next(r for r in client.requests if r["stage"] == "tc:예외처리")["messages"][-1]["content"]
    assert "- EXC-2: 닉네임 11자" in tc_prompt and "닉네임은 2자 이상 10자 이하" in tc_prompt
    cov = result["spec_case_coverage"]
    assert cov["by_status"]["COVERED"] == 1 and cov["by_status"]["CLAIMED_MISMATCH"] == 1
    assert {t["tc_id"]: t["quality_status"] for t in result["test_cases"]} == {"TC_001": "PASS", "TC_002": "REVIEW"}


# ── 4개 측정(2026-12-10 15:48)에서 나온 오탐 2종 — 수정 전 코드에서 실패 ──

def test_split_case_tc_checking_non_message_part_is_not_quote_mismatch():
    case = extract_spec_cases('## 5. 예외 케이스\n1. 비 없음 + UV 원본 5.4 → 표시 "5 · 보통", 양산 없음\n')[0]
    no_parasol = _tc("TC_013", "1. '챙길 것' 영역에 '양산' 아이템이 노출되지 않음", ["EXC-1"], steps="1. UV 5.4로 설정함")
    assert check_case_ref(no_parasol, case) == "VERIFIED"


def test_dedupe_keeps_tcs_citing_different_cases():
    from tc_core import dedupe_tc_list
    a = _tc("TC_001", "1. 상의 '민소매 또는 반팔', 하의 '반바지'로 표시됨", ["EXC-1"], steps="1. 평균 28.0℃ 설정함")
    b = _tc("TC_002", "1. 상의 '반팔', 하의 '반바지 또는 얇은 긴바지'로 표시됨", ["EXC-3"], steps="1. 평균 23.0℃ 설정함")
    a["테스트시나리오"] = "외출 구간 평균 기온 28℃ 이상일 때 VERY_HOT 옷차림 추천 결과 확인"
    b["테스트시나리오"] = "외출 구간 평균 기온 23℃ 이상 28℃ 미만일 때 HOT 옷차림 추천 결과 확인"
    dedupe_tc_list([a, b])
    assert b["dedupe_status"] == "UNIQUE"


def test_dedupe_keeps_same_case_with_different_input_numbers():
    from tc_core import dedupe_tc_list
    a = _tc("TC_010", "1. '낮과 밤의 기온 차가 커요.' 문구가 노출됨", ["EXC-15"], steps="1. 기온차 8.0℃로 설정함")
    b = _tc("TC_019", "1. '낮과 밤의 기온 차가 커요.' 문구가 노출되지 않음", ["EXC-15"], steps="1. 기온차 7.9℃로 설정함")
    a["테스트시나리오"] = b["테스트시나리오"] = "외출 구간 최고-최저 기온차 레이어링 안내 문구 노출 확인"
    dedupe_tc_list([a, b])
    assert b["dedupe_status"] == "UNIQUE"


def test_dedupe_still_flags_same_case_same_numbers():
    from tc_core import dedupe_tc_list
    a = _tc("TC_001", '1. "닉네임을 입력해주세요." 문구가 노출됨', ["EXC-1"])
    b = _tc("TC_002", '1. "닉네임을 입력해주세요." 문구가 노출됨', ["EXC-1"])
    dedupe_tc_list([a, b])
    assert b["dedupe_status"] == "POSSIBLE_DUPLICATE"
