"""asr-file cost + in-memory job store tests."""

import pytest

from litellm.proxy.asr_file_endpoints.cost import asr_file_cost_usd
from litellm.proxy.asr_file_endpoints.job_store import (
    ASRFileJob,
    clear_memory_for_tests,
    get_job,
    insert_job,
    new_job_id,
    update_job,
)
from litellm.proxy.asr_file_endpoints.spend import _json_str, log_asr_file_spend_if_needed


def test_asr_file_cost_positive_for_one_hour():
    # ~$0.04 / hour
    cost = asr_file_cost_usd(3600.0)
    assert 0.01 < cost < 0.1


def test_asr_file_cost_zero_for_empty():
    assert asr_file_cost_usd(0) == 0.0


@pytest.mark.asyncio
async def test_job_store_memory_roundtrip():
    clear_memory_for_tests()
    job = ASRFileJob(
        id=new_job_id(),
        upstream_task_id="up-1",
        model="asr-file",
        file_url="https://example.com/a.mp3",
        status="PENDING",
        token_hash="tok",
    )
    await insert_job(job, None)
    got = await get_job(job.id, None)
    assert got is not None
    assert got.status == "PENDING"
    got.status = "SUCCEEDED"
    got.text = "hello"
    got.duration_ms = 1000
    await update_job(got, None)
    again = await get_job(job.id, None)
    assert again is not None
    assert again.text == "hello"
    assert again.to_public()["text"] == "hello"


def test_spend_json_str_serializes_list_and_dict():
    assert _json_str([]) == "[]"
    assert '"asr_file": true' in _json_str({"asr_file": True})


@pytest.mark.asyncio
async def test_spend_logged_without_prisma():
    clear_memory_for_tests()
    job = ASRFileJob(
        id=new_job_id(),
        upstream_task_id="up-2",
        model="asr-file",
        file_url="https://example.com/a.mp3",
        status="SUCCEEDED",
        text="ok",
        duration_ms=1698,
        token_hash="tok",
    )
    await insert_job(job, None)

    class _Key:
        token = "tok"
        user_id = "u1"
        team_id = None
        org_id = None
        end_user_id = None

    out = await log_asr_file_spend_if_needed(job, prisma_client=None, user_api_key_dict=_Key())
    assert out.spend_logged is True
    assert out.spend is not None and out.spend > 0
