"""
Async file ASR API (共识 H1/H2/H3/H4/H5/H6).

POST /v1/audio/asr/file          — submit {file_url, model=asr-file, ...}
GET  /v1/audio/asr/file/tasks/{id} — lazy-refresh status; spend on first SUCCEEDED
"""

from __future__ import annotations

from typing import Any, Final

from fastapi import APIRouter, Depends, Request
from fastapi.responses import ORJSONResponse

from litellm._logging import verbose_proxy_logger
from litellm.llms.dashscope.audio_asr import DashScopeFileASRClient
from litellm.llms.dashscope.audio_asr.client import DEFAULT_UPSTREAM_MODEL
from litellm.proxy._types import ProxyException, UserAPIKeyAuth
from litellm.proxy.asr_file_endpoints.cost import LOGICAL_MODEL, UPSTREAM_MODEL
from litellm.proxy.asr_file_endpoints.job_store import (
    ASRFileJob,
    get_job,
    insert_job,
    new_job_id,
    update_job,
)
from litellm.proxy.asr_file_endpoints.spend import log_asr_file_spend_if_needed
from litellm.proxy.auth.user_api_key_auth import user_api_key_auth

router: Final = APIRouter()


def _assert_asr_model_allowed(user_api_key_dict: UserAPIKeyAuth, model: str) -> None:
    """H4: if key has an explicit models allowlist, asr-file must be listed."""
    models = getattr(user_api_key_dict, "models", None) or []
    if not models:
        # Empty list = unrestricted in LiteLLM; ops must not put asr-file on default tier keys.
        return
    normalized = {str(m) for m in models}
    if model not in normalized and "*" not in normalized and "asr-file" not in normalized:
        raise ProxyException(
            message=f"Model '{model}' is not allowed for this key. Ask an admin to allowlist asr-file.",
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


@router.post(
    "/v1/audio/asr/file",
    dependencies=[Depends(user_api_key_auth)],
    tags=["audio", "asr"],
)
@router.post(
    "/audio/asr/file",
    dependencies=[Depends(user_api_key_auth)],
    include_in_schema=False,
)
async def create_asr_file_task(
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
    file_url = body.get("file_url")
    if not isinstance(file_url, str) or not file_url.startswith(("http://", "https://")):
        raise ProxyException(
            message="file_url must be a public http(s) URL",
            type="invalid_request_error",
            param="file_url",
            code=400,
        )
    model = str(body.get("model") or LOGICAL_MODEL)
    if model not in {LOGICAL_MODEL, UPSTREAM_MODEL, f"dashscope/{UPSTREAM_MODEL}"}:
        raise ProxyException(
            message=f"Unsupported model '{model}'. Use '{LOGICAL_MODEL}'.",
            type="invalid_request_error",
            param="model",
            code=400,
        )
    _assert_asr_model_allowed(user_api_key_dict, LOGICAL_MODEL)

    diarization = bool(body.get("diarization_enabled") or False)
    speaker_count = body.get("speaker_count")
    language_hints = body.get("language_hints")
    if language_hints is not None and not isinstance(language_hints, list):
        raise ProxyException(
            message="language_hints must be a list of language codes",
            type="invalid_request_error",
            param="language_hints",
            code=400,
        )

    try:
        client = DashScopeFileASRClient()
        submitted = await client.submit(
            file_url,
            model=DEFAULT_UPSTREAM_MODEL,
            language_hints=list(language_hints) if language_hints else None,
            diarization_enabled=diarization,
            speaker_count=int(speaker_count) if speaker_count is not None else None,
        )
    except ValueError as e:
        raise ProxyException(message=str(e), type="invalid_request_error", param=None, code=400)
    except Exception as e:
        verbose_proxy_logger.exception("asr-file submit failed: %s", e)
        raise ProxyException(
            message=f"Upstream ASR submit failed: {e}",
            type="api_error",
            param=None,
            code=502,
        )

    job = ASRFileJob(
        id=new_job_id(),
        upstream_task_id=submitted.task_id,
        model=LOGICAL_MODEL,
        file_url=file_url,
        status=submitted.task_status or "PENDING",
        token_hash=str(getattr(user_api_key_dict, "token", "") or ""),
        user_id=getattr(user_api_key_dict, "user_id", None),
        team_id=getattr(user_api_key_dict, "team_id", None),
        end_user=getattr(user_api_key_dict, "end_user_id", None),
        diarization_enabled=diarization,
    )
    await insert_job(job, _prisma())
    return ORJSONResponse(status_code=202, content=job.to_public())


@router.get(
    "/v1/audio/asr/file/tasks/{task_id}",
    dependencies=[Depends(user_api_key_auth)],
    tags=["audio", "asr"],
)
@router.get(
    "/audio/asr/file/tasks/{task_id}",
    dependencies=[Depends(user_api_key_auth)],
    include_in_schema=False,
)
async def get_asr_file_task(
    task_id: str,
    user_api_key_dict: UserAPIKeyAuth = Depends(user_api_key_auth),
):
    prisma = _prisma()
    job = await get_job(task_id, prisma)
    if job is None:
        raise ProxyException(
            message=f"ASR task '{task_id}' not found",
            type="invalid_request_error",
            param="task_id",
            code=404,
        )

    token = str(getattr(user_api_key_dict, "token", "") or "")
    # Master / same key only (simple ownership). Empty token_hash = legacy/dev.
    if job.token_hash and token and job.token_hash != token:
        # Allow proxy_admin-style keys that have no model restriction? Keep strict for MVP.
        raise ProxyException(
            message="Not allowed to access this ASR task",
            type="invalid_request_error",
            param="task_id",
            code=403,
        )

    if job.status not in {"SUCCEEDED", "FAILED", "CANCELED"}:
        try:
            client = DashScopeFileASRClient()
            fetched = await client.fetch(job.upstream_task_id)
            job.status = fetched.task_status
            if fetched.task_status == "SUCCEEDED":
                job.text = fetched.text
                job.duration_ms = fetched.duration_ms
            elif fetched.task_status in {"FAILED", "CANCELED"}:
                job.error_code = fetched.error_code or fetched.task_status
                job.error_message = fetched.error_message or ""
            await update_job(job, prisma)
        except Exception as e:
            verbose_proxy_logger.exception("asr-file fetch failed: %s", e)
            raise ProxyException(
                message=f"Upstream ASR fetch failed: {e}",
                type="api_error",
                param=None,
                code=502,
            )

    if job.status == "SUCCEEDED" and not job.spend_logged:
        job = await log_asr_file_spend_if_needed(
            job, prisma_client=prisma, user_api_key_dict=user_api_key_dict
        )

    return ORJSONResponse(content=job.to_public())
