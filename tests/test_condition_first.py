"""Phase 1c — 조건을 TC보다 먼저 설계하고, 유형별 TC 단계에 조건 목록을 넣는다 (2026-12-11).

LLM 없이 확인하는 것:
- TC 프롬프트에 조건 목록이 들어가는가(유형별 생성은 그대로)
- TC가 인용한 condition_refs 중 유효한 것만 조건 연결에 쓰이는가(없는 조건·남의 요구사항 조건은 버림)
- 파이프라인 순서: 조건 설계가 플랜·TC 단계보다 먼저 호출되는가
"""

from fakes import ReplayClient
from generate_tc_from_spec import process_spec
from llm_usage import UsageTracker
from schemas import make_test_condition
from tc_core import _condition_block, sanitize_tc
from traceability import assignments_from_condition_refs


def _cond(cid, req, purpose, planning="LLM_INFERRED", status="MISSING_TC"):
    return make_test_condition(condition_id=cid, requirement_id=req, purpose=purpose,
                               status=status, planning_status=planning)


CONDS = [
    _cond("COND-REQ-1-L1", "REQ-1", "2자 닉네임 저장 성공"),
    _cond("COND-REQ-1-L2", "REQ-1", "11자 닉네임 저장 거부"),
    _cond("COND-REQ-2", "REQ-2", "빈 값 저장 시 오류 문구", planning="CONDITION_PLANNING_UNRESOLVED"),
    _cond("COND-CLARIFY-1", "CLARIFY-1", "공백만 입력한 경우", planning="CONDITION_PLANNING_UNRESOLVED",
          status="NEEDS_CLARIFICATION"),
]


def test_condition_block_lists_conditions_and_marks_open_questions():
    block = _condition_block(CONDS)
    assert "COND-REQ-1-L1" in block and "COND-REQ-2" in block
    assert "condition_refs" in block
    # 정책 미확정 조건은 기대결과를 정하지 말라는 표시와 함께 넣는다
    line = next(ln for ln in block.splitlines() if "COND-CLARIFY-1" in ln)
    assert "확인 필요" in line


def test_condition_block_empty_without_conditions():
    assert _condition_block([]) == ""
    assert _condition_block(None) == ""


def test_sanitize_tc_normalizes_condition_refs():
    tc = sanitize_tc({"테스트시나리오": "a", "기대결과": "1. 됨", "condition_refs": [" COND-REQ-2 ", ""]}, "기능", 1)
    assert tc["condition_refs"] == ["COND-REQ-2"]
    tc = sanitize_tc({"테스트시나리오": "a", "기대결과": "1. 됨", "condition_refs": "COND-REQ-2"}, "기능", 2)
    assert tc["condition_refs"] == []


def test_assignments_keep_only_valid_condition_refs():
    tcs = [
        {"tc_id": "TC_001", "requirement_refs": ["REQ-1"], "condition_refs": ["COND-REQ-1-L2"]},
        # 없는 조건 번호 → 버림
        {"tc_id": "TC_002", "requirement_refs": ["REQ-1"], "condition_refs": ["COND-REQ-9-L1"]},
        # 참조하지 않은 요구사항의 조건 → 버림
        {"tc_id": "TC_003", "requirement_refs": ["REQ-2"], "condition_refs": ["COND-REQ-1-L1"]},
        {"tc_id": "TC_004", "requirement_refs": ["REQ-2"], "condition_refs": []},
    ]
    assignments = assignments_from_condition_refs(tcs, CONDS)
    assert assignments == {"TC_001": "COND-REQ-1-L2"}
    assert tcs[1]["invalid_condition_refs"] == ["COND-REQ-9-L1"]
    assert tcs[2]["invalid_condition_refs"] == ["COND-REQ-1-L1"]
    assert tcs[0]["invalid_condition_refs"] == []


SPEC = """# 닉네임 설정

## 3. 입력값 유효성 규칙
- 닉네임은 영문·한글로 저장된다
- 빈 값으로 저장하면 "닉네임을 입력해주세요." 문구 노출
"""

