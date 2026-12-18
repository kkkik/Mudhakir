import re

from mudhakir.schemas import Summary


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!؟?؛])\s+|\n+", text) if s.strip()]


def extractive(text: str, style: str) -> Summary:
    """Select original sentences and preserve reading order."""
    parts = sentences(text)
    n = {"short": 1, "medium": 3, "detailed": 6}[style]
    definitions = [i for i, s in enumerate(parts) if re.search(r" (هو|هي|تعني|is|est) ", s)]
    priority = list(dict.fromkeys([0, *definitions, *range(len(parts))]))
    return Summary(points=[parts[i] for i in sorted(priority[:n])])
