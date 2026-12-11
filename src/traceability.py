"""
Requirement -> TestCondition -> TestCase 추적성 계산 (AutoTC 2.0, 2026-09-09).

augment_ticket_spec()이 만드는 "REQ-N." 텍스트를 구조화된 Requirement로 파싱하고,
condition_planner(v1)로 TestCondition을 만든 뒤 TC와 연결해 Coverage/GAP을 계산한다.

LLM 기반 조건 설계(자유서술형 분할 + TC 매핑)는 llm_condition_planner.py가 담당하고, 여기서는
그 매핑(condition_assignments)을 검증해 받아들이기만 한다.

범위 밖(의도적으로 하지 않는 것):
- 생성 파이프라인의 실패를 요구사항 단위로 정밀 추적하는 것(현재 생성은 REQ 단위가 아니라
  테스트유형 단위로 진행되므로 GENERATION_FAILED는 호출자가 명시적으로 넘겨준 경우에만 반영한다)
"""

import re
import unicodedata

from schemas import make_requirement
from condition_planner import plan_conditions

_REQ_ITEM_PATTERN = re.compile(
    # 다음 "REQ-N." 또는 다음 상위 섹션 번호("4. 보안...", "5. 확인이 필요한 질문" 등) 직전까지를
    # 이 요구사항의 본문으로 본다 — 해당 섹션에 REQ가 하나도 없어도(예: "4. 보안·권한: 해당 없음")
    # 앞선 REQ-N의 본문이 그 뒤 섹션 전체를 삼켜버리지 않게 하기 위함.
    # 2026-12-10: LLM이 "- REQ-2." / "**REQ-2.**"처럼 목록 기호·굵게 표시를 붙이면 다음 REQ 경계로 인식 못 해
    # REQ-2가 REQ-1 본문에 합쳐지던 버그(근거 대조·추적성에서 REQ가 통째로 빠짐) → 앞뒤 기호 허용.
    r"REQ-(\d+)\.\**\s*(.+?)(?=\n\s*(?:[-*•]\s*)?\**\s*REQ-\d+\.|\n\s*\d+\.\s|\Z)", re.DOTALL
)
_CLARIFICATION_HEADER_PATTERN = re.compile(
    r"확인이\s*필요한\s*질문[^\n]*\n"
)
_LEADING_MARKER_PATTERN = re.compile(r"^\s*(?:[-*・]|\d+[.)])\s*")


# ── REQ 원문 근거 대조 (2026-12-10) ─────────────────────────────────
# REQ-N은 원문이 아니라 augment 단계에서 LLM이 쓴 문장이다. 12-10 재측정에서 삭제된 TC 12개 중 9개가
# 지어낸 REQ(보안·권한 거부·조회 실패 처리 등)를 근거로 달고 Quality Gate를 PASS로 통과했다.
# → REQ마다 원문 인용(근거: "...")을 받고, 인용이 원문에 실제로 있는지 대조한다. 의미 판단은 하지 않고
#   "원문에 그 문장이 있나"만 본다 — 인용을 그럴듯하게 바꿔 쓰면 확인 안 된 것으로 처리된다(보수적).
# 인용 안에 원문의 따옴표가 또 들어가는 경우가 많아(""새 정산 시작하기" → ...") 따옴표 짝으로 자르지 않고
# "근거:" 뒤부터 마지막 닫는 괄호까지를 통째로 읽는다(따옴표·문장부호는 비교 때 어차피 무시됨).
_REQ_QUOTE_START = re.compile(r"근거\s*[:：]\s*")
_ELLIPSIS_PATTERN = re.compile(r"…|\.{3,}")
# 정규화 후 이보다 짧은 인용은 근거로 보지 않는다("금액" 같은 단어 하나는 원문 어디에나 있음)
_MIN_QUOTE_CHARS = 6


def _normalize_for_quote_match(text: str) -> str:
    """문자·숫자만 남긴다(공백·문장부호·따옴표·표 기호·마크다운 차이는 무시)."""
    text = unicodedata.normalize("NFKC", text or "")
    return "".join(ch for ch in text if ch.isalnum())


def find_unverified_requirements(augmented_spec: str, source_text: str) -> set:
    """원문 인용이 없거나, 인용이 원문에서 확인되지 않는 REQ 번호 집합을 돌려준다.

    source_text가 비어 있으면 대조할 수 없으므로 빈 집합(기존 동작 유지).
    인용에 "…"가 있으면 조각마다 원문에 있어야 한다.
    """
    normalized_source = _normalize_for_quote_match(source_text)
    if not normalized_source:
        return set()

    unverified = set()
    for match in _REQ_ITEM_PATTERN.finditer(augmented_spec or ""):
        req_id, body = f"REQ-{match.group(1)}", match.group(2)
        start = _REQ_QUOTE_START.search(body)
        if not start:
            unverified.add(req_id)
            continue
        quote = re.sub(r"\)\s*$", "", body[start.end():].strip())
        # 줄바꿈이 백슬래시+n 두 글자로 들어온 경우 — 'n'이 영문자로 남아 원문과 안 맞던 버그(12-10 EOLMA-02)
        quote = quote.replace("\\n", " ")
        fragments = [_normalize_for_quote_match(f) for f in _ELLIPSIS_PATTERN.split(quote)]
        fragments = [f for f in fragments if f]
        verified = (
            bool(fragments)
            and fragments != ["추론"]
            and sum(len(f) for f in fragments) >= _MIN_QUOTE_CHARS
            and all(f in normalized_source for f in fragments)
        )
        if not verified:
            unverified.add(req_id)
    return unverified


