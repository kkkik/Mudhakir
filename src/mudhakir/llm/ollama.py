from .base import HTTPProvider, Schema


class OllamaProvider(HTTPProvider):
    def generate(self, prompt: str, schema: Schema) -> str:
        return str(
            self.post(
                "/api/generate",
                {
                    "model": self.settings.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": schema,
                    "options": {"temperature": 0},
                },
                {},
            ).get("response", "")
        )
