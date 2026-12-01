"""web-search normalize + cost + spend helpers."""

from __future__ import annotations

import pytest

from litellm.llms.bocha.web_search.client import _normalize_pages
from litellm.proxy.web_search_endpoints.cost import web_search_cost_usd
from litellm.proxy.web_search_endpoints.spend import _json_str, log_web_search_spend


def test_normalize_pages_from_bocha_envelope():
    payload = {
        "code": 200,
        "log_id": "abc",
        "data": {
            "webPages": {
                "value": [
                    {
                        "name": "示例医院官网",
                        "url": "https://example.com/hospital",
                        "snippet": "简介",
                        "summary": "较长摘要",
                        "siteName": "example.com",
                        "datePublished": "2025-01-02T03:04:05+08:00",
                    }
                ]
            }
        },
    }
    pages = _normalize_pages(payload)
    assert len(pages) == 1
    p = pages[0]
    assert p.title == "示例医院官网"
    assert p.url == "https://example.com/hospital"
    assert p.snippet == "简介"
    assert p.summary == "较长摘要"
    assert p.site == "example.com"
    assert p.published_at.startswith("2025-01-02")
    pub = p.to_public()
    assert pub["site"] == "example.com"
    assert "summary" in pub


def test_normalize_pages_empty_on_bad_shape():
    assert _normalize_pages({"code": 200, "data": {}}) == []
    assert _normalize_pages({}) == []


def test_web_search_cost_positive():
    cost = web_search_cost_usd(1)
    assert cost > 0
    assert web_search_cost_usd(0) == 0.0
    assert web_search_cost_usd(3) == pytest.approx(cost * 3)


def test_json_str_for_spend_metadata():
    assert '"web_search": true' in _json_str({"web_search": True})


@pytest.mark.asyncio
async def test_log_web_search_spend_without_prisma():
    class _Key:
        token = "tok"
        user_id = "u1"
        team_id = None
        org_id = None
        end_user_id = None

    spend = await log_web_search_spend(
        prisma_client=None,
        user_api_key_dict=_Key(),
        query="测试医院",
        result_count=2,
        log_id="lid",
    )
    assert spend > 0
