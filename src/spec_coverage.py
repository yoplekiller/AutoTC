"""
TC가 인용한 기획서 예외 케이스(EXC-n)를 원문 앵커로 검증하고, 원문 기준 커버리지를 센다 (2026-12-10, Phase 1b).

왜: 12-10 측정에서 예외 케이스 커버는 60%였고, 코드 지표(REQ→조건)는 REQ가 요약 단계에서 줄어들면
누락을 못 봤다. 규칙만으로 "이 TC가 이 케이스를 다룬다"를 판정하면 수작업과 2~6개씩 어긋났다(1a 기록).
그래서 TC가 케이스 번호를 직접 인용하게 하고(spec_case_refs), 코드는 인용이 맞는지만 확인한다.

검증 규칙(의미 판단 없음):
- 케이스 기대 동작 쪽(→ 뒤)의 따옴표 문구: TC 기대결과가 문구·표시를 검증하는데 원문 문구가 하나도 없으면
  PASS → REVIEW (기획서 문구를 "오류 문구가 노출됨"처럼 뭉개는 패턴 5 대응). 기대 동작이 여럿인 케이스를
  TC 여러 개로 나눠 문구가 아닌 쪽만 검증하는 TC는 통과(4개 측정에서 OMIP-03 TC_013 오탐 후 수정).
- 케이스에 숫자가 있으면 그중 하나 이상이 TC 본문에 있어야 한다. 없으면 표시만 한다(강등 안 함 —
  "UV 2/3/7…"처럼 한 케이스를 여러 TC로 나누면 TC마다 숫자 일부만 갖는 게 정상이라).
- "확인 필요" 케이스(OPEN_QUESTION)를 근거로 단 TC는 기대결과를 지어낸 것이므로 PASS → REVIEW.
- TC는 지우지 않는다(AGENTS.md 규칙 5).
"""

import re

from spec_parser import extract_numbers, extract_quotes, normalize_text

_TC_TEXT_FIELDS = ("테스트시나리오", "사전조건", "테스트단계", "기대결과")
_MESSAGE_WORDS = re.compile(r"문구|메시지|안내|토스트|팝업|다이얼로그|오류")


def _as_ref_list(value) -> list:
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


def _downgrade(tc: dict, reason: str) -> None:
    if tc.get("quality_status") == "PASS":
        tc["quality_status"] = "REVIEW"
    tc["quality_reason"] = (tc.get("quality_reason") + " / " if tc.get("quality_reason") else "") + reason


def check_case_ref(tc: dict, case: dict) -> str:
    """VERIFIED / UNANCHORED(검증할 숫자·문구 없음) / QUOTE_MISMATCH / NUMBER_MISMATCH / OPEN_QUESTION."""
    if case["status"] == "OPEN_QUESTION":
        return "OPEN_QUESTION"
    expected_quotes = extract_quotes(case.get("expected", ""))
    numbers = case.get("numbers") or []
    if not expected_quotes and not numbers:
        return "UNANCHORED"
    tc_expected_raw = str(tc.get("기대결과", ""))
    tc_expected = normalize_text(tc_expected_raw)
    # 문구를 검증한다고 하면서(문구·메시지·안내) 원문 문구가 하나도 없으면 뭉갠 것.
    # 기대 동작이 여럿인 케이스를 TC 여러 개로 나눈 경우(예: '표시 "5 · 보통", 양산 없음' 중 양산만 검증)는 정상.
    if expected_quotes and not any(normalize_text(q) in tc_expected for q in expected_quotes)             and _MESSAGE_WORDS.search(tc_expected_raw):
        return "QUOTE_MISMATCH"
    if numbers:
        tc_numbers = set(extract_numbers(" ".join(str(tc.get(f, "")) for f in _TC_TEXT_FIELDS)))
        if not tc_numbers.intersection(numbers):
            return "NUMBER_MISMATCH"
    return "VERIFIED"


def verify_spec_case_refs(tc_list: list, spec_cases: list) -> list:
    """TC마다 spec_case_refs를 정규화하고 인용 검증 결과(spec_case_checks)를 단다. 제자리 갱신 후 반환."""
    by_id = {c["case_id"]: c for c in spec_cases or []}
    for tc in tc_list:
        refs = _as_ref_list(tc.get("spec_case_refs"))
        tc["spec_case_refs"] = refs
        checks = {}
        for ref in refs:
            case = by_id.get(ref)
            checks[ref] = check_case_ref(tc, case) if case else "INVALID_REFERENCE"
        tc["spec_case_checks"] = checks

        quote_bad = [r for r, s in checks.items() if s == "QUOTE_MISMATCH"]
        if quote_bad:
            _downgrade(tc, f"기획서 예외 케이스({', '.join(quote_bad)})의 문구가 기대결과에 원문 그대로 없음 — 규칙 기반 자동 강등")
        open_q = [r for r, s in checks.items() if s == "OPEN_QUESTION"]
        if open_q:
            tc["requirement_status"] = "NEEDS_CLARIFICATION"
            _downgrade(tc, f"기획서에서 처리 방식이 '확인 필요'인 케이스({', '.join(open_q)})에 기대결과를 정함 — 규칙 기반 자동 강등")
    return tc_list


def compute_spec_case_coverage(spec_cases: list, tc_list: list) -> dict:
    """케이스별 상태와 집계. REJECT TC와 중복 후보는 커버로 세지 않는다.

    COVERED: 인용 검증 통과 TC 있음 / CLAIMED_UNANCHORED: 인용은 있으나 검증할 앵커가 없음 /
    CLAIMED_MISMATCH: 인용했지만 숫자·문구가 안 맞음 / MISSING: 인용한 TC 없음 / OPEN_QUESTION: 기획 확인 필요
    """
    usable = [tc for tc in tc_list
              if tc.get("quality_status") != "REJECT" and tc.get("dedupe_status") != "POSSIBLE_DUPLICATE"]
    cases_out = []
    for case in spec_cases or []:
        if case["status"] == "OPEN_QUESTION":
            status, tc_ids = "OPEN_QUESTION", []
        else:
            results = [(tc.get("tc_id"), (tc.get("spec_case_checks") or {}).get(case["case_id"])) for tc in usable]
            results = [(tid, s) for tid, s in results if s]
            tc_ids = [tid for tid, _ in results]
            states = {s for _, s in results}
            if "VERIFIED" in states:
                status = "COVERED"
            elif "UNANCHORED" in states:
                status = "CLAIMED_UNANCHORED"
            elif states:
                status = "CLAIMED_MISMATCH"
            else:
                status = "MISSING"
        cases_out.append({"case_id": case["case_id"], "number": case["number"], "text": case["text"],
                          "status": status, "tc_ids": tc_ids})

    counts = {s: 0 for s in ("COVERED", "CLAIMED_UNANCHORED", "CLAIMED_MISMATCH", "MISSING", "OPEN_QUESTION")}
    for c in cases_out:
        counts[c["status"]] += 1
    specified = len(cases_out) - counts["OPEN_QUESTION"]
    claimed = counts["COVERED"] + counts["CLAIMED_UNANCHORED"]
    return {
        "total_cases": len(cases_out),
        "specified_cases": specified,
        "by_status": counts,
        # 인용 기준 커버(앵커 없는 케이스는 인용을 믿음) / 앵커 검증까지 통과한 것만
        "coverage_ratio": round(claimed / specified, 3) if specified else None,
        "verified_ratio": round(counts["COVERED"] / specified, 3) if specified else None,
        "missing_case_ids": [c["case_id"] for c in cases_out if c["status"] in ("MISSING", "CLAIMED_MISMATCH")],
        "cases": cases_out,
    }
