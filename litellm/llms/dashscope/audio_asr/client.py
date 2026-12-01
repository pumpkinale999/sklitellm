"""
DashScope 录音文件转写客户端（异步 submit + fetch）。

共识：H1 file_url / H5 diarization 默认关 / 上游 paraformer-v2。
不经 OpenAI multipart；调用方负责公网可拉 URL。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from litellm.llms.custom_httpx.http_handler import (
    AsyncHTTPHandler,
    get_async_httpx_client,
)
from litellm.llms.dashscope.common_utils import (
    DASHSCOPE_DEFAULT_ORIGIN,
    DASHSCOPE_NATIVE_V1_PATH,
    resolve_dashscope_endpoints,
    resolve_dashscope_family_api_key,
)
from litellm.secret_managers.main import get_secret_str

DEFAULT_UPSTREAM_MODEL: Final = "paraformer-v2"
_TRANSCRIPTION_PATH: Final = f"{DASHSCOPE_NATIVE_V1_PATH}/services/audio/asr/transcription"
_TASKS_PATH: Final = f"{DASHSCOPE_NATIVE_V1_PATH}/tasks"


@dataclass(frozen=True, slots=True)
class FileASRSubmitResult:
    task_id: str
    task_status: str
    request_id: str | None = None
    raw: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class FileASRResult:
    task_id: str
    task_status: str
    text: str | None = None
    duration_ms: int | None = None
    transcription_url: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    raw: dict[str, Any] | None = None

    @property
    def duration_seconds(self) -> float | None:
        if self.duration_ms is None:
            return None
        return self.duration_ms / 1000.0

    @property
    def is_terminal(self) -> bool:
        return self.task_status in {"SUCCEEDED", "FAILED", "CANCELED", "UNKNOWN"}


def _native_origin(api_base: str | None) -> str:
    endpoints = resolve_dashscope_endpoints(api_base)
    if endpoints is not None:
        return endpoints.origin
    return (api_base or DASHSCOPE_DEFAULT_ORIGIN).rstrip("/")


def _auth_headers(api_key: str, *, async_submit: bool = False) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if async_submit:
        headers["X-DashScope-Async"] = "enable"
    return headers


def _extract_transcript_payload(data: dict[str, Any]) -> tuple[str | None, int | None]:
    texts: list[str] = []
    for channel in data.get("transcripts") or []:
        if isinstance(channel, dict) and channel.get("text"):
            texts.append(str(channel["text"]))
    text = "\n".join(texts) if texts else None
    props = data.get("properties") if isinstance(data.get("properties"), dict) else {}
    duration_ms = props.get("original_duration_in_milliseconds")
    if duration_ms is None:
        duration_ms = props.get("content_duration_in_milliseconds")
    try:
        duration_i = int(duration_ms) if duration_ms is not None else None
    except (TypeError, ValueError):
        duration_i = None
    return text, duration_i


class DashScopeFileASRClient:
    """Minimal async client for DashScope file ASR."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_base: str | None = None,
        http_client: AsyncHTTPHandler | None = None,
    ) -> None:
        resolved = resolve_dashscope_family_api_key("dashscope", api_key) or get_secret_str(
            "DASHSCOPE_API_KEY"
        )
        if not resolved:
            raise ValueError(
                "Missing DASHSCOPE_API_KEY. Set the environment variable or pass api_key."
            )
        self.api_key: Final = resolved
        self.origin: Final = _native_origin(api_base or get_secret_str("DASHSCOPE_API_BASE"))
        self._http = http_client or get_async_httpx_client(llm_provider="dashscope")

    async def submit(
        self,
        file_url: str,
        *,
        model: str = DEFAULT_UPSTREAM_MODEL,
        language_hints: list[str] | None = None,
        diarization_enabled: bool = False,
        speaker_count: int | None = None,
    ) -> FileASRSubmitResult:
        if not file_url.startswith(("http://", "https://")):
            raise ValueError("file_url must be an http(s) URL")
        hints = language_hints or ["zh", "en"]
        parameters: dict[str, Any] = {
            "language_hints": hints,
            "diarization_enabled": bool(diarization_enabled),
        }
        if diarization_enabled and speaker_count is not None:
            parameters["speaker_count"] = speaker_count
        body = {
            "model": model,
            "input": {"file_urls": [file_url]},
            "parameters": parameters,
        }
        url = f"{self.origin}{_TRANSCRIPTION_PATH}"
        response = await self._http.post(
            url=url,
            headers=_auth_headers(self.api_key, async_submit=True),
            json=body,
        )
        payload = response.json()
        output = payload.get("output") if isinstance(payload, dict) else None
        if not isinstance(output, dict) or not output.get("task_id"):
            raise RuntimeError(f"DashScope ASR submit missing task_id: {payload!r}")
        return FileASRSubmitResult(
            task_id=str(output["task_id"]),
            task_status=str(output.get("task_status") or "PENDING"),
            request_id=str(payload.get("request_id")) if payload.get("request_id") else None,
            raw=payload if isinstance(payload, dict) else None,
        )

    async def fetch(self, task_id: str) -> FileASRResult:
        url = f"{self.origin}{_TASKS_PATH}/{task_id}"
        response = await self._http.post(
            url=url,
            headers=_auth_headers(self.api_key, async_submit=False),
        )
        payload = response.json()
        if not isinstance(payload, dict):
            raise RuntimeError(f"DashScope ASR fetch unexpected payload: {payload!r}")
        output = payload.get("output") if isinstance(payload.get("output"), dict) else {}
        status = str(output.get("task_status") or payload.get("code") or "UNKNOWN")
        results = output.get("results") if isinstance(output.get("results"), list) else []
        text: str | None = None
        duration_ms: int | None = None
        transcription_url: str | None = None
        error_code: str | None = None
        error_message: str | None = None

        for item in results:
            if not isinstance(item, dict):
                continue
            sub = str(item.get("subtask_status") or "")
            if sub == "FAILED":
                error_code = str(item.get("code") or error_code or "FAILED")
                error_message = str(item.get("message") or error_message or "")
            url_candidate = item.get("transcription_url")
            if sub == "SUCCEEDED" and isinstance(url_candidate, str) and url_candidate:
                transcription_url = url_candidate
                text, duration_ms = await self._download_transcript(url_candidate)
                break

        if status == "FAILED" and error_code is None:
            error_code = str(payload.get("code") or "FAILED")
            error_message = str(payload.get("message") or output.get("message") or "")

        return FileASRResult(
            task_id=task_id,
            task_status=status,
            text=text,
            duration_ms=duration_ms,
            transcription_url=transcription_url,
            error_code=error_code,
            error_message=error_message,
            raw=payload,
        )

    async def _download_transcript(self, transcription_url: str) -> tuple[str | None, int | None]:
        response = await self._http.get(url=transcription_url)
        data = response.json()
        if not isinstance(data, dict):
            return None, None
        return _extract_transcript_payload(data)


def parse_submit_response_for_tests(payload: dict[str, Any]) -> FileASRSubmitResult:
    """Pure helper for unit tests (no network)."""
    output = payload.get("output") or {}
    return FileASRSubmitResult(
        task_id=str(output["task_id"]),
        task_status=str(output.get("task_status") or "PENDING"),
        request_id=str(payload["request_id"]) if payload.get("request_id") else None,
        raw=payload,
    )


def parse_transcript_json_for_tests(data: dict[str, Any]) -> tuple[str | None, int | None]:
    return _extract_transcript_payload(data)
