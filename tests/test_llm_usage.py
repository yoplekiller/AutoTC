"""LLM 사용량·비용 기록 (2026-12-10). 네트워크 호출 없음 — tests/fakes.ReplayClient 사용."""

import pytest

from fakes import ReplayClient
from llm_usage import (
    UsageTracker,
    build_usage_report,
    call_cost_usd,
    current_stage,
    llm_stage,
    load_pricing,
)

RATE = {"input_per_1m": 0.75, "output_per_1m": 3.75}
PRICING = {
    "krw_per_usd": 1400,
    "models": {
        "gemini:m": [
            {"effective_from": "2026-01-01", "input_per_1m": 0.75, "output_per_1m": 3.75},
            {"effective_from": "2027-01-01", "input_per_1m": 1.50, "output_per_1m": 7.50},
        ]
    },
}


def test_stage_context_nests_and_resets():
    assert current_stage() == "unknown"
    with llm_stage("augment"):
        assert current_stage() == "augment"
        with llm_stage("tc:기능"):
            assert current_stage() == "tc:기능"
        assert current_stage() == "augment"
    assert current_stage() == "unknown"


def test_tracker_records_stage_tokens_and_thinking():
    client = UsageTracker(ReplayClient({"augment": "ok"}, token_counts={"augment": {
        "prompt_tokens": 1000, "completion_tokens": 200, "thinking_tokens": 300}}))
    with llm_stage("augment"):
        client.chat.completions.create(model="x", messages=[])
    call = client.calls[0]
    assert call["stage"] == "augment" and call["ok"] is True
    assert (call["prompt_tokens"], call["completion_tokens"], call["thinking_tokens"]) == (1000, 200, 300)


def test_tracker_records_failed_call_and_reraises():
    client = UsageTracker(ReplayClient({}, errors={"plan": [RuntimeError("429 rate_limit")]}))
    with llm_stage("plan"), pytest.raises(RuntimeError):
        client.chat.completions.create(model="x", messages=[])
    assert client.calls[0]["ok"] is False and client.calls[0]["error"] == "RuntimeError"


def test_cost_counts_thinking_as_output():
    # 12-10 측정 방식: 출력 = total − prompt. 생각 토큰 300을 빼먹으면 비용이 낮게 나온다.
    call = {"ok": True, "prompt_tokens": 1_000_000, "completion_tokens": 0, "thinking_tokens": 1_000_000,
            "total_tokens": 2_000_000, "cached_tokens": None}
    assert call_cost_usd(call, RATE) == pytest.approx(0.75 + 3.75)


def test_cached_tokens_use_cached_rate_only_when_configured():
    call = {"ok": True, "prompt_tokens": 1_000_000, "completion_tokens": 0, "thinking_tokens": 0,
            "total_tokens": 1_000_000, "cached_tokens": 1_000_000}
    assert call_cost_usd(call, RATE) == pytest.approx(0.75)  # 캐시 단가 미설정 → 일반 입력 단가
    assert call_cost_usd(call, dict(RATE, cached_input_per_1m=0.1)) == pytest.approx(0.1)


def test_failed_or_unpriced_call_has_no_cost():
    assert call_cost_usd({"ok": False, "prompt_tokens": None}, RATE) is None
    assert call_cost_usd({"ok": True, "prompt_tokens": 10, "total_tokens": 20}, None) is None


def test_report_picks_rate_by_date_and_groups_stages():
    calls = [
        {"stage": "augment", "ok": True, "seconds": 1.0, "prompt_tokens": 1_000_000, "completion_tokens": 0,
         "thinking_tokens": 0, "total_tokens": 1_000_000, "cached_tokens": None},
        {"stage": "tc:기능", "ok": True, "seconds": 2.0, "prompt_tokens": 0, "completion_tokens": 1_000_000,
         "thinking_tokens": 0, "total_tokens": 1_000_000, "cached_tokens": None},
        {"stage": "tc:예외처리", "ok": False, "seconds": 0.5, "prompt_tokens": None, "completion_tokens": None,
         "thinking_tokens": None, "total_tokens": None, "cached_tokens": None},
    ]
    r2026 = build_usage_report(calls, "gemini", "m", PRICING, on_date="2026-12-10")
    assert r2026["summary"]["cost_usd"] == pytest.approx(4.5)
    assert r2026["summary"]["cost_krw"] == pytest.approx(6300.0)
    assert r2026["summary"]["failed_calls"] == 1
    assert set(r2026["by_stage"]) == {"augment", "tc"} and r2026["by_stage"]["tc"]["calls"] == 2
    r2027 = build_usage_report(calls, "gemini", "m", PRICING, on_date="2027-02-01")
    assert r2027["summary"]["cost_usd"] == pytest.approx(9.0)


def test_report_without_pricing_leaves_cost_none():
    calls = [{"stage": "plan", "ok": True, "seconds": 1, "prompt_tokens": 10, "completion_tokens": 5,
              "thinking_tokens": 0, "total_tokens": 15, "cached_tokens": None}]
    r = build_usage_report(calls, "gemini", "unknown-model", PRICING)
    assert r["summary"]["cost_usd"] is None and r["summary"]["prompt_tokens"] == 10


def test_repo_pricing_file_parses():
    pricing = load_pricing()
    assert pricing["krw_per_usd"] > 0
    assert "gemini:gemini-3.8-flash" in pricing["models"]