def parse_requirements(augmented_spec: str, source_id: str, source_text: str = "") -> list:
    """augmented_spec 텍스트에서 REQ-N 항목과 "확인이 필요한 질문" 섹션을 Requirement로 파싱한다.

    REQ-N 항목은 status="OK"(명시적 요구사항), 확인이 필요한 질문 섹션은
    status="NEEDS_CLARIFICATION"(아직 정책이 확정되지 않음)으로 분리한다.
    source_text(원문)를 주면 원문 인용이 확인되지 않는 REQ는 status="NEEDS_CLARIFICATION",
    source_type="INFERRED_REQUIREMENT"로 낮춘다(2026-12-10).
    """
    requirements = []
    unverified = find_unverified_requirements(augmented_spec, source_text)

    for match in _REQ_ITEM_PATTERN.finditer(augmented_spec or ""):
        num, text = match.group(1), match.group(2).strip()
        if not text:
            continue
        inferred = f"REQ-{num}" in unverified
        requirements.append(
            make_requirement(
                requirement_id=f"REQ-{num}",
                source_id=source_id,
                original_text=text,
                status="NEEDS_CLARIFICATION" if inferred else "OK",
                source_type="INFERRED_REQUIREMENT" if inferred else "EXPLICIT_REQUIREMENT",
            )
        )

    header_match = _CLARIFICATION_HEADER_PATTERN.search(augmented_spec or "")
    if header_match:
        block = augmented_spec[header_match.end():].strip()
        if block and block != "없음":
            idx = 0
            for line in block.split("\n"):
                line = _LEADING_MARKER_PATTERN.sub("", line).strip()
                if not line or line == "없음":
                    continue
                idx += 1
                requirements.append(
                    make_requirement(
                        requirement_id=f"CLARIFY-{idx}",
                        source_id=source_id,
                        original_text=line,
                        status="NEEDS_CLARIFICATION",
                        source_type="POLICY_GAP",
                    )
                )

    return requirements


def build_conditions(requirements: list) -> list:
    """요구사항마다 condition_planner.plan_conditions()로 TestCondition을 만든다.

    명시적 숫자 범위(예: "8자 이상 20자 이하")가 파싱되면 요구사항 1개가 BELOW_MIN/MIN/MAX/
    ABOVE_MAX 조건 4개로 분할된다. 그 외(자유서술형, 미확정 정책)는 조건 1개로 남는다 —
    규칙에 안 걸리는 문장에서 경계값을 임의로 추론하지 않는다(condition_planner.py 참고).
    """
    conditions = []
    for req in requirements:
        conditions.extend(plan_conditions(req))
    return conditions


def _boundary_value_mentioned(condition: dict, text_blob: str) -> bool:
    """조건의 경계값(정수)이 TC 텍스트에 리터럴로 등장하는지 확인한다 (숫자 매칭만, 의미 추론 없음)."""
    boundary = condition.get("boundary")
    if not boundary:
        return False
    value = str(boundary["value"])
    return re.search(rf"(?<!\d){re.escape(value)}(?!\d)", text_blob) is not None


def _resolve_condition_id(
    tc: dict, valid_refs: list, conditions_by_req: dict, condition_assignments: dict | None = None
) -> str | None:
    """TC가 정확히 어느 조건에 해당하는지 결정한다.

    - condition_assignments(llm_condition_planner가 만든 {tc_id: condition_id})가 있으면 먼저 쓰되,
      그 조건이 TC가 실제로 참조한 요구사항 소속일 때만 받아들인다 — LLM이 엉뚱한 요구사항의
      조건에 붙인 경우는 버리고 아래 규칙 기반 판정으로 넘어간다.
    - 요구사항이 조건 1개(자유서술형/미확정)로만 매핑돼 있으면 참조만으로 충분히 결정되므로
      기존과 동일하게 자동 연결한다(기존 단순 requirement 흐름 유지).
    - 요구사항이 경계값 조건 여러 개로 분할돼 있으면 requirement_refs만으로는 어느 경계값인지
      알 수 없다 — TC 텍스트에 그 경계값이 리터럴 숫자로 등장할 때만 연결하고, 등장하는 값이
      0개거나 2개 이상(모호)이면 임의로 추론하지 않고 연결하지 않는다.
    """
    assigned = (condition_assignments or {}).get(tc.get("tc_id"))
    if assigned:
        for req_id in valid_refs:
            if any(c["condition_id"] == assigned for c in conditions_by_req.get(req_id, [])):
                return assigned

    text_blob = " ".join(
        str(tc.get(f, "")) for f in ("테스트시나리오", "사전조건", "테스트단계", "기대결과")
    )
    for req_id in valid_refs:
        candidates = conditions_by_req.get(req_id, [])
        if len(candidates) == 1:
            return candidates[0]["condition_id"]
        matches = [c for c in candidates if _boundary_value_mentioned(c, text_blob)]
        if len(matches) == 1:
            return matches[0]["condition_id"]
    return None


