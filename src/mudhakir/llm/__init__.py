from collections.abc import Callable

from mudhakir.config import Settings
from mudhakir.errors import StudyError

from .anthropic import AnthropicProvider
from .base import LLMProvider
from .mock import MockProvider
from .ollama import OllamaProvider
from .openai_compat import OpenAICompatibleProvider


def provider(cfg: Settings, warn: Callable[[str], None]) -> LLMProvider:
    if cfg.remote:
        if not cfg.allow_remote:
            raise StudyError(
                "يلزم السماح الصريح بإرسال النص خارج الجهاز / Remote inference requires --allow-remote"
            )
        warn("تحذير: سيُرسل النص خارج الجهاز / Warning: document sent to remote provider")
    if cfg.provider == "openai":
        return OpenAICompatibleProvider(cfg)
    if cfg.provider == "anthropic":
        return AnthropicProvider(cfg)
    if cfg.provider == "mock":
        return MockProvider()
    return OllamaProvider(cfg)
