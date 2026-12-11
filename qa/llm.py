"""Provider-agnostic, disk-cached LLM calls with explicit rate and call budgets."""

from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "qa" / "cache"
USAGE_LOG = ROOT / "data" / "qa" / "usage.jsonl"
DEFAULT_PROVIDER = "gemini"
DEFAULT_MODELS = {"gemini": "gemini-2.5-flash", "openai": "gpt-4.1-mini"}
# Gemini Developer API standard rates, USD per million text tokens.
GEMINI_25_FLASH_RATES = (0.30, 2.50)


class Adapter(Protocol):
    def complete(self, prompt: str, model: str, max_output_tokens: int) -> LLMResult: ...


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float | None
    cache_hit: bool = False


class CallBudgetExceeded(RuntimeError):
    """Raised before an uncached provider request would exceed the run budget."""


class DailyBudgetReached(RuntimeError):
    """Raised when the persistent UTC-day request allowance has been consumed."""


class CallBudget:
    """Shared run-wide and persistent daily request counter for generator and validator."""

    def __init__(self, max_calls: int, daily_cap: int | None, state_path: Path) -> None:
        if max_calls < 0 or (daily_cap is not None and daily_cap < 0):
            raise ValueError("call budgets must be non-negative")
        self.max_calls = max_calls
        self.daily_cap = daily_cap
        self.state_path = state_path
        self.calls_this_run = 0
        today = datetime.now(UTC).date().isoformat()
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
        self.day = today
        self.calls_today = int(state.get("calls", 0)) if state.get("date") == today else 0

    def consume(self) -> None:
        if self.calls_this_run >= self.max_calls:
            raise CallBudgetExceeded(f"Uncached API call would exceed max-calls={self.max_calls}.")
        if self.daily_cap is not None and self.calls_today >= self.daily_cap:
            raise DailyBudgetReached(
                f"Daily API call cap={self.daily_cap} reached for UTC date {self.day}."
            )
        self.calls_this_run += 1
        self.calls_today += 1
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(
            json.dumps({"date": self.day, "calls": self.calls_today}) + "\n", encoding="utf-8"
        )


class LLMCallError(RuntimeError):
    """Sanitized provider failure; does not expose the SDK exception or credentials."""


class RateLimiter:
    def __init__(self, interval_seconds: float = 1.0, sleep=time.sleep) -> None:
        self.interval_seconds = max(interval_seconds, 0.0)
        self.sleep = sleep
        self.last_call: float | None = None

    def wait(self) -> None:
        now = time.monotonic()
        if self.last_call is not None:
            remaining = self.interval_seconds - (now - self.last_call)
            if remaining > 0:
                self.sleep(remaining)
        self.last_call = time.monotonic()


class GeminiAdapter:
    def __init__(self) -> None:
        api_key = os.environ.get("LLM_API_KEY")
        if not api_key:
            raise LLMCallError("LLM_API_KEY is not configured in the process environment.")
        try:
            from google import genai
        except ImportError as error:
            raise LLMCallError(
                "Install the optional QA dependencies with pip install -e .[qa]."
            ) from error
        self.client = genai.Client(api_key=api_key)

    def complete(self, prompt: str, model: str, max_output_tokens: int) -> LLMResult:
        from google.genai import types

        response = self.client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=max_output_tokens,
                response_mime_type="application/json",
            ),
        )
        usage = response.usage_metadata
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        completion_tokens += int(getattr(usage, "thoughts_token_count", 0) or 0)
        rates = GEMINI_25_FLASH_RATES if model.startswith("gemini-2.5-flash") else None
        cost = (
            (prompt_tokens * rates[0] + completion_tokens * rates[1]) / 1_000_000 if rates else None
        )
        return LLMResult(
            text=response.text or "",
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_usd=cost,
        )


class OpenAIAdapter:
    def __init__(self) -> None:
        api_key = os.environ.get("LLM_API_KEY")
        if not api_key:
            raise LLMCallError("LLM_API_KEY is not configured in the process environment.")
        try:
            from openai import OpenAI
        except ImportError as error:
            raise LLMCallError(
                "Install the optional QA dependencies with pip install -e .[qa]."
            ) from error
        self.client = OpenAI(api_key=api_key)

    def complete(self, prompt: str, model: str, max_output_tokens: int) -> LLMResult:
        response = self.client.responses.create(
            model=model,
            input=prompt,
            max_output_tokens=max_output_tokens,
        )
        usage = response.usage
        return LLMResult(
            text=response.output_text or "",
            model=model,
            prompt_tokens=int(usage.input_tokens if usage else 0),
            completion_tokens=int(usage.output_tokens if usage else 0),
            estimated_cost_usd=None,
        )


