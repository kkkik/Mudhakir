import re

from mudhakir.schemas import Card

from .summarize import sentences


def cloze(text: str) -> list[Card]:
    cards: list[Card] = []
    gaps: list[Card] = []
    for s in sentences(text):
        match = re.match(r"^(.{2,45}?) (هو|هي|is|est) (.+)", s)
        if match:
            cards.append(Card(question=f"____ {match[2]} {match[3]}", answer=match[1]))
        else:
            terms = list(re.finditer(r"\b[^\W\d_]{4,}\b", s))
            for term in sorted(terms, key=lambda x: -len(x[0]))[:2]:
                gaps.append(
                    Card(question=s[: term.start()] + "____" + s[term.end() :], answer=term[0])
                )
    return cards + gaps
