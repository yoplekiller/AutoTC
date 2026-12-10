"""REQ 원문 근거 대조 (2026-12-10).

12-10 10개 재측정에서 삭제된 TC 12개 중 9개가 도구 Quality Gate를 PASS로 통과했다.
TC는 REQ 번호를 근거로 달았지만, 그 REQ 자체를 기획서 보완 단계(augment)에서 LLM이 지어냈기 때문
(예: EOLMA-03 REQ-8 "토스 사용자 식별자 기반 데이터 격리", MGMK-03 REQ-9 "권한 거부 시 설정 안내").
→ REQ마다 원문 인용(근거)을 받고, 인용이 원문에 실제로 있는지 코드로 대조한다.
"""

from tc_core import apply_req_source_check
from traceability import find_unverified_requirements, parse_requirements

SOURCE = """## 3. 입력값 유효성 규칙

| 항목 | 규칙 | 오류 문구 |
|---|---|---|
| 항목명 | 공백 제외 1자 이상 | "항목명을 입력해주세요." |
| 금액 | 1원 이상 | "금액은 1원 이상 입력해주세요." |

## 4. 핵심 정책

- 합계 = 모든 고정비 항목 금액의 단순 합
- 고정비 항목 목록 자체는 저장되어 다음 진입 시에도 유지된다
"""

AUGMENTED = """2. 주요 기능 요구사항
REQ-1. 합계 계산: 모든 항목 금액을 더해 표시한다 (근거: "합계 = 모든 고정비 항목 금액의 단순 합")
REQ-2. 목록 유지: 다시 들어와도 목록이 유지된다 (근거: "고정비 항목 목록 자체는 저장되어   다음 진입 시에도 유지된다.")
REQ-3. 금액 검증: 0원이면 오류 (근거: “금액은 1원 이상 입력해주세요”)

3. 예외/비정상 케이스
REQ-4. 네트워크 오류 시 재시도 안내를 표시한다 (근거: 추론)
REQ-5. 항목명은 최대 20자까지 입력된다 (근거: "항목명은 최대 20자")

4. 보안·권한 고려사항
REQ-6. 타 사용자 데이터 격리가 보장되어야 한다

5. 확인이 필요한 질문
- 항목 개수 상한이 있는가?
"""


# ── 원문 대조 ──────────────────────────────────────────────


def test_quote_found_in_source_is_verified():
    unverified = find_unverified_requirements(AUGMENTED, SOURCE)
    assert "REQ-1" not in unverified


def test_quote_matches_ignoring_whitespace_punctuation_and_quote_style():
    # 공백 여러 칸, 끝 마침표, 둥근 따옴표, 원문의 표 안 따옴표 — 문자·숫자가 같으면 같은 문장으로 본다
    unverified = find_unverified_requirements(AUGMENTED, SOURCE)
    assert "REQ-2" not in unverified
    assert "REQ-3" not in unverified


def test_inferred_label_is_unverified():
    assert "REQ-4" in find_unverified_requirements(AUGMENTED, SOURCE)


def test_quote_not_in_source_is_unverified():
    # 인용 형식은 갖췄지만 원문에 없는 문장(지어낸 인용)
    assert "REQ-5" in find_unverified_requirements(AUGMENTED, SOURCE)


def test_missing_quote_is_unverified():
    assert "REQ-6" in find_unverified_requirements(AUGMENTED, SOURCE)


def test_too_short_quote_is_unverified():
    # "금액" 같은 단어 하나는 원문 어디에나 있어 근거가 못 된다
    aug = 'REQ-1. 금액을 검증한다 (근거: "금액")\n'
    assert "REQ-1" in find_unverified_requirements(aug, SOURCE)


def test_quote_with_ellipsis_needs_every_fragment():
    ok = 'REQ-1. 목록 저장 (근거: "고정비 항목 목록 자체는 … 다음 진입 시에도 유지된다")\n'
    bad = 'REQ-1. 목록 저장 (근거: "고정비 항목 목록 자체는 … 서버에 백업된다")\n'
    assert find_unverified_requirements(ok, SOURCE) == set()
    assert find_unverified_requirements(bad, SOURCE) == {"REQ-1"}


def test_no_source_text_skips_check():
    # 원문이 없으면 대조할 수 없으므로 아무것도 표시하지 않는다(기존 동작 유지)
    assert find_unverified_requirements(AUGMENTED, "") == set()


# ── Requirement 파싱에 반영 ─────────────────────────────────


