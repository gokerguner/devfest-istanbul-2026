"""Claude through anthropic[vertex].

spec.reasoning: {"thinking": {"type": "adaptive"}, "effort": "low"}. On Opus 5.5
adaptive thinking cannot be disabled; effort goes in output_config. The SDK's
create() has no temperature parameter, so spec.temperature must be None.
"""

from __future__ import annotations

from anthropic import AsyncAnthropicVertex

from bench.clients.base import Client, ModelSpec, Request, Response, now

_FINISH = {"end_turn": "stop", "max_tokens": "length", "model_context_window_exceeded": "length",
           "refusal": "refusal"}


class ClaudeClient(Client):
    def __init__(self, spec: ModelSpec, project: str):
        super().__init__(spec, project)
        if spec.temperature is not None:
            raise ValueError("claude: temperature is not supported by the SDK; set it to null")
        self.client = AsyncAnthropicVertex(region=spec.region, project_id=project, max_retries=0)

    async def _call(self, req: Request) -> Response:
        kwargs: dict = {
            "model": self.spec.model_id,
            "max_tokens": self.spec.max_output_tokens,
            "messages": [{"role": "user", "content": req.user}],
        }
        if "thinking" in self.spec.reasoning:
            kwargs["thinking"] = self.spec.reasoning["thinking"]
        if "effort" in self.spec.reasoning:
            kwargs["output_config"] = {"effort": self.spec.reasoning["effort"]}
        if req.system:
            kwargs["system"] = req.system
        sent = {k: v for k, v in kwargs.items() if k not in ("messages", "system")}
        start = now()
        msg = await self.client.messages.create(**kwargs)
        latency = now() - start
        details = msg.usage.output_tokens_details
        return Response(
            text="".join(b.text for b in msg.content if b.type == "text"),
            finish_reason=_FINISH.get(msg.stop_reason or "", "other"),
            finish_reason_raw=msg.stop_reason or "NONE",
            returned_model_id=msg.model,
            input_tokens=msg.usage.input_tokens,
            output_tokens=msg.usage.output_tokens,
            thinking_tokens=details.thinking_tokens if details else None,
            latency_s=latency,
            sent=sent,
        )
