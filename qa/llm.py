"""Provider-agnostic, disk-cached LLM calls with explicit rate and call budgets."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any, Protocol

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"


def load_environment(env_file: Path = ENV_FILE) -> None:
    """Load root dotenv values without overriding variables already supplied by the process."""
    load_dotenv(dotenv_path=env_file, override=False)


load_environment()
CACHE_DIR = ROOT / "data" / "qa" / "cache"
USAGE_LOG = ROOT / "data" / "qa" / "usage.jsonl"
DEFAULT_PROVIDER = "gemini"
# Gemini Developer API standard paid-tier text rates, USD per million tokens.
# Source: https://ai.google.dev/gemini-api/docs/pricing (checked 2026-12-11).
GEMINI_TEXT_RATES = {
    "gemini-3.5-flash": (1.50, 9.00),
    "gemini-3.5-flash-lite": (0.30, 2.50),
}


class Adapter(Protocol):
    def complete(
        self,
        prompt: str,
        model: str,
        max_output_tokens: int,
        response_schema: dict[str, Any] | None = None,
    ) -> LLMResult: ...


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

    def __init__(
        self,
        message: str,
        *,
        original_type: str | None = None,
        original_message: str | None = None,
        status: int | str | None = None,
    ) -> None:
        super().__init__(message)
        self.original_type = original_type or type(self).__name__
        self.original_message = original_message or message
        self.status = status


def redact_secrets(message: str) -> str:
    """Remove configured credentials from SDK error text before it can be displayed."""
    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        return message
    safe = message.replace(api_key, "[REDACTED]")
    from urllib.parse import quote, quote_plus

    for encoded in {quote(api_key), quote_plus(api_key)}:
        if encoded:
            safe = safe.replace(encoded, "[REDACTED]")
    return safe


def _gemini_json_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Lower Pydantic JSON Schema to Gemini's supported Schema vocabulary."""
    definitions = schema.get("$defs", {})

    def lower(node: Any) -> Any:
        if isinstance(node, list):
            return [lower(value) for value in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            name = str(node["$ref"]).rsplit("/", 1)[-1]
            return lower(definitions[name])
        if "anyOf" in node:
            choices = node["anyOf"]
            non_null = [choice for choice in choices if choice.get("type") != "null"]
            lowered = (
                lower(non_null[0])
                if len(non_null) == 1
                else {"any_of": [lower(v) for v in non_null]}
            )
            if any(choice.get("type") == "null" for choice in choices):
                lowered["nullable"] = True
            return lowered
        result: dict[str, Any] = {}
        for key, value in node.items():
            if key in {
                "$defs",
                "$ref",
                "title",
                "description",
                "default",
                "additionalProperties",
                "examples",
            }:
                continue
            mapped = {
                "minItems": "min_items",
                "maxItems": "max_items",
                "maxLength": "max_length",
            }.get(key, key)
            result[mapped] = lower(value)
        return result

    lowered = lower(schema)
    return lowered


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

    def complete(
        self,
        prompt: str,
        model: str,
        max_output_tokens: int,
        response_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        from google.genai import types

        response = self.client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=max_output_tokens,
                response_mime_type="application/json",
                response_schema=_gemini_json_schema(response_schema) if response_schema else None,
            ),
        )
        usage = response.usage_metadata
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        completion_tokens += int(getattr(usage, "thoughts_token_count", 0) or 0)
        rates = next(
            (rates for prefix, rates in GEMINI_TEXT_RATES.items() if model.startswith(prefix)), None
        )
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

    def complete(
        self,
        prompt: str,
        model: str,
        max_output_tokens: int,
        response_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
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
    if provider is not None and provider not in {"gemini", "openai"}:
        raise ValueError("provider must be either 'gemini' or 'openai'.")
    model = os.environ.get("LLM_MODEL", "").strip()
    if not model:
        raise ValueError(
            "LLM_MODEL is required; set it in the process environment or repo-root .env."
        )
    return model


def make_adapter(provider: str) -> Adapter:
    if provider == "gemini":
        return GeminiAdapter()
    if provider == "openai":
        return OpenAIAdapter()
    raise ValueError(f"Unsupported provider: {provider}")


def available_model_names(provider: str, adapter: Any) -> list[str]:
    """Return text-generation model names the configured key can list for this provider."""
    if provider == "gemini":
        names = []
        for item in adapter.client.models.list():
            supported = getattr(item, "supported_actions", None)
            if supported and "generateContent" not in supported:
                continue
            name = getattr(item, "name", None)
            if name:
                names.append(str(name))
        return sorted(set(names))
    if provider == "openai":
        models = adapter.client.models.list()
        return sorted({str(item.id) for item in models.data if getattr(item, "id", None)})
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
        default_daily_state = (
            CACHE_DIR.parent / "daily_budget.json"
            if Path(cache_dir) == CACHE_DIR
            else Path(cache_dir).parent / "daily_budget.json"
        )
        self.budget = budget or CallBudget(
            max_calls,
            daily_cap,
            daily_state_path or default_daily_state,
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
        force_refresh: bool = False,
        response_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        prompt_hash, cache_path = self._cache_path(prompt)
        if cache_path.exists() and not force_refresh:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
            result = LLMResult(
                **{key: payload[key] for key in LLMResult.__dataclass_fields__ if key in payload}
            )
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
            try:
                self.adapter = make_adapter(self.provider)
            except Exception as error:  # noqa: BLE001 - hide provider details until sanitized
                safe_message = redact_secrets(str(error))
                raise LLMCallError(
                    f"{self.provider} adapter initialization failed: {safe_message}",
                    original_type=type(error).__name__,
                    original_message=safe_message,
                    status=getattr(error, "status_code", None),
                ) from None

        attempts = 0
        rate_limit_retries = 0
        rate_limit_responses = 0
        while True:
            self.budget.consume()
            self.calls_this_run += 1
            self.limiter.wait()
            attempts += 1
            try:
                try:
                    result = self.adapter.complete(
                        prompt, self.model, max_output_tokens, response_schema
                    )
                except TypeError as error:
                    # Preserve compatibility with lightweight test adapters implementing v1 protocol.
                    if "positional" not in str(error) and "argument" not in str(error):
                        raise
                    result = self.adapter.complete(prompt, self.model, max_output_tokens)
                break
            except Exception as error:  # noqa: BLE001 - normalize provider exception details
                status = getattr(error, "status_code", None) or getattr(error, "code", None)
                safe_message = redact_secrets(str(error))
                if status == 429:
                    rate_limit_responses += 1
                daily_quota_exhausted = status == 429 and any(
                    marker in safe_message.lower()
                    for marker in (
                        "requests per day limit exceeded",
                        "quota exceeded for metric",
                        "daily quota",
                    )
                )
                retryable = (status == 429 and not daily_quota_exhausted) or (
                    isinstance(status, int) and status >= 500
                )
                if retryable and attempts < 5 and self.calls_this_run < self.max_calls:
                    if status == 429:
                        rate_limit_retries += 1
                    self.limiter.sleep(min(2 ** (attempts - 1), 30))
                    continue
                self._record(
                    {
                        "timestamp": datetime.now(UTC).isoformat(),
                        "provider": self.provider,
                        "model": self.model,
                        "prompt_sha256": prompt_hash,
                        "cache_hit": False,
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "estimated_cost_usd": None,
                        "api_attempts": attempts,
                        "http_429_responses": rate_limit_responses,
                        "http_429_retries": rate_limit_retries,
                        "provider_error_type": type(error).__name__,
                        "provider_status": status,
                        "provider_error_message": safe_message,
                        "call_label": call_label,
                        "chunk_ids": chunk_ids or [],
                    }
                )
                status_text = f"HTTP {status}: " if status else ""
                raise LLMCallError(
                    f"{self.provider} request failed ({status_text}{safe_message})",
                    original_type=type(error).__name__,
                    original_message=safe_message,
                    status=status,
                ) from None

        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(result)
        history: list[dict[str, Any]] = []
        if cache_path.exists():
            previous = json.loads(cache_path.read_text(encoding="utf-8"))
            history.extend(previous.get("call_history", []))
            if previous.get("raw_response") is not None and (
                not history or history[-1].get("raw_response") != previous.get("raw_response")
            ):
                history.append(
                    {
                        key: previous.get(key)
                        for key in ("full_prompt", "parameters", "raw_response")
                    }
                )
        payload["cache_hit"] = False
        payload["full_prompt"] = prompt
        payload["parameters"] = {
            "provider": self.provider,
            "model": self.model,
            "max_output_tokens": max_output_tokens,
            "response_schema": response_schema,
        }
        payload["raw_response"] = result.text
        history.append(
            {
                "full_prompt": prompt,
                "parameters": payload["parameters"],
                "raw_response": result.text,
            }
        )
        payload["call_history"] = history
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
                "http_429_retries": rate_limit_retries,
                "call_label": call_label,
                "chunk_ids": chunk_ids or [],
            }
        )
        return result


