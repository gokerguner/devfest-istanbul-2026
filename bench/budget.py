"""Cost estimates and the ledger of every billed call (runs/ledger.jsonl)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from bench.clients.base import ModelSpec
from bench.config import RUNS, env

LEDGER = RUNS / "ledger.jsonl"


def cost_usd(spec: ModelSpec, input_tokens: int, output_tokens: int) -> float | None:
    if spec.price_in_per_mtok is None or spec.price_out_per_mtok is None:
        return None
    return (input_tokens * spec.price_in_per_mtok + output_tokens * spec.price_out_per_mtok) / 1e6


def record(purpose: str, spec: ModelSpec, input_tokens: int, output_tokens: int,
           thinking_tokens: int | None, run_id: str | None = None, item_id: str | None = None,
           error: str | None = None) -> float | None:
    cost = cost_usd(spec, input_tokens, output_tokens)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "purpose": purpose, "run_id": run_id, "model_key": spec.key, "model_id": spec.model_id,
        "item_id": item_id, "input_tokens": input_tokens, "output_tokens": output_tokens,
        "thinking_tokens": thinking_tokens, "cost_usd": cost, "error": error,
    }
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return cost


def spent_usd() -> float:
    if not LEDGER.exists():
        return 0.0
    total = 0.0
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if line.strip():
            total += json.loads(line).get("cost_usd") or 0.0
    return total


def remaining_usd() -> float:
    return float(env("BUDGET_USD", "80")) - spent_usd()
