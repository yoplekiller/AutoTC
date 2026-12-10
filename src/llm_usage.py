"""
LLM 호출별 사용량·시간·비용 기록 (2026-12-10, Phase 1 기반 작업).

왜: 12-10 10개 측정의 시간·토큰·비용은 저장소 밖 스크립트로 LLM 클라이언트를 감싸서 얻었다.
측정할 때마다 그 스크립트가 필요하면 재현이 안 되므로, 같은 방식을 코드 안으로 옮긴다.

- 클라이언트를 바꾸지 않고 `.chat.completions.create`만 감싼다(Groq·Gemini 공통 모양).
- 단계 이름은 호출하는 쪽이 `with llm_stage("augment"):`로 붙인다(contextvar라 함수 인자를 늘리지 않음).
- 실패한 호출(재시도 대상 포함)도 기록한다 — 재시도 비용을 따로 볼 수 있게.
- 생각(thinking) 토큰: Gemini는 total_tokens가 prompt+completion보다 크고 그 차이가 생각 토큰이다.
  출력 단가로 청구된다고 보고 비용에 넣는다(12-10 측정: 빼면 약 11% 적게 계산됨).
"""

import contextvars
import os
import time
import tomllib
from contextlib import contextmanager
from typing import Any

_CURRENT_STAGE: contextvars.ContextVar[str] = contextvars.ContextVar("llm_stage", default="unknown")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PRICING_PATH = os.path.join(ROOT_DIR, "config", "pricing.toml")


@contextmanager
def llm_stage(name: str):
    """이 블록 안의 LLM 호출에 단계 이름을 붙인다. 중첩되면 안쪽 이름이 쓰인다."""
    token = _CURRENT_STAGE.set(name)
    try:
        yield
    finally:
        _CURRENT_STAGE.reset(token)


def current_stage() -> str:
    return _CURRENT_STAGE.get()


def _get(obj: Any, name: str):
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def extract_usage(response: Any) -> dict:
    """응답의 usage에서 토큰 수를 뽑는다. 없는 값은 None(추측해서 채우지 않음)."""
    usage = _get(response, "usage")
    prompt = _get(usage, "prompt_tokens")
    completion = _get(usage, "completion_tokens")
    total = _get(usage, "total_tokens")
    cached = _get(_get(usage, "prompt_tokens_details"), "cached_tokens")
    thinking = None
    if isinstance(total, int) and isinstance(prompt, int) and isinstance(completion, int):
        thinking = max(total - prompt - completion, 0)
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "thinking_tokens": thinking,
        "total_tokens": total,
        "cached_tokens": cached,
    }


class _TrackedCompletions:
    def __init__(self, inner: Any, tracker: "UsageTracker"):
        self._inner = inner
        self._tracker = tracker

    def create(self, **kwargs: Any) -> Any:
        stage = current_stage()
        start = time.perf_counter()
        try:
            response = self._inner.create(**kwargs)
        except Exception as e:
            self._tracker.calls.append({
                "stage": stage,
                "ok": False,
                "error": type(e).__name__,
                "seconds": round(time.perf_counter() - start, 2),
                "prompt_tokens": None, "completion_tokens": None, "thinking_tokens": None,
                "total_tokens": None, "cached_tokens": None,
            })
            raise
        entry = {"stage": stage, "ok": True, "error": None,
                 "seconds": round(time.perf_counter() - start, 2)}
        entry.update(extract_usage(response))
        self._tracker.calls.append(entry)
        return response


class _TrackedChat:
    def __init__(self, inner: Any, tracker: "UsageTracker"):
        self.completions = _TrackedCompletions(inner.completions, tracker)


class UsageTracker:
    """LLM 클라이언트를 감싸 호출마다 기록한다. 원래 클라이언트처럼 `.chat.completions.create`로 쓴다."""

    def __init__(self, client: Any):
        self._client = client
        self.calls: list = []
        self.chat = _TrackedChat(client.chat, self)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)

    def report(self, provider: str, model: str, pricing: dict | None = None) -> dict:
        return build_usage_report(self.calls, provider, model, pricing)


