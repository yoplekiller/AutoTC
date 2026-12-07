"""llm.py(제공자 선택) 단위 테스트 — 네트워크·API 키 없이 가짜 OpenAI 클라이언트로만 확인한다."""

from types import SimpleNamespace

import pytest

import llm
from utils import rate_limit_wait_seconds


class FakeCompletions:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))])


def fake_openai(error=None):
    comp = FakeCompletions(error)
    return SimpleNamespace(chat=SimpleNamespace(completions=comp)), comp


def test_default_provider_is_groq(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert llm.provider_name() == "groq"
    assert llm.model_name() == "openai/gpt-oss-120b"
    from groq import Groq

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    assert isinstance(llm.get_llm_client(), Groq)


def test_unknown_provider_fails_fast(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemnii")
    with pytest.raises(ValueError, match="gemnii"):
        llm.get_llm_client()


def test_gemini_without_key_is_clear_error(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        llm.get_llm_client()


def test_gemini_client_uses_compat_endpoint(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    client = llm.get_llm_client()
    assert isinstance(client, llm.GeminiClient) and client.model == llm.DEFAULT_GEMINI_MODEL
    inner = client.chat.completions._inner
    assert str(inner._client.base_url).rstrip("/") == llm.GEMINI_BASE_URL.rstrip("/")


def test_groq_model_name_is_replaced_and_other_args_pass_through(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    oc, comp = fake_openai()
    client = llm.GeminiClient(openai_client=oc)
    client.chat.completions.create(
        model="openai/gpt-oss-120b", messages=[{"role": "user", "content": "x"}],
        max_tokens=100, reasoning_effort="low", response_format={"type": "json_object"},
    )
    sent = comp.calls[0]
    assert sent["model"] == "gemini-test"
    assert sent["reasoning_effort"] == "low" and sent["max_tokens"] == 100
    assert sent["response_format"] == {"type": "json_object"}


def test_daily_quota_becomes_per_day_error_for_existing_handlers():
    err = Exception("Error code: 429 - Quota exceeded for metric: GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    oc, _ = fake_openai(err)
    with pytest.raises(llm.DailyQuotaError) as e:
        llm.GeminiClient(openai_client=oc).chat.completions.create(model="m", messages=[])
    # 기존 호출부의 일일 한도 판정과 같은 검사
    assert "per day" in str(e.value).lower()
    assert "429" not in str(e.value)  # 분당 재시도 분기로 빠지지 않게


def test_per_minute_429_is_left_for_existing_retry():
    err = Exception("Error code: 429 - Resource exhausted. Please retry in 12.5s.")
    oc, _ = fake_openai(err)
    with pytest.raises(Exception) as e:
        llm.GeminiClient(openai_client=oc).chat.completions.create(model="m", messages=[])
    assert e.value is err


@pytest.mark.parametrize(
    "msg,expected",
    [
        ("Please try again in 11.25s", 12.25),  # Groq
        ("Please try again in 1m5.5s", 66.5),  # Groq 분+초
        ("Please retry in 37.5s.", 38.5),  # Gemini
        ("rate limited", 65),  # 정보 없음 → 고정 백오프
    ],
)
def test_rate_limit_wait_seconds_formats(msg, expected):
    assert rate_limit_wait_seconds(Exception(msg), 0) == pytest.approx(expected)
