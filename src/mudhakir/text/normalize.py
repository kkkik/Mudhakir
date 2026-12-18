import re
from collections import Counter

from mudhakir.ingest import Page

from .arabic import process, visible


def clean(text: str) -> str:
    text = visible(text).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"([ء-غف-ي])[-\u00ad][ \t]*\n[ \t]*([ء-غف-ي])", r"\1\2", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def _edge(line: str) -> str:
    return re.sub(r"\d+", "#", process(line))


def normalize(pages: list[Page]) -> list[Page]:
    groups = [clean(p.text).splitlines() for p in pages]
    eligible = [g for g in groups if len(g) >= 3]
    edges = {i: Counter(_edge(g[i]) for g in eligible) for i in (0, -1)}
    out = []
    for page, lines in zip(pages, groups, strict=True):
        if len(lines) >= 3 and len(eligible) >= 2:
            for i in (-1, 0):
                n = edges[i][_edge(lines[i])]
                if len(lines[i]) <= 100 and n >= 2 and n * 3 >= len(groups) * 2:
                    lines.pop(i)
        body = "\n".join(lines).strip()
        if body:
            out.append(Page(page.number, body))
    return out
