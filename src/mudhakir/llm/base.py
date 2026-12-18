import os
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from mudhakir.config import Settings
from mudhakir.errors import StudyError

Schema = dict[str, Any]


class LLMProvider(Protocol):
    def generate(self, prompt: str, schema: Schema) -> str: ...


@dataclass
class HTTPProvider:
    settings: Settings

    def post(self, route: str, payload: Schema, headers: dict[str, str]) -> Schema:
        cfg = self.settings
        if cfg.remote and not cfg.allow_remote:
            raise StudyError("الاتصال الخارجي معطل / Remote inference disabled")
        try:
            with httpx.Client(timeout=90, trust_env=False, follow_redirects=False) as client:
                response = client.post(cfg.endpoint + route, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
                if isinstance(data, dict):
                    return data
        except httpx.ConnectError:
            raise Unavailable("تعذر الاتصال بالنموذج / Model server unavailable") from None
        except (ValueError, httpx.HTTPError):
            pass
        raise StudyError("فشل الطلب، تحقق من الخادم والنموذج / Check provider and model")

    def key(self, official: str, variable: str) -> str:
        if self.settings.endpoint == official:
            return os.getenv(variable, "")
        return os.getenv("MUDHAKIR_API_KEY", "")


class Unavailable(StudyError):
    pass
