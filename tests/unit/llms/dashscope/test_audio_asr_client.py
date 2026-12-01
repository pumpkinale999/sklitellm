"""Unit tests for DashScope file ASR client helpers (no network)."""

from litellm.llms.dashscope.audio_asr.client import (
    parse_submit_response_for_tests,
    parse_transcript_json_for_tests,
)


def test_parse_submit_response():
    payload = {
        "request_id": "req-1",
        "output": {"task_id": "task-abc", "task_status": "PENDING"},
    }
    result = parse_submit_response_for_tests(payload)
    assert result.task_id == "task-abc"
    assert result.task_status == "PENDING"
    assert result.request_id == "req-1"


def test_parse_transcript_json():
    data = {
        "properties": {"original_duration_in_milliseconds": 1698},
        "transcripts": [{"channel_id": 0, "text": "欢迎您使用阿里云。"}],
    }
    text, duration_ms = parse_transcript_json_for_tests(data)
    assert text == "欢迎您使用阿里云。"
    assert duration_ms == 1698


def test_parse_transcript_joins_channels():
    data = {
        "properties": {},
        "transcripts": [
            {"text": "第一段"},
            {"text": "第二段"},
        ],
    }
    text, duration_ms = parse_transcript_json_for_tests(data)
    assert text == "第一段\n第二段"
    assert duration_ms is None
