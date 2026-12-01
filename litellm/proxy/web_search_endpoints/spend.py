"""Log spend for web-search only after a successful upstream search (H4)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from litellm._logging import verbose_proxy_logger
from litellm.proxy.web_search_endpoints.cost import LOGICAL_MODEL, web_search_cost_usd


def _json_str(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


async def log_web_search_spend(
    *,
    prisma_client: Any | None,
    user_api_key_dict: Any,
    query: str,
    result_count: int,
    log_id: str | None,
    include_provider_debug: bool = False,
) -> float:
    """Insert SpendLogs row + bump key spend. Returns USD charged (0 if skipped)."""
    spend = web_search_cost_usd(1)
    if prisma_client is None:
        return spend

    request_id = f"web-search-{uuid4().hex}"
    try:
        now = datetime.now(timezone.utc)
        token = getattr(user_api_key_dict, "token", None) or ""
        meta: dict[str, Any] = {
            "web_search": True,
            "query": query[:500],
            "result_count": result_count,
        }
        if log_id:
            meta["upstream_log_id"] = log_id
        if include_provider_debug:
            meta["provider"] = "bocha"

        payload = {
            "request_id": request_id,
            "call_type": "web_search",
            "api_key": token or "",
            "spend": spend,
            "total_tokens": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "startTime": now,
            "endTime": now,
            "completionStartTime": now,
            "model": LOGICAL_MODEL,
            "model_id": LOGICAL_MODEL,
            "model_group": LOGICAL_MODEL,
            "api_base": "",
            "user": getattr(user_api_key_dict, "user_id", None) or "",
            "metadata": _json_str(meta),
            "cache_hit": "None",
            "cache_key": "None",
            "request_tags": _json_str([]),
            "team_id": getattr(user_api_key_dict, "team_id", None),
            "organization_id": getattr(user_api_key_dict, "org_id", None),
            "end_user": getattr(user_api_key_dict, "end_user_id", None),
            "custom_llm_provider": "bocha",
            "messages": _json_str({}),
            "response": _json_str({"result_count": result_count}),
            "status": "success",
            "litellm_call_id": request_id,
        }
        await prisma_client.insert_data(data=payload, table_name="spend")

        if token and spend > 0:
            try:
                from litellm.repositories.verification_token_repository import (
                    VerificationTokenRepository,
                )

                await VerificationTokenRepository(prisma_client).table.update(
                    where={"token": token},
                    data={"spend": {"increment": spend}},
                )
            except Exception as e:
                verbose_proxy_logger.debug("web-search key spend bump skipped: %s", e)
    except Exception as e:
        verbose_proxy_logger.exception("web-search spend log failed: %s", e)
        return 0.0

    return spend
