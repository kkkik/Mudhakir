import re

from mudhakir.config import Settings
from mudhakir.schemas import Source, Term
from mudhakir.text.arabic import compare, display
from mudhakir.text.chunk import Chunk

from .summarize import sentences


def terms(part: Chunk, source: Source, cfg: Settings) -> list[Term]:
    items = []
    for sentence in sentences(part.text):
        match = re.match(r"^(.{2,55}?)\s+(?:هو|هي|يعني|تعني|is|est)\s+(.+)$", sentence)
        if match and compare(match[1]):
            term, definition = [
                display(t, part.original, cfg.keep_digits, cfg.keep_marks) for t in match.groups()
            ]
            items.append(Term(term=term, definition=definition, source=source))
    return items
