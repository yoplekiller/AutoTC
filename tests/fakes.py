"""LLM 없이 파이프라인 전체를 돌리기 위한 재생(replay) 클라이언트 (2026-12-10, Phase 1 기반).

단계 이름(llm_usage.llm_stage)으로 미리 적어 둔 응답을 돌려준다. 실제 네트워크 호출 없음.
응답이 없는 단계는 KeyError 대신 빈 JSON("{}")을 돌려줘서, 폴백 경로(조건 설계 등)를 그대로 탄다.
"""

import json
from types import SimpleNamespace

from llm_usage import current_stage


def make_response(content: str, prompt_tokens: int = 100, completion_tokens: int = 50, thinking_tokens: int = 0):
    usage = SimpleNamespace(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens + thinking_tokens,
        prompt_tokens_details=None,
    )
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


class _Completions:
    def __init__(self, owner):
        self._owner = owner

    def create(self, **kwargs):
        stage = current_stage()
        self._owner.requests.append({"stage": stage, "messages": kwargs.get("messages")})
        queued = self._owner.errors.get(stage)
        if queued:
            raise queued.pop(0)
        content = self._owner.responses.get(stage)
        if content is None:
            content = self._owner.responses.get(stage.split(":", 1)[0], "{}")
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        return make_response(content, **self._owner.token_counts.get(stage, {}))


class ReplayClient:
    """responses = {"augment": "...", "plan": {...}, "tc:기능": [...], ...}"""

    def __init__(self, responses: dict, errors: dict | None = None, token_counts: dict | None = None):
        self.responses = responses
        self.errors = {k: list(v) for k, v in (errors or {}).items()}
        self.token_counts = token_counts or {}
        self.requests: list = []
        self.chat = SimpleNamespace(completions=_Completions(self))
