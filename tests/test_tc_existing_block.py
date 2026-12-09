"""유형 간 중복 방지(앞 유형 TC 목록 전달) + 로그인 예시 제거 테스트 (2026-12-10).

LLM을 호출하지 않는다 — 가짜 클라이언트가 프롬프트를 받아 두고 정해진 JSON을 돌려준다.
"""
import json
from types import SimpleNamespace

import tc_core
from tc_core import _existing_tc_block, generate_test_cases


class FakeClient:
    """chat.completions.create 호출의 user 프롬프트를 기록하고, 유형마다 TC 1개를 돌려준다."""

    def __init__(self):
        self.prompts = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        prompt = kwargs["messages"][-1]["content"]
        self.prompts.append(prompt)
        test_type = prompt.split("[", 1)[1].split("]", 1)[0]
        tc = {
            "tc_id": "TC_001",
            "테스트유형": test_type,
            "테스트시나리오": f"{test_type} 시나리오 {len(self.prompts)}",
            "사전조건": "1. 앱이 실행 중임",
            "테스트단계": "1. 버튼을 탭함",
            "기대결과": f"1. {test_type} 결과가 표시됨",
            "requirement_refs": ["REQ-1"],
            "requirement_status": "OK",
            "quality_status": "PASS",
            "quality_reason": "",
        }
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps([tc], ensure_ascii=False)))])


ISSUE = {"key": "SPEC-T", "issue_type": "기획서", "summary": "테스트", "description": ""}


def test_existing_block_empty_when_nothing_before():
    assert _existing_tc_block(None) == ""
    assert _existing_tc_block([]) == ""


def test_existing_block_lists_scenario_and_expected():
    block = _existing_tc_block([
        {"테스트유형": "기능", "테스트시나리오": "금액 0원 입력 시 오류", "기대결과": "1. \"금액은 1원 이상 입력해주세요.\" 노출됨"},
    ])
    assert "[이미 작성된 TC" in block
    assert "[기능] 금액 0원 입력 시 오류 → 1. \"금액은 1원 이상 입력해주세요.\" 노출됨" in block
    assert "빈 배열 []" in block


def test_existing_block_truncates_long_lines():
    block = _existing_tc_block([{"테스트유형": "기능", "테스트시나리오": "가" * 300, "기대결과": "1. 됨"}], max_chars=50)
    line = [l for l in block.splitlines() if l.startswith("- [기능]")][0]
    assert len(line) == 50 and line.endswith("…")


def test_later_types_receive_earlier_tcs(monkeypatch):
    monkeypatch.setattr(tc_core, "analyze_spec_for_plan", lambda *a, **k: [("기능", 1), ("UI/UX", 1), ("회귀", 1)])
    client = FakeClient()
    tcs = generate_test_cases(client, ISSUE, "REQ-1. 버튼을 누르면 결과가 표시된다.")

    assert len(tcs) == 3
    first, second, third = client.prompts
    assert "[이미 작성된 TC" not in first            # 첫 유형은 비교할 것이 없음
    assert "[기능] 기능 시나리오 1" in second          # UI/UX 호출은 기능 TC를 받음
    assert "[기능] 기능 시나리오 1" in third and "[UI/UX] UI/UX 시나리오 2" in third


def test_empty_array_from_llm_is_accepted(monkeypatch):
    monkeypatch.setattr(tc_core, "analyze_spec_for_plan", lambda *a, **k: [("기능", 1), ("UI/UX", 2)])
    client = FakeClient()
    original = client._create

    def create(**kwargs):
        resp = original(**kwargs)
        if "[UI/UX]" in kwargs["messages"][-1]["content"][:40]:
            resp.choices[0].message.content = "[]"
        return resp

    client.chat.completions.create = create
    tcs = generate_test_cases(client, ISSUE, "REQ-1. 버튼")
    assert [tc["테스트유형"] for tc in tcs] == ["기능"]


def test_prompt_has_no_login_example_and_allows_zero(monkeypatch):
    monkeypatch.setattr(tc_core, "analyze_spec_for_plan", lambda *a, **k: [("기능", 1)])
    client = FakeClient()
    generate_test_cases(client, ISSUE, "REQ-1. 버튼")
    prompt = client.prompts[0]
    assert '(예: "로그인되어 있음"' not in prompt
    assert "로그인 전제를 사전조건에 쓰지 않는다" in prompt
    assert "0개(빈 배열)도 정상" in prompt
