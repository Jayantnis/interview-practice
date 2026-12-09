from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr


class StartRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    topic: str = Field(min_length=1, max_length=80)
    difficulty: Literal["Easy", "Medium", "Hard"]


class AnswerRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    answer: str = Field(min_length=1, max_length=4000)


class StartTurn(BaseModel):
    question: StrictStr = Field(min_length=1, max_length=1200)


class AnswerTurn(BaseModel):
    feedback: StrictStr = Field(min_length=1, max_length=1200)
    question: StrictStr = Field(min_length=1, max_length=1200)


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: StrictInt = Field(ge=0, le=100)
    verdict: Literal["Pass", "Fail"]
    strengths: list[StrictStr]
    improvements: list[StrictStr]
    topics_to_revise: list[StrictStr]


class TranscriptMessage(BaseModel):
    role: Literal["interviewer", "candidate"]
    text: str


class StartResponse(BaseModel):
    interview_id: str
    question: str
    question_number: int
    max_questions: int


class AnswerResponse(BaseModel):
    feedback: str
    question: str | None
    question_number: int
    max_questions: int
    finished: bool
    report: Report | None


class InterviewStateResponse(BaseModel):
    topic: str
    difficulty: Literal["Easy", "Medium", "Hard"]
    question_number: int
    max_questions: int
    finished: bool
    transcript: list[TranscriptMessage]
    report: Report | None
