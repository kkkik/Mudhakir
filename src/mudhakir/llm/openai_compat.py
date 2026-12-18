from .base import HTTPProvider, Schema


class OpenAICompatibleProvider(HTTPProvider):
    def generate(self, prompt: str, schema: Schema) -> str:
        key = self.key("https://api.openai.com/v1", "OPENAI_API_KEY")
        data = self.post(
            "/chat/completions",
            {
                "model": self.settings.model,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "study", "strict": True, "schema": schema},
                },
            },
            {"Authorization": "Bearer " + key} if key else {},
        )
        return str(data["choices"][0]["message"]["content"])
