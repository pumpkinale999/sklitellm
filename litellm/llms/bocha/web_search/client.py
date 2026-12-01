"""
Bocha Web Search client (sync request → structured pages).

Consensus: H1 logical name web-search; H2 sync; upstream Key via BOCHA_API_KEY.
Docs: https://docs.bocha.cn/api/web-search
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from litellm.llms.custom_httpx.http_handler import (
    AsyncHTTPHandler,
    get_async_httpx_client,
)
from litellm.secret_managers.main import get_secret_str

DEFAULT_API_BASE: Final = "https://api.bocha.cn"
_SEARCH_PATH: Final = "/v1/web-search"


@dataclass(frozen=True, slots=True)
class BochaWebSearchPage:
    title: str
    url: str
    snippet: str
    summary: str | None = None
    site: str | None = None
    published_at: str | None = None

    def to_public(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
        }
        if self.summary is not None:
            out["summary"] = self.summary
        if self.site is not None:
            out["site"] = self.site
        if self.published_at is not None:
            out["published_at"] = self.published_at
        return out


@dataclass(frozen=True, slots=True)
class BochaWebSearchResult:
    query: str
    pages: list[BochaWebSearchPage]
    log_id: str | None = None
    raw: dict[str, Any] | None = None


def _normalize_pages(payload: dict[str, Any]) -> list[BochaWebSearchPage]:
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if not isinstance(data, dict):
        return []
    web_pages = data.get("webPages") if isinstance(data.get("webPages"), dict) else {}
    values = web_pages.get("value") if isinstance(web_pages, dict) else None
    if not isinstance(values, list):
        return []
    pages: list[BochaWebSearchPage] = []
    for item in values:
        if not isinstance(item, dict):
            continue
        title = str(item.get("name") or item.get("title") or "")
        url = str(item.get("url") or "")
        snippet = str(item.get("snippet") or "")
        summary_raw = item.get("summary")
        summary = str(summary_raw) if summary_raw else None
        site_raw = item.get("siteName") or item.get("site")
        site = str(site_raw) if site_raw else None
        published = item.get("datePublished") or item.get("published_at")
        published_at = str(published) if published else None
        if not title and not url:
            continue
        pages.append(
            BochaWebSearchPage(
                title=title,
                url=url,
                snippet=snippet or (summary or ""),
                summary=summary,
                site=site,
                published_at=published_at,
            )
        )
    return pages


class BochaWebSearchClient:
    """Minimal async client for Bocha Web Search API."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_base: str | None = None,
        http_client: AsyncHTTPHandler | None = None,
    ) -> None:
        resolved = api_key or get_secret_str("BOCHA_API_KEY")
        if not resolved:
            raise ValueError(
                "Missing BOCHA_API_KEY. Set the environment variable or pass api_key."
            )
        self.api_key: Final = resolved
        base = (
            api_base
            or get_secret_str("BOCHA_API_BASE")
            or DEFAULT_API_BASE
        ).rstrip("/")
        self.api_base: Final = base
        self._http = http_client or get_async_httpx_client(llm_provider="bocha")

    async def search(
        self,
        query: str,
        *,
        count: int = 10,
        freshness: str | None = "noLimit",
        summary: bool = True,
        include: str | None = None,
        exclude: str | None = None,
    ) -> BochaWebSearchResult:
        q = (query or "").strip()
        if not q:
            raise ValueError("query must be a non-empty string")
        n = int(count)
        if n < 1 or n > 50:
            raise ValueError("count must be between 1 and 50")

        body: dict[str, Any] = {
            "query": q,
            "count": n,
            "summary": bool(summary),
        }
        if freshness:
            body["freshness"] = freshness
        if include:
            body["include"] = include
        if exclude:
            body["exclude"] = exclude

        url = f"{self.api_base}{_SEARCH_PATH}"
        response = await self._http.post(
            url=url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        try:
            payload = response.json()
        except Exception as e:
            raise RuntimeError(
                f"Bocha web-search non-JSON response status={response.status_code}: {e}"
            ) from e
        if not isinstance(payload, dict):
            raise RuntimeError(f"Bocha web-search unexpected payload: {payload!r}")

        code = payload.get("code")
        if code is not None and int(code) != 200:
            msg = payload.get("msg") or payload.get("message") or payload
            raise RuntimeError(f"Bocha web-search error code={code}: {msg}")

        if response.status_code >= 400:
            raise RuntimeError(
                f"Bocha web-search HTTP {response.status_code}: {payload}"
            )

        pages = _normalize_pages(payload)
        log_id = payload.get("log_id")
        return BochaWebSearchResult(
            query=q,
            pages=pages,
            log_id=str(log_id) if log_id else None,
            raw=payload,
        )
