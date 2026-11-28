from typing import Literal
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=80)
    chapter: str = Field(min_length=1, max_length=2, pattern=r"^\d{1,2}$")


class Citation(BaseModel):
    document: str
    chapter: str
    section: str
    printed_page: str
    pdf_page: str
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    conversation_id: str
    sources: list[Citation]


class QuizStartRequest(BaseModel):
    chapter: str = Field(min_length=1, max_length=2, pattern=r"^\d{1,2}$")
    difficulty: Literal["easy", "medium", "difficult"] = "medium"
    number_of_questions: Literal[5, 10, 20, 50] = 10


class QuizAnswerRequest(BaseModel):
    answers: list[int | None] = Field(max_length=50)

