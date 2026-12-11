"""Open and partner models (MaaS) through Agent Platform's OpenAI-compatible endpoint.

Auth is an ADC bearer token (1 h lifetime), refreshed before it expires.
spec.reasoning is merged into the request body as-is, e.g. {"reasoning_effort": "low"}
or {"chat_template_kwargs": {"enable_thinking": false}}.
"""

from __future__ import annotations

import asyncio

import google.auth
import google.auth.transport.requests
from openai import AsyncOpenAI

from bench.clients.base import Client, ModelSpec, Request, Response, now

_SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]
_FINISH = {"stop": "stop", "length": "length", "content_filter": "refusal"}


def billed_output_tokens(usage) -> int:
    """Output tokens incl. reasoning. Providers differ: gpt-oss counts reasoning inside
    completion_tokens, xAI reports it only in completion_tokens_details.reasoning_tokens.
    total - prompt is the billed output in both cases."""
    if usage is None:
        return 0
    if usage.total_tokens is not None and usage.prompt_tokens is not None:
        return max(usage.completion_tokens or 0, usage.total_tokens - usage.prompt_tokens)
    return usage.completion_tokens or 0


def base_url(project: str, region: str) -> str:
    host = "aiplatform.googleapis.com" if region == "global" else f"{region}-aiplatform.googleapis.com"
    return f"https://{host}/v1/projects/{project}/locations/{region}/endpoints/openapi"


class MaasClient(Client):
    def __init__(self, spec: ModelSpec, project: str):
        super().__init__(spec, project)
        self.credentials, _ = google.auth.default(scopes=_SCOPES)
        self.token_lock = asyncio.Lock()
        self.client = AsyncOpenAI(base_url=base_url(project, spec.region), api_key="pending", max_retries=0)

    async def _ensure_token(self) -> None:
        async with self.token_lock:
            if not self.credentials.valid:
                await asyncio.to_thread(self.credentials.refresh, google.auth.transport.requests.Request())
            self.client.api_key = self.credentials.token

    async def _call(self, req: Request) -> Response:
        await self._ensure_token()
        messages = ([{"role": "system", "content": req.system}] if req.system else []) + [
            {"role": "user", "content": req.user}
        ]
        sent: dict = {"max_tokens": self.spec.max_output_tokens, **self.spec.reasoning}
        kwargs: dict = {"model": self.spec.model_id, "messages": messages,
                        "max_tokens": self.spec.max_output_tokens}
        if self.spec.temperature is not None:
            kwargs["temperature"] = sent["temperature"] = self.spec.temperature
        if self.spec.reasoning:
            kwargs["extra_body"] = dict(self.spec.reasoning)
        start = now()
        resp = await self.client.chat.completions.create(**kwargs)
        latency = now() - start
        choice = resp.choices[0]
        usage = resp.usage
        details = usage.completion_tokens_details if usage else None
        extra = choice.message.model_extra or {}
        return Response(
            text=choice.message.content or "",
            finish_reason=_FINISH.get(choice.finish_reason or "", "other"),
            finish_reason_raw=choice.finish_reason or "NONE",
            returned_model_id=resp.model or "",
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=billed_output_tokens(usage),
            thinking_tokens=details.reasoning_tokens if details else None,
            latency_s=latency,
            sent=sent,
            extra={"has_reasoning_content": bool(extra.get("reasoning_content"))},
        )