def load_pricing(path: str | None = None) -> dict:
    """config/pricing.toml을 읽는다. 파일이 없으면 빈 dict(비용은 None으로 남김)."""
    path = path or DEFAULT_PRICING_PATH
    if not os.path.exists(path):
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


def _rate_for(pricing: dict, provider: str, model: str, on_date: str | None) -> dict | None:
    """모델 단가 중 on_date(YYYY-MM-DD) 기준으로 유효한 것. 없으면 None."""
    rates = (pricing.get("models") or {}).get(f"{provider}:{model}") or []
    if isinstance(rates, dict):
        rates = [rates]
    valid = [r for r in rates if not on_date or str(r.get("effective_from", "0000-00-00")) <= on_date]
    if not valid:
        return None
    return max(valid, key=lambda r: str(r.get("effective_from", "0000-00-00")))


def call_cost_usd(call: dict, rate: dict | None) -> float | None:
    """호출 1회 비용. 출력 = total − prompt(생각 토큰 포함). 캐시 단가가 설정돼 있을 때만 캐시분을 따로 계산."""
    if not rate or not call.get("ok"):
        return None
    prompt = call.get("prompt_tokens")
    if not isinstance(prompt, int):
        return None
    total = call.get("total_tokens")
    if isinstance(total, int):
        billed_out = total - prompt
    else:
        billed_out = (call.get("completion_tokens") or 0) + (call.get("thinking_tokens") or 0)
    cached = call.get("cached_tokens") or 0
    cached_rate = rate.get("cached_input_per_1m")
    if cached and cached_rate is not None:
        input_cost = (prompt - cached) * rate["input_per_1m"] + cached * cached_rate
    else:
        input_cost = prompt * rate["input_per_1m"]
    return (input_cost + billed_out * rate["output_per_1m"]) / 1_000_000


def build_usage_report(calls: list, provider: str, model: str, pricing: dict | None = None,
                       on_date: str | None = None) -> dict:
    pricing = pricing or {}
    on_date = on_date or time.strftime("%Y-%m-%d")
    rate = _rate_for(pricing, provider, model, on_date)
    krw_per_usd = pricing.get("krw_per_usd")

    calls_out = []
    for c in calls:
        c = dict(c)
        c["cost_usd"] = call_cost_usd(c, rate)
        calls_out.append(c)

    def _sum(key, rows):
        vals = [r.get(key) for r in rows if isinstance(r.get(key), (int, float))]
        return sum(vals) if vals else 0

    by_stage: dict = {}
    for c in calls_out:
        group = c["stage"].split(":", 1)[0]  # "tc:기능" → "tc"
        by_stage.setdefault(group, []).append(c)

    def _summary(rows):
        cost_vals = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
        usd = sum(cost_vals) if cost_vals and len(cost_vals) == len([r for r in rows if r.get("ok")]) else None
        return {
            "calls": len(rows),
            "failed_calls": len([r for r in rows if not r.get("ok")]),
            "seconds": round(_sum("seconds", rows), 2),
            "prompt_tokens": _sum("prompt_tokens", rows),
            "completion_tokens": _sum("completion_tokens", rows),
            "thinking_tokens": _sum("thinking_tokens", rows),
            "cached_tokens": _sum("cached_tokens", rows),
            "cost_usd": round(usd, 6) if usd is not None else None,
            "cost_krw": round(usd * krw_per_usd, 1) if usd is not None and krw_per_usd else None,
        }

    return {
        "provider": provider,
        "model": model,
        "pricing_date": on_date,
        "rate": rate,
        "krw_per_usd": krw_per_usd,
        "summary": _summary(calls_out),
        "by_stage": {k: _summary(v) for k, v in by_stage.items()},
        "calls": calls_out,
    }
