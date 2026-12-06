"""Model backends. The model never gets tools: it reads text and returns text."""

from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Protocol

from pipeline.config import model_backend


@dataclass(frozen=True)
class ModelReply:
    text: str
    input_tokens: int | None
    output_tokens: int | None


class UsageLimitReached(RuntimeError):
    """The subscription or API rate limit is exhausted; stop and resume later."""


class ModelError(RuntimeError):
    """The model call failed for another reason."""


class ModelClient(Protocol):
    def complete(self, system: str, user: str, model: str) -> ModelReply: ...


_LIMIT_MARKERS = ("usage limit", "rate limit", "rate_limit", "limit reached", "overloaded")


def _is_limit(text: str) -> bool:
    low = text.lower()
    return any(m in low for m in _LIMIT_MARKERS)


class ClaudeCLIClient:
    """Claude Code in print mode, authenticated by the subscription token. No tools, no MCP, no settings."""

    def __init__(self, executable: str = "claude", timeout: float = 180.0):
        self.executable = executable
        self.timeout = timeout

    def command(self, system: str, model: str) -> list[str]:
        return [self.executable, "-p", "--output-format", "json", "--tools", "", "--strict-mcp-config",
                "--setting-sources", "", "--system-prompt", system, "--model", model]

    def complete(self, system: str, user: str, model: str) -> ModelReply:
        with tempfile.TemporaryDirectory(prefix="radar-tag-") as cwd:
            try:
                proc = subprocess.run(self.command(system, model), input=user, capture_output=True, text=True,
                                      cwd=cwd, timeout=self.timeout)
            except subprocess.TimeoutExpired as exc:
                raise ModelError(f"claude timed out after {self.timeout} s") from exc
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            blob = f"{proc.stdout}\n{proc.stderr}"
            if _is_limit(blob):
                raise UsageLimitReached(blob.strip()[:300])
            raise ModelError(f"claude exited {proc.returncode}: {blob.strip()[:300]}")
        result = str(data.get("result", ""))
        if data.get("is_error") or proc.returncode != 0:
            if _is_limit(result) or _is_limit(proc.stderr):
                raise UsageLimitReached(result[:300])
            raise ModelError(f"claude error: {result[:300]}")
        usage = data.get("usage") or {}
        inp = sum(int(usage.get(k) or 0) for k in
                  ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")) if usage else None
        out = int(usage["output_tokens"]) if "output_tokens" in usage else None
        return ModelReply(text=result, input_tokens=inp, output_tokens=out)


class AnthropicAPIClient:
    """The Messages API with ANTHROPIC_API_KEY (optional extra `api`)."""

    def __init__(self, max_tokens: int = 2000):
        import anthropic  # imported lazily: optional dependency

        self._anthropic = anthropic
        self._client = anthropic.Anthropic()
        self.max_tokens = max_tokens

    def complete(self, system: str, user: str, model: str) -> ModelReply:
        try:
            msg = self._client.messages.create(model=model, max_tokens=self.max_tokens, system=system,
                                               messages=[{"role": "user", "content": user}])
        except self._anthropic.RateLimitError as exc:
            raise UsageLimitReached(str(exc)) from exc
        except self._anthropic.APIError as exc:
            raise ModelError(str(exc)) from exc
        text = "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")
        return ModelReply(text=text, input_tokens=msg.usage.input_tokens, output_tokens=msg.usage.output_tokens)


class FakeClient:
    """Scripted replies for tests."""

    def __init__(self, replies: list[str], usage: tuple[int | None, int | None] = (None, None)):
        self.replies = list(replies)
        self.usage = usage
        self.calls = 0
        self.prompts: list[str] = []
        self.systems: list[str] = []

    def complete(self, system: str, user: str, model: str) -> ModelReply:
        self.calls += 1
        self.systems.append(system)
        self.prompts.append(user)
        if not self.replies:
            raise ModelError("FakeClient has no replies left")
        return ModelReply(self.replies.pop(0), *self.usage)


def get_client() -> ModelClient:
    return ClaudeCLIClient() if model_backend() == "cli" else AnthropicAPIClient()
