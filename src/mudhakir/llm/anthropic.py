from .base import HTTPProvider, Schema


class AnthropicProvider(HTTPProvider):
    def generate(self, prompt: str, schema: Schema) -> str:
        key = self.key("https://api.anthropic.com/v1", "ANTHROPIC_API_KEY")
        result = self.post(
            "/messages",
            {
                "model": self.settings.model,
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prompt}],
                "output_config": {"format": {"type": "json_schema", "schema": schema}},
            },
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        return str(result["content"][0]["text"])
