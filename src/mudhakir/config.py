from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from mudhakir.errors import StudyError

GROQ_URL = "https://api.groq.com/openai/v1"
GROQ_MODEL = "openai/gpt-oss-20b"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    provider: Literal["ollama", "openai", "anthropic", "groq", "mock"] = "ollama"
    model: str = Field("qwen2.5:3b", min_length=1)
    base_url: str = ""
    allow_remote: bool = False
    max_mb: int = Field(25, ge=1, le=1024)
    max_pdf_mb: int = Field(200, ge=1, le=1024)
    chunk_size: int = Field(450, ge=5, le=4000)
    overlap: int = Field(35, ge=0)
    lang: Literal["ar", "en", "fr"] = "ar"
    ocr: bool = False
    whisper_model: str = ""
    embed_model: str = ""
    keep_digits: bool = False
    keep_marks: bool = False
    cache: bool = True

    def file_limit(self, ext: str) -> int:
        if ext == "pdf" and "max_mb" not in self.model_fields_set:
            return self.max_pdf_mb
        return self.max_mb

    @property
    def endpoint(self) -> str:
        return (
            self.base_url.rstrip("/")
            or {
                "ollama": "http://localhost:11434",
                "openai": "https://api.openai.com/v1",
                "anthropic": "https://api.anthropic.com/v1",
                "mock": "http://localhost",
                "groq": GROQ_URL,
            }[self.provider]
        )

    @property
    def remote(self) -> bool:
        return self.provider != "mock" and (
            urlsplit(self.endpoint).hostname not in {"localhost", "127.0.0.1", "::1"}
            or (self.provider == "ollama" and "cloud" in self.model.lower())
        )

    @model_validator(mode="after")
    def valid(self) -> Settings:
        if self.model.lower().startswith("gsk_"):
            raise ValueError("معرّف النموذج فقط / Expected model ID")
        if self.provider == "groq":
            if self.endpoint != GROQ_URL:
                raise ValueError("عنوان Groq ثابت / Groq endpoint is fixed")
            if "model" not in self.model_fields_set:
                self.model = GROQ_MODEL
        parts = urlsplit(self.endpoint)
        if (
            parts.scheme not in ("https", "http")
            or not parts.hostname
            or parts.username is not None
            or parts.query
            or parts.fragment
            or "\\" in self.endpoint
        ):
            raise ValueError("عنوان غير صالح / Invalid endpoint")
        if parts.port == 0 or self.overlap >= self.chunk_size:
            raise ValueError("تداخل أو منفذ غير صالح / Invalid overlap or port")
        return self


def config_path() -> Path:
    return Path.home() / ".config/mudhakir/config.toml"


def _file() -> dict[str, Any]:
    try:
        return tomllib.loads(config_path().read_text("utf8")) if config_path().exists() else {}
    except (OSError, ValueError):
        raise StudyError("ملف إعدادات غير صالح / Invalid configuration file") from None


def load(**options: object) -> Settings:
    env = {
        k: os.environ["MUDHAKIR_" + k.upper()]
        for k in Settings.model_fields
        if "MUDHAKIR_" + k.upper() in os.environ
    }
    try:
        return Settings.model_validate(
            {**_file(), **env, **{k: v for k, v in options.items() if v is not None}}
        )
    except ValidationError:
        raise StudyError(
            "تحقق من الإعدادات والعنوان وطول التداخل / Invalid configuration, endpoint or overlap"
        ) from None


def set_option(key: str, value: str) -> None:
    if key not in Settings.model_fields:
        raise StudyError(
            "خيار غير معروف، المفاتيح السرية للبيئة فقط / Unknown option, secrets belong in environment variables"
        )
    raw = {**_file(), key: value}
    try:
        valid = Settings.model_validate(raw).model_dump(include=set(raw))
    except ValidationError:
        raise StudyError("قيمة غير صالحة / Invalid setting") from None
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(
        "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in valid.items()),
        encoding="utf8",
    )