AUGMENT = """1. 기능 목적
닉네임 설정
2. 주요 기능 요구사항
REQ-1. 닉네임은 영문·한글로 저장된다 (근거: "닉네임은 영문·한글로 저장된다")
3. 예외/비정상 케이스
REQ-2. 빈 값 저장 시 오류 문구 노출 (근거: "빈 값으로 저장하면 "닉네임을 입력해주세요." 문구 노출")
4. 보안·권한 고려사항
해당 없음
5. 확인이 필요한 질문
없음
"""


def _tc(tc_id, scenario, expected, refs, cond_refs):
    return {
        "tc_id": tc_id, "대분류": "닉네임", "테스트시나리오": scenario, "사전조건": "1. 설정 화면이 열려 있음",
        "테스트단계": "1. 값을 입력함", "기대결과": expected, "우선순위": "High", "위험도": "High",
        "requirement_refs": refs, "condition_refs": cond_refs, "requirement_status": "OK",
        "execution_type": "MANUAL", "quality_status": "PASS", "quality_reason": "근거 있음",
    }


RESPONSES = {
    "augment": AUGMENT,
    "condition:refine": {"conditions": {
        "REQ-1": [{"purpose": "한글 닉네임 저장"}, {"purpose": "영문 닉네임 저장"}],
        "REQ-2": [{"purpose": "빈 값 저장 시 문구 노출"}],
    }},
    "plan": {"기능": 2, "예외처리": 1},
    "tc:기능": [
        _tc("TC_001", "한글 닉네임 저장", "1. 저장됨", ["REQ-1"], ["COND-REQ-1-L1"]),
        _tc("TC_002", "영문 닉네임 저장", "1. 저장됨", ["REQ-1"], ["COND-REQ-1-L2"]),
    ],
    "tc:예외처리": [
        _tc("TC_003", "빈 값 저장", "1. \"닉네임을 입력해주세요.\" 문구가 노출됨", ["REQ-2"], ["COND-REQ-2-L1"]),
    ],
}


def _run():
    client = ReplayClient(RESPONSES)
    tracker = UsageTracker(client)
    return client, tracker, process_spec(tracker, SPEC, "SPEC-1C", condition_first=True)


def test_conditions_are_planned_before_plan_and_tc_stages():
    _, tracker, _ = _run()
    stages = [c["stage"] for c in tracker.calls]
    assert stages[:3] == ["augment", "condition:refine", "plan"]
    # TC가 전부 조건을 인용했으므로 사후 매핑 호출(condition:assign)은 필요 없다
    assert "condition:assign" not in stages


def test_tc_prompts_include_planned_conditions():
    client, _, _ = _run()
    tc_prompts = [r["messages"][-1]["content"] for r in client.requests if r["stage"].startswith("tc:")]
    assert tc_prompts and all("COND-REQ-1-L1" in p and "COND-REQ-2-L1" in p for p in tc_prompts)


def test_condition_first_is_off_by_default():
    client = ReplayClient(RESPONSES)
    tracker = UsageTracker(client)
    process_spec(tracker, SPEC, "SPEC-1C")
    stages = [c["stage"] for c in tracker.calls]
    assert stages[:2] == ["augment", "plan"]
    tc_prompts = [r["messages"][-1]["content"] for r in client.requests if r["stage"].startswith("tc:")]
    assert all("테스트 조건 목록" not in p for p in tc_prompts)


def test_cited_conditions_are_linked_and_covered():
    _, _, result = _run()
    by_id = {tc["tc_id"]: tc for tc in result["test_cases"]}
    assert by_id["TC_001"]["condition_id"] == "COND-REQ-1-L1"
    assert by_id["TC_002"]["condition_id"] == "COND-REQ-1-L2"
    assert by_id["TC_003"]["condition_id"] == "COND-REQ-2-L1"
    assert result["coverage_report"]["by_status"]["COVERED"] == 3
    assert result["coverage_report"]["by_status"]["MISSING_TC"] == 0