def _permission_hint(error: Exception) -> str:
    text = f"{type(error).__name__}: {error}".lower()
    if "llm_api_key is not configured" in text:
        return "Permission needed: make LLM_API_KEY available to this worktree process or its ignored repo-root .env file."
    if "llm_model is required" in text:
        return "Action needed: set LLM_MODEL to an available text-generation model."
    if (
        "404" in text
        and "model" in text
        and any(phrase in text for phrase in ("not found", "no longer available", "unavailable"))
    ):
        return (
            "Action needed: set LLM_MODEL to an available model. Gemini's response recommends "
            "gemini-3.5-flash-lite; no network permission issue was reported."
        )
    if any(word in text for word in ("timeout", "connection", "network", "dns", "socket")):
        return "Permission needed: outbound HTTPS access to the configured model provider API."
    if any(word in text for word in ("401", "403", "unauthorized", "forbidden", "api key")):
        return "Permission needed: provider API access for this key/model, including account or project authorization."
    if any(word in text for word in ("429", "quota", "rate limit")):
        return "Permission needed: provider quota or rate-limit capacity for one request."
    return "Permission needed: access to the configured provider and model; check outbound network and provider authorization."


def check_provider() -> int:
    present = bool(os.environ.get("LLM_API_KEY"))
    print(f"LLM_API_KEY present: {present}")
    model = "(unset)"
    started = perf_counter()
    try:
        provider = selected_provider()
        model = selected_model(provider)
        client = CachedLLM(provider=provider, model=model, max_calls=1)
        result = client.complete(
            "Reply with the single word OK",
            max_output_tokens=5,
            call_label="qa.llm --check",
            force_refresh=True,
        )
    except Exception as error:  # noqa: BLE001 - CLI reports sanitized diagnostics only
        elapsed = perf_counter() - started
        if isinstance(error, LLMCallError):
            error_type = error.original_type
            message = redact_secrets(error.original_message)
        else:
            error_type = type(error).__name__
            message = redact_secrets(str(error))
        print("Status: blocked")
        print(f"Model: {model}")
        print(f"Latency: {elapsed:.3f}s")
        print(f"Error type: {error_type}")
        print(f"Error message: {message}")
        print(_permission_hint(error))
        return 1
    elapsed = perf_counter() - started
    print("Status: success")
    print(f"Model: {result.model}")
    print(f"Latency: {elapsed:.3f}s")
    print(f"Token usage: input={result.prompt_tokens}, output={result.completion_tokens}")
    return 0


def list_models() -> int:
    provider = selected_provider()
    try:
        adapter = make_adapter(provider)
        for name in available_model_names(provider, adapter):
            print(name)
    except Exception as error:  # noqa: BLE001 - sanitized diagnostics go to stderr
        if isinstance(error, LLMCallError):
            error_type = error.original_type
            message = redact_secrets(error.original_message)
        else:
            error_type = type(error).__name__
            message = redact_secrets(str(error))
        print(f"{error_type}: {message}", file=sys.stderr)
        return 1
    return 0


def main() -> None:
    if sys.argv[1:] == ["--check"]:
        raise SystemExit(check_provider())
    if sys.argv[1:] == ["--list-models"]:
        raise SystemExit(list_models())
    print("Usage: python -m qa.llm --check | --list-models", file=sys.stderr)
    raise SystemExit(2)


if __name__ == "__main__":
    main()
