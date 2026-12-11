"""Gemini through google-genai in Agent Platform (enterprise) mode.

spec.reasoning: {"thinking_level": "LOW"}. Gemini 4 rejects thinking_budget and
MINIMAL, and ignores custom temperature (fixed at 1.0 per the model page).
"""

from __future__ import annotations

from google import genai
from google.genai import types

from bench.clients.base import Client, ModelSpec, Request, Response, now

_FINISH = {"STOP": "stop", "MAX_TOKENS": "length"}
_REFUSAL = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}


class GeminiClient(Client):
    def __init__(self, spec: ModelSpec, project: str):
        super().__init__(spec, project)
        self.client = genai.Client(enterprise=True, project=project, location=spec.region)

    async def _call(self, req: Request) -> Response:
        sent: dict = {"max_output_tokens": self.spec.max_output_tokens, **self.spec.reasoning}
        config = types.GenerateContentConfig(
            system_instruction=req.system,
            max_output_tokens=self.spec.max_output_tokens,
            thinking_config=types.ThinkingConfig(**self.spec.reasoning),
        )
        if self.spec.temperature is not None:
            config.temperature = self.spec.temperature
            sent["temperature"] = self.spec.temperature
        start = now()
        resp = await self.client.aio.models.generate_content(
            model=self.spec.model_id, contents=req.user, config=config
        )
        latency = now() - start
        cand = resp.candidates[0] if resp.candidates else None
        raw = cand.finish_reason.value if cand and cand.finish_reason else "NONE"
        usage = resp.usage_metadata
        thoughts = usage.thoughts_token_count or 0
        return Response(
            text=resp.text or "",
            finish_reason=_FINISH.get(raw, "refusal" if raw in _REFUSAL else "other"),
            finish_reason_raw=raw,
            returned_model_id=resp.model_version or "",
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=(usage.candidates_token_count or 0) + thoughts,
            thinking_tokens=thoughts,
            latency_s=latency,
            sent=sent,
        )
