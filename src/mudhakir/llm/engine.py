import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from importlib.resources import files
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from mudhakir.cache import Cache, fingerprint
from mudhakir.config import Settings
from mudhakir.errors import ProviderFailure, StudyError
from mudhakir.text.arabic import process
from mudhakir.text.chunk import Chunk

from .base import LLMProvider, Unavailable

T = TypeVar("T", bound=BaseModel)


@dataclass
class Engine:
    cfg: Settings
    llm: LLMProvider
    cache: Cache | None
    warn: Callable[[str], None]

    def run(
        self, chunk: Chunk, task: str, template: str, options: dict[str, str | int], output: type[T]
    ) -> T | None:
        match = re.match(r"---\nversion: (\d+)\n---\n", template)
        if not match:
            raise StudyError("إصدار القالب مفقود / Missing template version")
        common = files("mudhakir").joinpath("prompts", "base.md").read_text("utf8")
        common_version = re.match(r"---\nversion: (\d+)\n---\n", common)
        if not common_version:
            raise StudyError("إصدار القالب مفقود / Missing template version")
        schema = output.model_json_schema()
        key = fingerprint(
            fingerprint(chunk.text, chunk.heading),
            task,
            self.cfg.model,
            match[1],
            template,
            common,
            self.cfg.provider,
            self.cfg.endpoint,
            self.cfg.lang,
            options,
            schema,
        )
        if self.cache:
            saved = self.cache.get(key)
            if saved:
                try:
                    return output.model_validate_json(saved)
                except ValidationError:
                    pass
        payload = (
            json.dumps({"heading": process(chunk.heading), "text": chunk.text}, ensure_ascii=False)
            .replace("<", "\\u003c")
            .replace(">", "\\u003e")
        )
        prompt = (
            common[common_version.end() :]
            + template[match.end() :]
            + "\nلغة الإجابة والإعدادات "
            + json.dumps({"lang": self.cfg.lang, **options})
            + "\n<document>"
            + payload
            + "</document>"
        )
        feedback = ""
        for _ in range(4):
            try:
                result = output.model_validate_json(self.llm.generate(prompt + feedback, schema))
                if self.cache:
                    self.cache.put(key, result.model_dump_json())
                return result
            except ValidationError as exc:
                # Report the validation category only. Never echo model text or secrets.
                feedback = "\nصحح خطأ التحقق / Correct validation error: " + ", ".join(
                    ".".join(
                        str(v)
                        for v in e["loc"]
                        if isinstance(v, int)
                        or v
                        in {
                            "points",
                            "choices",
                            "correct",
                            "question",
                            "answer",
                            "explanation",
                            "items",
                        }
                    )
                    + " "
                    + e["type"]
                    for e in exc.errors(include_input=False, include_url=False)[:4]
                )
            except (ProviderFailure, Unavailable):
                raise
            except StudyError as exc:
                self.warn(str(exc))
                return None
            except (KeyError, IndexError, TypeError):
                feedback = "\nأعد بنية صالحة / Invalid response structure"
        self.warn(
            f"{chunk.id} تعذّر التحقق بعد أربع محاولات / Validation failed after four attempts"
        )
        return None
