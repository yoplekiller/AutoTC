"""LLM 제공자 선택 — Groq(기본) 또는 Gemini.

모든 스크립트는 `Groq(api_key=...)` 대신 `get_llm_client()`를 쓴다. 돌려주는 객체는
`client.chat.completions.create(model=..., messages=..., ...)` 모양이 같으므로 호출부는 그대로다.

- LLM_PROVIDER=groq   (기본) GROQ_API_KEY, 모델은 호출부에 적힌 값(openai/gpt-oss-120b)
- LLM_PROVIDER=gemini GEMINI_API_KEY, Gemini의 OpenAI 호환 엔드포인트로 보냄.
                      호출부의 Groq 모델명은 GEMINI_MODEL(기본 gemini-3.8-flash)로 바꿔 보낸다.

Gemini 일일 한도 초과(429 + PerDay 쿼터)는 기존 호출부의 일일 한도 판정("per day" 문자열 검사)이
그대로 잡도록 메시지에 "per day"를 넣은 예외로 바꿔 던진다. 분당 한도는 그대로 둬서 기존 재시도가 처리한다.
"""

from __future__ import annotations

import os
from typing import Any

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
PROVIDERS = ("groq", "gemini")


class DailyQuotaError(Exception):
    """제공자 일일 한도 초과. 메시지에 'per day'가 있어 기존 호출부가 DailyTokenLimitError로 바꾼다."""


def provider_name() -> str:
    name = (os.getenv("LLM_PROVIDER") or "groq").strip().lower()
    if name not in PROVIDERS:
        raise ValueError(f"LLM_PROVIDER 값 오류: {name!r} (사용 가능: {', '.join(PROVIDERS)})")
    return name


def model_name() -> str:
    """지금 설정으로 실제 쓰이는 모델명(로그·리포트 표시용)."""
    if provider_name() == "gemini":
        return os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
    return "openai/gpt-oss-120b"


def _is_daily_quota(e: Exception) -> bool:
    s = str(e).lower()
    return "429" in s and ("perday" in s or "per day" in s or "per_day" in s)


class _Completions:
    def __init__(self, inner: Any, model: str):
        self._inner = inner
        self._model = model

    def create(self, **kwargs: Any) -> Any:
        kwargs["model"] = self._model
        try:
            return self._inner.create(**kwargs)
        except Exception as e:
            if _is_daily_quota(e):
                raise DailyQuotaError(f"Gemini quota exceeded per day ({type(e).__name__})") from e
            raise


class _Chat:
    def __init__(self, inner: Any, model: str):
        self.completions = _Completions(inner.completions, model)


class GeminiClient:
    """OpenAI SDK + Gemini 호환 엔드포인트. Groq 클라이언트와 같은 `.chat.completions.create` 모양."""

    def __init__(self, api_key: str | None = None, model: str | None = None, openai_client: Any = None):
        self.model = model or os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
        if openai_client is None:
            from openai import OpenAI

            key = api_key or os.getenv("GEMINI_API_KEY")
            if not key:
                raise RuntimeError("LLM_PROVIDER=gemini 인데 GEMINI_API_KEY가 없습니다 (.env 확인)")
            openai_client = OpenAI(api_key=key, base_url=GEMINI_BASE_URL)
        self.chat = _Chat(openai_client.chat, self.model)


def get_llm_client() -> Any:
    if provider_name() == "gemini":
        return GeminiClient()
    from groq import Groq

    return Groq(api_key=os.getenv("GROQ_API_KEY"))
