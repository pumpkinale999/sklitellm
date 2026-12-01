"""web-search per-query cost (USD). Fallback if model_prices missing."""

from __future__ import annotations

from typing import Final

# Bocha list price ¥0.036/call ≈ $0.005 at ~7.2 CNY/USD
_DEFAULT_USD_PER_QUERY: Final = 0.005
LOGICAL_MODEL: Final = "web-search"
UPSTREAM_PROVIDER: Final = "bocha"
PRICING_MODEL: Final = "bocha/web-search"


def web_search_cost_usd(queries: int = 1) -> float:
    n = max(0, int(queries))
    if n <= 0:
        return 0.0
    try:
        from litellm.utils import get_model_info

        info = get_model_info(
            model=PRICING_MODEL,
            custom_llm_provider=UPSTREAM_PROVIDER,
        )
        per = float(info.get("input_cost_per_query") or 0.0)
        if per > 0:
            return per * n
    except Exception:
        pass
    try:
        from litellm.utils import get_model_info

        info = get_model_info(
            model=LOGICAL_MODEL,
            custom_llm_provider=UPSTREAM_PROVIDER,
        )
        per = float(info.get("input_cost_per_query") or 0.0)
        if per > 0:
            return per * n
    except Exception:
        pass
    return _DEFAULT_USD_PER_QUERY * n