def test_parse_requirements_marks_unverified_as_inferred():
    reqs = {r["requirement_id"]: r for r in parse_requirements(AUGMENTED, "SPEC-X", source_text=SOURCE)}
    assert reqs["REQ-1"]["status"] == "OK"
    assert reqs["REQ-1"]["source_type"] == "EXPLICIT_REQUIREMENT"
    assert reqs["REQ-6"]["status"] == "NEEDS_CLARIFICATION"
    assert reqs["REQ-6"]["source_type"] == "INFERRED_REQUIREMENT"


def test_parse_requirements_without_source_keeps_old_behavior():
    reqs = parse_requirements(AUGMENTED, "SPEC-X")
    assert all(r["status"] == "OK" for r in reqs if r["requirement_id"].startswith("REQ-"))


# ── TC Quality Gate 강등 ────────────────────────────────────


def _tc(refs, status="PASS"):
    return {
        "tc_id": "TC_001",
        "requirement_refs": refs,
        "requirement_status": "OK",
        "quality_status": status,
        "quality_reason": "",
    }


def test_tc_citing_only_unverified_reqs_is_downgraded():
    tc = apply_req_source_check([_tc(["REQ-6"])], {"REQ-4", "REQ-5", "REQ-6"})[0]
    assert tc["requirement_status"] == "NEEDS_CLARIFICATION"
    assert tc["quality_status"] == "REVIEW"
    assert "원문" in tc["quality_reason"]
    assert tc["unverified_requirement_refs"] == ["REQ-6"]


def test_tc_with_at_least_one_verified_req_is_kept():
    tc = apply_req_source_check([_tc(["REQ-1", "REQ-6"])], {"REQ-6"})[0]
    assert tc["requirement_status"] == "OK"
    assert tc["quality_status"] == "PASS"
    assert tc["unverified_requirement_refs"] == ["REQ-6"]


def test_reject_is_not_upgraded():
    tc = apply_req_source_check([_tc(["REQ-6"], status="REJECT")], {"REQ-6"})[0]
    assert tc["quality_status"] == "REJECT"


def test_tc_is_not_deleted():
    # AGENTS.md 규칙 5: 지우지 않고 표시만 한다
    tcs = [_tc(["REQ-6"]), _tc(["REQ-1"])]
    assert len(apply_req_source_check(tcs, {"REQ-6"})) == 2


# ── 12-10 실측에서 나온 대조기 버그 (Gemini 10개 실행 결과로 발견) ─────────


def test_dash_prefixed_reqs_are_each_checked():
    # LLM이 "- REQ-2." 형식으로 쓰면 REQ-2가 REQ-1 본문에 합쳐져 검사를 안 받던 버그(EOLMA-03)
    aug = (
        '2. 주요 기능 요구사항\n'
        '- REQ-1. 합계 (근거: "합계 = 모든 고정비 항목 금액의 단순 합")\n'
        '- REQ-2. 서버 백업 (근거: 추론)\n'
    )
    assert find_unverified_requirements(aug, SOURCE) == {"REQ-2"}
    reqs = [r["requirement_id"] for r in parse_requirements(aug, "SPEC-X")]
    assert reqs == ["REQ-1", "REQ-2"]


def test_quote_containing_inner_quotes_is_read():
    # 근거 인용 안에 원문의 따옴표가 또 있는 경우(MGMK-03 REQ-8) — 바깥 따옴표에서 끊겨 오탐하던 버그
    src = '9. "새 정산 시작하기" → 다이얼로그 취소 → 결과 화면 유지, 데이터 유지\n'
    aug = 'REQ-1. 취소 시 유지 (근거: ""새 정산 시작하기" → 다이얼로그 취소 → 결과 화면 유지, 데이터 유지")\n'
    assert find_unverified_requirements(aug, src) == set()


def test_literal_backslash_n_in_quote_is_ignored():
    # 인용에 줄바꿈이 "\n" 글자로 들어간 경우(EOLMA-02 REQ-2)
    # 실제 출력은 백슬래시+n 두 글자. 'n'이 영문자로 남아 원문과 안 맞던 버그.
    # 인용이 따옴표에서 끊기지 않게 안쪽 따옴표 없는 문장으로 재현한다.
    src = '- 지출이 등록·수정·삭제되면 홈 화면의\n  남은 생활비가 즉시 다시 계산된다.\n'
    aug = r'REQ-1. 재계산 (근거: "지출이 등록·수정·삭제되면 홈 화면의\n남은 생활비가 즉시 다시 계산된다.")' + "\n"
    assert "\\n" in aug  # 백슬래시+n 두 글자가 들어 있음을 확인
    assert find_unverified_requirements(aug, src) == set()


def test_bold_prefixed_req_is_split():
    aug = '**REQ-1.** 합계 (근거: "합계 = 모든 고정비 항목 금액의 단순 합")\n**REQ-2.** 백업 (근거: 추론)\n'
    assert find_unverified_requirements(aug, SOURCE) == {"REQ-2"}
