from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mudhakir.text.arabic import compare

Text = Annotated[str, Field(min_length=1)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)


class Summary(Strict):
    points: list[Text] = Field(min_length=1)


class Card(Strict):
    question: Text
    answer: Text


class Question(Strict):
    question: Text
    choices: list[Text] = Field(min_length=4, max_length=4)
    correct: int = Field(ge=0, le=3)
    explanation: Text

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len({compare(c) for c in self.choices}) != 4:
            raise ValueError("خيارات متكررة / Repeated choices")
        return self


class Cards(Strict):
    items: list[Card] = Field(min_length=1)


class Quiz(Strict):
    items: list[Question] = Field(min_length=1)


class Source(Strict):
    chunk: str
    page: int | None
    heading: str

    @property
    def label(self) -> str:
        return (f"p.{self.page} · " if self.page else "") + self.chunk


class Note(Strict):
    text: Text
    source: Source


class Flashcard(Card):
    source: Source


class MCQ(Question):
    source: Source


class Term(Strict):
    term: Text
    definition: Text
    source: Source


class Study(Strict):
    glossary: list[Term] = Field(default_factory=list)
    style: str
    language: str
    summary: list[Note] = Field(default_factory=list)
    flashcards: list[Flashcard] = Field(default_factory=list)
    quiz: list[MCQ] = Field(default_factory=list)
