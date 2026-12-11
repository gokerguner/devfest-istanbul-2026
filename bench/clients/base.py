"""Common request/response types, retries and the client factory."""

from __future__ import annotations

import asyncio
import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel

RETRY_STATUS = {408, 429, 500, 502, 503, 504}
MAX_ATTEMPTS = 6


class ModelSpec(BaseModel):
    """One entry of configs/models.yaml (or candidates.yaml before smoke)."""

    key: str
    provider: Literal["gemini", "claude", "maas"]
    model_id: str
    region: str = "global"
    price_in_per_mtok: float | None = None
    price_out_per_mtok: float | None = None
    price_read_date: str | None = None
    # Provider-specific reasoning settings sent with every request (see each client).
    reasoning: dict[str, Any] = {}
    # None = not sent (the API has no such parameter); the reason goes in `notes`.
    temperature: float | None = 0.0
    max_output_tokens: int = 8192
    concurrency: int = 8
    # Filled in by `bench smoke`: the model id the API reported back.
    returned_model_id: str | None = None
    notes: str = ""


def load_specs(path: Path) -> dict[str, ModelSpec]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {key: ModelSpec(key=key, **entry) for key, entry in (raw.get("models") or {}).items()}


@dataclass
class Request:
    user: str
    system: str | None = None


@dataclass
class Response:
    text: str
    finish_reason: str  # stop | length | refusal | other
    finish_reason_raw: str
    returned_model_id: str
    input_tokens: int
    output_tokens: int  # billed output, thinking included
    thinking_tokens: int | None
    latency_s: float
    sent: dict[str, Any]  # request parameters actually sent (without the prompt text)
    extra: dict[str, Any] = field(default_factory=dict)


class CallError(Exception):
    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(message)
        self.kind, self.status = kind, status


class Client(ABC):
    def __init__(self, spec: ModelSpec, project: str):
        self.spec = spec
        self.project = project
        self.semaphore = asyncio.Semaphore(spec.concurrency)

    @abstractmethod
    async def _call(self, req: Request) -> Response: ...

    async def complete(self, req: Request) -> Response:
        """Call with bounded concurrency; back off exponentially on 429/5xx/timeouts only."""
        async with self.semaphore:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    return await self._call(req)
                except Exception as exc:  # noqa: BLE001 - classified below
                    status = _status_of(exc)
                    retryable = status in RETRY_STATUS or _is_timeout(exc)
                    if not retryable or attempt == MAX_ATTEMPTS:
                        kind = "timeout" if _is_timeout(exc) else f"http_{status}" if status else "error"
                        raise CallError(kind, f"{type(exc).__name__}: {exc}"[:2000], status) from exc
                    await asyncio.sleep(min(60.0, 2.0**attempt) * (0.5 + random.random()))
        raise AssertionError("unreachable")


def _status_of(exc: Exception) -> int | None:
    for attr in ("status_code", "code", "status"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    response = getattr(exc, "response", None)
    return getattr(response, "status_code", None)


def _is_timeout(exc: Exception) -> bool:
    return isinstance(exc, (asyncio.TimeoutError, TimeoutError)) or "timeout" in type(exc).__name__.lower()


def now() -> float:
    return time.perf_counter()


def make_client(spec: ModelSpec, project: str) -> Client:
    if spec.provider == "gemini":
        from bench.clients.gemini import GeminiClient

        return GeminiClient(spec, project)
    if spec.provider == "claude":
        from bench.clients.claude import ClaudeClient

        return ClaudeClient(spec, project)
    from bench.clients.maas_openai import MaasClient

    return MaasClient(spec, project)
