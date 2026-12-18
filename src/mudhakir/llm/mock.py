from .base import Schema


class MockProvider:
    """A deterministic sequence. Repeat the final response for later calls."""

    def __init__(self, *responses: str):
        self.responses = responses or ("{}",)
        self.calls: list[str] = []

    def generate(self, prompt: str, schema: Schema) -> str:
        self.calls.append(prompt)
        return self.responses[min(len(self.calls), len(self.responses)) - 1]
