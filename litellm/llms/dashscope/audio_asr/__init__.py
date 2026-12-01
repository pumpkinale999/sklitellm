"""DashScope / 百炼录音文件 ASR（paraformer 异步）。"""

from litellm.llms.dashscope.audio_asr.client import (
    DashScopeFileASRClient,
    FileASRResult,
    FileASRSubmitResult,
)

__all__ = [
    "DashScopeFileASRClient",
    "FileASRResult",
    "FileASRSubmitResult",
]
