"""GroqCloud JSON mode with local schema validation and bounded backoff."""

import json
import os
import time
from collections.abc import Callable
from contextvars import ContextVar

import httpx

from mudhakir.config import GROQ_URL, Settings
from mudhakir.errors import ProviderFailure

from .base import Schema

# Limited to the current request thread. CLI calls have no browser connection.
check_connection: ContextVar[Callable[[], None] | None] = ContextVar(
    "check_connection", default=None
)


class GroqProvider:
    def __init__(self, settings: Settings):
        if (
            settings.provider != "groq"
            or settings.endpoint != GROQ_URL
            or not settings.allow_remote
        ):
            raise ProviderFailure("الاتصال بـ Groq معطّل / Groq requires explicit consent")
        self.model = settings.model
        self._key = os.environ.get("GROQ_API_KEY", "").strip()
        if not self._key or not self._key.isascii() or not self._key.isprintable():
            raise ProviderFailure("اضبط مفتاح Groq في البيئة / Set GROQ_API_KEY")

    def generate(self, prompt: str, schema: Schema) -> str:
        instructions = "أعد كائن JSON واحدًا يطابق هذا المخطط فقط.\n" + json.dumps(
            schema, ensure_ascii=False, separators=(",", ":")
        )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        try:
            with httpx.Client(timeout=90, trust_env=False, follow_redirects=False) as client:
                for attempt in range(3):
                    if check := check_connection.get():
                        check()
                    response = client.post(
                        GROQ_URL + "/chat/completions",
                        json=payload,
                        headers={"Authorization": "Bearer " + self._key},
                    )
                    if response.status_code not in (429, 503) or attempt == 2:
                        break
                    raw = response.headers.get("retry-after")
                    try:
                        delay = float(raw) if raw is not None else 2**attempt
                    except ValueError:
                        break
                    if not 0 <= delay <= 10:
                        break
                    time.sleep(delay)
        except httpx.HTTPError:
            raise ProviderFailure("تعذّر الاتصال بـ Groq / Groq connection failed") from None
        code = response.status_code
        if code in (401, 403):
            raise ProviderFailure(
                "تحقّق من مفتاح Groq والصلاحيات / Check GROQ_API_KEY and permissions"
            )
        if code in (429, 503):
            raise ProviderFailure(
                "تجاوز حد Groq أو الخدمة مشغولة، حاول لاحقًا / Groq busy or rate limited"
            )
        if code == 413:
            raise ProviderFailure("قلّل طول المقطع / Reduce --chunk-size for Groq")
        if not response.is_success:
            raise ProviderFailure(
                f"تحقّق من نموذج Groq والطلب / Check Groq model or request (HTTP {code})"
            )
        try:
            content = response.json()["choices"][0]["message"]["content"]
            if isinstance(content, str):
                return content
        except (ValueError, LookupError, TypeError):
            pass
        raise ProviderFailure("استجابة غير صالحة من Groq / Invalid Groq response")
