"""보완 단계 '확인이 필요한 질문' 체크리스트 (2026-12-11).

10개 측정(1b)에서 공백 감지가 15/21에서 멈췄고, 놓친 6개가 전부 "입력 항목은 있는데 빈값·기본값·중복·보관 개수·
결과물 포함 항목이 안 정해진" 종류였다. 기존 프롬프트 예시는 '경계값·동시 요청·롤백'뿐이었다.
LLM 없이 프롬프트에 체크리스트가 들어가는지만 확인한다(효과는 재측정으로만 판단).
"""

from fakes import ReplayClient
from tc_core import augment_ticket_spec

ISSUE = {"key": "SPEC-T", "issue_type": "에픽", "summary": "닉네임", "description": "닉네임은 2자 이상"}


def _augment_prompt():
    client = ReplayClient({"augment": "1. 기능 목적\n닉네임"})
    augment_ticket_spec(client, ISSUE)
    return client.requests[0]["messages"][-1]["content"]


def test_augment_prompt_has_per_item_gap_checklist():
    prompt = _augment_prompt()
    for word in ("빈값", "상한", "기본값", "중복", "보관", "결과물"):
        assert word in prompt, word


def test_augment_prompt_forbids_questions_already_defined_in_source():
    prompt = _augment_prompt()
    assert "원문에 정해져 있으면 질문하지" in prompt
