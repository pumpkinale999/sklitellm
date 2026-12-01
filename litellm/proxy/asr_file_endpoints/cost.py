"""asr-file duration cost (USD). Fallback if model_prices missing."""

from __future__ import annotations

from typing import Final

# ≈ ¥0.288/hour ≈ $0.04/hour → per second
_DEFAULT_USD_PER_SECOND: Final = 0.04 / 3600.0
LOGICAL_MODEL: Final = "asr-file"
UPSTREAM_MODEL: Final = "paraformer-v2"
PRICING_MODEL: Final = "dashscope/paraformer-v2"


def asr_file_cost_usd(duration_seconds: float) -> float:
    if duration_seconds <= 0:
        return 0.0
    try:
        from litellm.cost_calculator import transcription_cost

        prompt_c, completion_c = transcription_cost(
            model=PRICING_MODEL,
            custom_llm_provider="dashscope",
            duration=duration_seconds,
        )
        total = float(prompt_c) + float(completion_c)
        if total > 0:
            return total
    except Exception:
        pass
    return duration_seconds * _DEFAULT_USD_PER_SECOND
