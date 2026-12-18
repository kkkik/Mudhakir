from mudhakir.schemas import Card, Question
from mudhakir.text.arabic import compare


def multiple_choice(card: Card, pool: list[str], index: int) -> Question | None:
    available: dict[str, str] = {}
    for term in pool:
        if compare(term) != compare(card.answer) and compare(term) not in compare(card.question):
            available[compare(term)] = term
        if len(available) == 3:
            break
    if len(available) < 3:
        return None
    choices = list(available.values())
    correct = (index * 3 + 1) % 4
    choices.insert(correct, card.answer)
    return Question(
        question=card.question,
        choices=choices,
        correct=correct,
        explanation=card.question.replace("____", card.answer),
    )
