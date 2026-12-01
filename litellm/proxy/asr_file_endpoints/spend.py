"""Log spend for asr-file only after SUCCEEDED (H6)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from litellm._logging import verbose_proxy_logger
from litellm.proxy.asr_file_endpoints.cost import LOGICAL_MODEL, asr_file_cost_usd
from litellm.proxy.asr_file_endpoints.job_store import ASRFileJob, update_job


def _json_str(value: Any) -> str:
    """Prisma Json columns need JSON strings (lists are not auto-dumped by jsonify_object)."""
    return json.dumps(value, ensure_ascii=False, default=str)


async def log_asr_file_spend_if_needed(
    job: ASRFileJob,
    *,
    prisma_client: Any | None,
    user_api_key_dict: Any,
) -> ASRFileJob:
    if job.status != "SUCCEEDED" or job.spend_logged:
        return job
    duration_s = (job.duration_ms or 0) / 1000.0
    spend = asr_file_cost_usd(duration_s)
    job.spend = spend
    job.spend_logged = True

    if prisma_client is None:
        return await update_job(job, prisma_client)

    try:
        now = datetime.now(timezone.utc)
        token = getattr(user_api_key_dict, "token", None) or job.token_hash
        # Match SpendLogsPayload: metadata / request_tags / messages / response are JSON strings.
        payload = {
            "request_id": job.id,
            "call_type": "asr_file",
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
            "user": getattr(user_api_key_dict, "user_id", None) or job.user_id or "",
            "metadata": _json_str(
                {
                    "asr_file": True,
                    "upstream_task_id": job.upstream_task_id,
                    "duration_ms": job.duration_ms,
                    "file_url": job.file_url,
                }
            ),
            "cache_hit": "None",
            "cache_key": "None",
            "request_tags": _json_str([]),
            "team_id": getattr(user_api_key_dict, "team_id", None) or job.team_id,
            "organization_id": getattr(user_api_key_dict, "org_id", None),
            "end_user": getattr(user_api_key_dict, "end_user_id", None) or job.end_user,
            "custom_llm_provider": "dashscope",
            "messages": _json_str({}),
            "response": _json_str({"text": (job.text or "")[:2000]}),
            "status": "success",
            "litellm_call_id": job.id,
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
                verbose_proxy_logger.debug("asr-file key spend bump skipped: %s", e)
    except Exception as e:
        verbose_proxy_logger.exception("asr-file spend log failed: %s", e)
        # Keep spend_logged False so a later poll can retry.
        job.spend_logged = False
        job.spend = None
        return await update_job(job, prisma_client)

    return await update_job(job, prisma_client)
