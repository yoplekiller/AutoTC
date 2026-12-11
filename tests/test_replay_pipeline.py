"""기획서 1개 파이프라인 전체를 LLM 없이 재생 (2026-12-10, Phase 1 기반).

이후 Phase 1 변경(원문 투입, 조건 선설계 등)이 파이프라인 연결을 깨뜨리지 않는지 확인하는 안전망.
데모 기획서(specs/demo, 미공개)는 쓰지 않고 작은 합성 기획서를 쓴다.
"""

from fakes import ReplayClient
from generate_tc_from_spec import process_spec
from llm_usage import UsageTracker, build_usage_report

SPEC = """# 닉네임 설정

## 3. 입력값 유효성 규칙
- 닉네임은 2자 이상 10자 이하
- 빈 값으로 저장하면 "닉네임을 입력해주세요." 문구 노출
"""

AUGMENT = """1. 기능 목적
닉네임 설정
2. 주요 기능 요구사항
REQ-1. 닉네임은 2자 이상 10자 이하로 저장된다 (근거: "닉네임은 2자 이상 10자 이하")
3. 예외/비정상 케이스
REQ-2. 빈 값 저장 시 오류 문구 노출 (근거: "빈 값으로 저장하면 "닉네임을 입력해주세요." 문구 노출")
REQ-3. 닉네임에 욕설이 있으면 차단된다 (근거: 추론)
4. 보안·권한 고려사항
해당 없음
5. 확인이 필요한 질문
- 공백만 입력한 경우의 처리 기준
"""


def _tc(tc_id, scenario, expected, refs):
    return {
        "tc_id": tc_id, "대분류": "닉네임", "테스트시나리오": scenario, "사전조건": "1. 설정 화면이 열려 있음",
        "테스트단계": "1. 값을 입력함 2. 저장을 누름", "기대결과": expected, "우선순위": "High", "위험도": "High",
        "requirement_refs": refs, "requirement_status": "OK", "execution_type": "MANUAL",
        "quality_status": "PASS", "quality_reason": "근거 있음",
    }


RESPONSES = {
    "augment": AUGMENT,
    "plan": {"기능": 1, "예외처리": 2},
    "tc:기능": [_tc("TC_001", "2자 닉네임 저장", "1. 닉네임이 저장됨", ["REQ-1"])],
    "tc:예외처리": [
        _tc("TC_002", "빈 값 저장", "1. \"닉네임을 입력해주세요.\" 문구가 노출됨", ["REQ-2"]),
        _tc("TC_003", "욕설 닉네임 저장", "1. 저장이 차단됨", ["REQ-3"]),
    ],
    # condition 단계는 응답 없음 → "{}" → 규칙 기반 조건으로 폴백
}


def _run():
    tracker = UsageTracker(ReplayClient(RESPONSES))
    result = process_spec(tracker, SPEC, "SPEC-TEST")
    return tracker, result


def test_replay_pipeline_produces_tcs_requirements_and_coverage():
    _, result = _run()
    assert [tc["tc_id"] for tc in result["test_cases"]] == ["TC_001", "TC_002", "TC_003"]
    req_ids = [r["requirement_id"] for r in result["requirements"]]
    assert req_ids == ["REQ-1", "REQ-2", "REQ-3", "CLARIFY-1"]
    assert result["coverage_report"]["total_conditions"] >= 4
    assert result["spec_cases"] == []  # 합성 기획서에 예외 절 없음 → 빈 목록(실패 아님)
    assert result["out_of_scope"] == []


def test_replay_pipeline_downgrades_tc_based_only_on_inferred_req():
    _, result = _run()
    by_id = {tc["tc_id"]: tc for tc in result["test_cases"]}
    assert by_id["TC_003"]["quality_status"] == "REVIEW"
    assert by_id["TC_001"]["quality_status"] == "PASS"
    inferred = {r["requirement_id"] for r in result["requirements"] if r["source_type"] == "INFERRED_REQUIREMENT"}
    assert inferred == {"REQ-3"}


def test_replay_pipeline_tags_every_call_with_a_stage():
    tracker, _ = _run()
    stages = [c["stage"] for c in tracker.calls]
    # 2026-12-11 Phase 1c: 조건 설계가 TC 생성 뒤 → 앞으로 옮겨짐(전: augment, plan, tc..., condition...)
    assert stages[:5] == ["augment", "condition:refine", "plan", "tc:기능", "tc:예외처리"]
    assert all(s.startswith("condition") for s in stages[5:])
    assert "unknown" not in stages
    report = build_usage_report(tracker.calls, "gemini", "gemini-3.8-flash",
                                {"krw_per_usd": 1400, "models": {"gemini:gemini-3.8-flash": [
                                    {"effective_from": "2026-01-01", "input_per_1m": 0.75, "output_per_1m": 3.75}]}},
                                on_date="2026-12-10")
    assert report["summary"]["calls"] == len(tracker.calls)
    assert report["summary"]["cost_usd"] > 0
