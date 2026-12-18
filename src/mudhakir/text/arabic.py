import re
import unicodedata

_HIDE = re.compile(r"[\x00\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")
_MARKS = re.compile(r"[\u064b-\u0652\u0656-\u065f\u0670\u06d6-\u06ed]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def visible(text: str) -> str:
    """Expand presentation glyphs in PDF text without folding math symbols."""
    text = re.sub(
        r"[\ufb50-\ufdff\ufe70-\ufefc]", lambda m: unicodedata.normalize("NFKC", m[0]), text
    )
    return unicodedata.normalize("NFC", _HIDE.sub("", text))


def process(text: str) -> str:
    return _MARKS.sub("", visible(text)).translate(_DIGITS)


def compare(text: str) -> str:
    return " ".join(
        process(text)
        .translate(str.maketrans("أإآٱؤئةى", "ااااويهي"))
        .replace("ـ", "")
        .casefold()
        .split()
    )


def display(text: str, source: str, digits: bool = False, marks: bool = False) -> str:
    """Restore only unambiguous source spellings, never invent diacritics."""
    tokens = r"\d+|[\u0621-\u063a\u0640-\u065f\u0670-\u06d3]+"
    forms: dict[str, set[str]] = {}
    for token in re.findall(tokens, visible(source)):
        forms.setdefault(process(token), set()).add(token)

    def restore(m: re.Match[str]) -> str:
        original = m[0]
        values = forms.get(process(original), set())
        if (digits if original.isdigit() else marks) and len(values) == 1:
            return next(iter(values))
        return original

    return re.sub(tokens, restore, visible(text))
