from openai.types import CompletionUsage
from openai.types.completion_usage import CompletionTokensDetails

from bench.clients.maas_openai import billed_output_tokens


def test_reasoning_reported_outside_completion_is_billed():
    # xAI shape seen 2026-12-11: total = prompt + completion + reasoning
    u = CompletionUsage(prompt_tokens=213, completion_tokens=2, total_tokens=464,
                        completion_tokens_details=CompletionTokensDetails(reasoning_tokens=249))
    assert billed_output_tokens(u) == 251


def test_reasoning_inside_completion_is_not_double_counted():
    # gpt-oss shape: total = prompt + completion, reasoning already inside completion
    u = CompletionUsage(prompt_tokens=78, completion_tokens=37, total_tokens=115)
    assert billed_output_tokens(u) == 37


def test_missing_usage():
    assert billed_output_tokens(None) == 0
