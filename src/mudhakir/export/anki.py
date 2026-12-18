import csv
import io

from mudhakir.errors import StudyError
from mudhakir.schemas import Study


def render(doc: Study) -> str:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    for card in doc.flashcards:
        writer.writerow([card.question, f"{card.answer} [{card.source.label}]"])
    for q in doc.quiz:
        writer.writerow(
            [
                "\n".join([q.question, *q.choices]),
                f"{q.choices[q.correct]} — {q.explanation} [{q.source.label}]",
            ]
        )
    if not stream.tell():
        raise StudyError("يتطلب Anki بطاقات أو أسئلة / Anki needs cards or questions")
    return stream.getvalue()