def assignments_from_condition_refs(tc_list: list, conditions: list) -> dict:
    """TC가 직접 인용한 condition_refs를 {tc_id: condition_id}로 바꾼다 (2026-12-11, Phase 1c).

    조건을 TC보다 먼저 설계해 TC 프롬프트에 넣으면 TC가 조건 번호를 직접 단다. 인용은 믿지 않고
    "있는 조건인가 + TC가 참조한 요구사항 소속인가"만 확인한다. 통과 못 한 번호는 TC의
    invalid_condition_refs에 남기고 버린다(TC는 지우지 않음). 여러 개를 인용하면 첫 유효 번호를 쓴다 —
    TC 1개 = 검증 목적 1개 원칙상 조건도 1개가 정상이다.
    """
    req_of_condition = {c["condition_id"]: c["requirement_id"] for c in conditions}
    assignments = {}
    for tc in tc_list:
        refs = tc.get("condition_refs") if isinstance(tc.get("condition_refs"), list) else []
        req_refs = set(tc.get("requirement_refs") or [])
        valid = [r for r in refs if req_of_condition.get(r) in req_refs]
        tc["invalid_condition_refs"] = [r for r in refs if r not in valid]
        if valid and tc.get("tc_id"):
            assignments[tc["tc_id"]] = valid[0]
    return assignments


def link_test_cases(
    conditions: list,
    requirements: list,
    tc_list: list,
    generation_failed_requirement_ids: set | None = None,
    condition_assignments: dict | None = None,
) -> tuple:
    """TC의 requirement_refs를 검증하고 condition_id를 부여한 뒤, 조건별 Coverage 상태를 갱신한다.

    conditions/tc_list를 제자리에서 갱신하고 (조건_id, TC 리스트, invalid_references)를 반환한다.
    dedupe_tc_list처럼 물리 삭제는 하지 않는다 — 여기서도 TC를 지우지 않는다.
    """
    generation_failed_requirement_ids = generation_failed_requirement_ids or set()
    valid_req_ids = {r["requirement_id"] for r in requirements}
    conditions_by_req: dict = {}
    for c in conditions:
        conditions_by_req.setdefault(c["requirement_id"], []).append(c)
    invalid_references = []

    for tc in tc_list:
        refs = tc.get("requirement_refs") or []
        valid_refs = [r for r in refs if r in valid_req_ids]
        invalid_refs = [r for r in refs if r not in valid_req_ids]

        for ref in invalid_refs:
            invalid_references.append({"tc_id": tc.get("tc_id"), "requirement_id": ref})

        tc["condition_id"] = _resolve_condition_id(
            tc, valid_refs, conditions_by_req, condition_assignments
        )
        tc["invalid_requirement_refs"] = invalid_refs

    for condition in conditions:
        if condition["status"] == "NEEDS_CLARIFICATION":
            continue  # 정책 미확정 — TC 유무와 무관하게 유지

        covering = [
            tc for tc in tc_list
            if tc.get("condition_id") == condition["condition_id"]
            and tc.get("quality_status") != "REJECT"
        ]
        if covering:
            condition["status"] = "COVERED"
        elif condition["requirement_id"] in generation_failed_requirement_ids:
            condition["status"] = "GENERATION_FAILED"
        else:
            condition["status"] = "MISSING_TC"

    return conditions, tc_list, invalid_references


def compute_coverage_report(conditions: list, invalid_references: list | None = None) -> dict:
    """조건별 상태 집계. Requirement 하나에 TC 하나 연결됐다고 완전 커버는 아니라는 원칙은
    P1의 정밀 조건 분할(경계/상태 세분화)이 붙어야 의미가 생긴다 — 여기서는 최소 집계만 한다.
    """
    from schemas import CONDITION_STATUSES

    by_status = {status: 0 for status in CONDITION_STATUSES}
    for condition in conditions:
        by_status[condition["status"]] += 1

    return {
        "total_conditions": len(conditions),
        "by_status": by_status,
        "invalid_references": invalid_references or [],
    }


def is_generation_complete(tc_list: list) -> bool:
    """TC가 0건이면(생성 실패/한도 초과 등) 조용히 성공으로 넘어가지 않도록 명시적으로 False를 반환한다."""
    return len(tc_list) > 0