def selected_provider() -> str:
    provider = os.environ.get("LLM_PROVIDER", DEFAULT_PROVIDER).strip().lower()
    if provider not in {"gemini", "openai"}:
        raise ValueError("LLM_PROVIDER must be either 'gemini' or 'openai'.")
    return provider


def selected_model(provider: str | None = None) -> str:
    provider = provider or selected_provider()
    return os.environ.get("LLM_MODEL", DEFAULT_MODELS[provider]).strip()


def make_adapter(provider: str) -> Adapter:
    if provider == "gemini":
        return GeminiAdapter()
    if provider == "openai":
        return OpenAIAdapter()
    raise ValueError(f"Unsupported provider: {provider}")


class CachedLLM:
    def __init__(
        self,
        *,
        provider: str | None = None,
        model: str | None = None,
        max_calls: int,
        adapter: Adapter | None = None,
        cache_dir: Path = CACHE_DIR,
        usage_log: Path = USAGE_LOG,
        budget: CallBudget | None = None,
        daily_cap: int | None = None,
        daily_state_path: Path | None = None,
        interval_seconds: float = 1.0,
        sleep=time.sleep,
    ) -> None:
        if max_calls < 0:
            raise ValueError("max_calls must be non-negative")
        self.provider = provider or selected_provider()
        self.model = model or selected_model(self.provider)
        self.max_calls = max_calls
        self.budget = budget or CallBudget(
            max_calls,
            daily_cap,
            daily_state_path or CACHE_DIR.parent / "daily_budget.json",
        )
        self.adapter = adapter
        self.cache_dir = cache_dir
        self.usage_log = usage_log
        self.limiter = RateLimiter(interval_seconds, sleep)
        self.calls_this_run = 0
        self.usage: list[dict[str, object]] = []

    def _cache_path(self, prompt: str) -> tuple[str, Path]:
        prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        key = hashlib.sha256(f"{self.model}\n{prompt_hash}".encode()).hexdigest()
        return prompt_hash, self.cache_dir / f"{key}.json"

    def _record(self, row: dict[str, object]) -> None:
        self.usage.append(row)
        self.usage_log.parent.mkdir(parents=True, exist_ok=True)
        with self.usage_log.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")

    def complete(
        self,
        prompt: str,
        *,
        max_output_tokens: int = 1200,
        call_label: str = "",
        chunk_ids: list[str] | None = None,
    ) -> LLMResult:
        prompt_hash, cache_path = self._cache_path(prompt)
        if cache_path.exists():
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
            result = LLMResult(**payload)
            result = LLMResult(**{**asdict(result), "cache_hit": True})
            self._record(
                {
                    "timestamp": datetime.now(UTC).isoformat(),
                    "provider": self.provider,
                    "model": self.model,
                    "prompt_sha256": prompt_hash,
                    "cache_hit": True,
                    "prompt_tokens": result.prompt_tokens,
                    "completion_tokens": result.completion_tokens,
                    "estimated_cost_usd": 0.0,
                    "historical_estimated_cost_usd": result.estimated_cost_usd,
                    "api_attempts": 0,
                    "call_label": call_label,
                    "chunk_ids": chunk_ids or [],
                }
            )
            return result
        if self.adapter is None:
            self.adapter = make_adapter(self.provider)

        attempts = 0
        while True:
            self.budget.consume()
            self.calls_this_run += 1
            self.limiter.wait()
            attempts += 1
            try:
                result = self.adapter.complete(prompt, self.model, max_output_tokens)
                break
            except Exception as error:  # noqa: BLE001 - normalize provider exception details
                status = getattr(error, "status_code", None) or getattr(error, "code", None)
                retryable = status == 429 or (isinstance(status, int) and status >= 500)
                if retryable and attempts < 5 and self.calls_this_run < self.max_calls:
                    self.limiter.sleep(min(2 ** (attempts - 1), 30))
                    continue
                status_text = f"HTTP {status}" if status else type(error).__name__
                raise LLMCallError(f"{self.provider} request failed ({status_text}).") from None

        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(result)
        payload["cache_hit"] = False
        cache_path.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")
        self._record(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "provider": self.provider,
                "model": self.model,
                "prompt_sha256": prompt_hash,
                "cache_hit": False,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "estimated_cost_usd": result.estimated_cost_usd,
                "api_attempts": attempts,
                "call_label": call_label,
                "chunk_ids": chunk_ids or [],
            }
        )
        return result
