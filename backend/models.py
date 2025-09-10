from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List, Dict


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)


class AskResponse(BaseModel):
    id: str
    question: str
    answer: str  # markdown text
    created_at: datetime


class SavedQuery(BaseModel):
    id: str
    question: str
    answer: Optional[str] = None
    created_at: datetime


# ---------------- QUIZ MODELS ----------------
class QuizRequest(BaseModel):
    syllabus: str = Field(..., min_length=10)


class QuizQuestion(BaseModel):
    question: str
    options: List[str]
    correct_answer: str


class QuizResponse(BaseModel):
    questions: List[QuizQuestion]


class EvaluateRequest(BaseModel):
    quiz: QuizResponse
    user_answers: Dict[int, str]  # {question_index: selected_option}


class EvaluateResponse(BaseModel):
    total: int
    correct: int
    score: float
    details: List[Dict[str, str]]
