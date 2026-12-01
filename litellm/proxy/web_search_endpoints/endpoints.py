"""
Sync web-search API (共识 H1/H2/H3/H4).

POST /v1/web-search — {query, model=web-search, count?, freshness?, summary?}
"""

from __future__ import annotations

from typing import Any, Final

from fastapi import APIRouter, Depends, Request
from fastapi.responses import ORJSONResponse

from litellm._logging import verbose_proxy_logger
from litellm.llms.bocha.web_search import BochaWebSearchClient
from litellm.proxy._types import ProxyException, UserAPIKeyAuth
from litellm.proxy.auth.user_api_key_auth import user_api_key_auth
from litellm.proxy.web_search_endpoints.cost import LOGICAL_MODEL, web_search_cost_usd
from litellm.proxy.web_search_endpoints.spend import log_web_search_spend

router: Final = APIRouter()


def _assert_web_search_allowed(user_api_key_dict: UserAPIKeyAuth, model: str) -> None:
    """H3: if key has an explicit models allowlist, web-search must be listed."""
    models = getattr(user_api_key_dict, "models", None) or []
    if not models:
        return
    normalized = {str(m) for m in models}
    if model not in normalized and "*" not in normalized and LOGICAL_MODEL not in normalized:
        raise ProxyException(
            message=(
                f"Model '{model}' is not allowed for this key. "
                f"Ask an admin to allowlist {LOGICAL_MODEL}."
            ),
            type="invalid_request_error",
            param="model",
            code=403,
        )


def _prisma() -> Any | None:
    try:
        from litellm.proxy.proxy_server import prisma_client

        return prisma_client
    except Exception:
        return None


def _parse_count(body: dict[str, Any]) -> int:
    raw = body.get("count", body.get("max_results", 10))
    try:
        n = int(raw)
    except (TypeError, ValueError) as e:
        raise ProxyException(
            message="count must be an integer 1–50",
            type="invalid_request_error",
            param="count",
            code=400,
        ) from e
    if n < 1 or n > 50:
        raise ProxyException(
            message="count must be between 1 and 50",
            type="invalid_request_error",
            param="count",
            code=400,
        )
    return n


@router.post(
    "/v1/web-search",
    dependencies=[Depends(user_api_key_auth)],
    tags=["search", "web-search"],
)
@router.post(
    "/web-search",
    dependencies=[Depends(user_api_key_auth)],
    include_in_schema=False,
)
async def create_web_search(
    request: Request,
    user_api_key_dict: UserAPIKeyAuth = Depends(user_api_key_auth),
):
    body = await request.json()
    if not isinstance(body, dict):
        raise ProxyException(
            message="JSON body required",
            type="invalid_request_error",
            param=None,
            code=400,
        )

    query = body.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ProxyException(
            message="query must be a non-empty string",
            type="invalid_request_error",
            param="query",
            code=400,
        )

    model = str(body.get("model") or LOGICAL_MODEL)
    if model not in {LOGICAL_MODEL, "bocha", "bocha/web-search"}:
        raise ProxyException(
            message=f"Unsupported model '{model}'. Use '{LOGICAL_MODEL}'.",
            type="invalid_request_error",
            param="model",
            code=400,
        )
    _assert_web_search_allowed(user_api_key_dict, LOGICAL_MODEL)

    count = _parse_count(body)
    freshness = body.get("freshness", "noLimit")
    if freshness is not None and not isinstance(freshness, str):
        raise ProxyException(
            message="freshness must be a string",
            type="invalid_request_error",
            param="freshness",
            code=400,
        )
    summary = body.get("summary", True)
    if not isinstance(summary, bool):
        raise ProxyException(
            message="summary must be a boolean",
            type="invalid_request_error",
            param="summary",
            code=400,
        )
    include = body.get("include")
    exclude = body.get("exclude")
    if include is not None and not isinstance(include, str):
        raise ProxyException(
            message="include must be a string",
            type="invalid_request_error",
            param="include",
            code=400,
        )
    if exclude is not None and not isinstance(exclude, str):
        raise ProxyException(
            message="exclude must be a string",
            type="invalid_request_error",
            param="exclude",
            code=400,
        )
    debug_provider = bool(body.get("debug_provider") or False)

    try:
        client = BochaWebSearchClient()
        result = await client.search(
            query.strip(),
            count=count,
            freshness=freshness,
            summary=summary,
            include=include,
            exclude=exclude,
        )
    except ValueError as e:
        raise ProxyException(
            message=str(e),
            type="invalid_request_error",
            param=None,
            code=400,
        ) from e
    except Exception as e:
        verbose_proxy_logger.exception("web-search upstream failed: %s", e)
        raise ProxyException(
            message=f"Upstream web-search failed: {e}",
            type="api_error",
            param=None,
            code=502,
        ) from e

    spend = await log_web_search_spend(
        prisma_client=_prisma(),
        user_api_key_dict=user_api_key_dict,
        query=result.query,
        result_count=len(result.pages),
        log_id=result.log_id,
        include_provider_debug=debug_provider,
    )

    content: dict[str, Any] = {
        "object": "web_search",
        "model": LOGICAL_MODEL,
        "query": result.query,
        "results": [p.to_public() for p in result.pages],
        "usage": {"queries": 1},
        "cost": {"total_cost": spend if spend > 0 else web_search_cost_usd(1)},
    }
    if debug_provider:
        content["provider"] = "bocha"
        if result.log_id:
            content["upstream_log_id"] = result.log_id

    return ORJSONResponse(status_code=200, content=content)
