from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from coach import MAX_QUESTIONS, InterviewCoach
from models import (
    AnswerRequest,
    AnswerResponse,
    InterviewStateResponse,
    StartRequest,
    StartResponse,
)
from provider import (
    ChatProvider,
    ModelOutputError,
    OpenAICompatibleProvider,
    ProviderError,
    ProviderRejected,
)

STATIC_DIR = Path(__file__).parent / "static"


def create_app(provider: ChatProvider | None = None) -> FastAPI:
    coach = InterviewCoach(
        provider if provider is not None else OpenAICompatibleProvider()
    )
    application = FastAPI(title="Clearview Interview Coach")
    application.state.coach = coach
    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @application.exception_handler(RequestValidationError)
    async def validation_error(
        _request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "detail": (
                    "Check that your topic is 1 to 80 characters, choose a "
                    "difficulty, and enter an answer of up to 4000 characters."
                )
            },
        )

    @application.get("/", include_in_schema=False)
    async def setup_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "setup.html")

    @application.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/interview", include_in_schema=False)
    async def interview_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "interview.html")

    @application.get("/report", include_in_schema=False)
    async def report_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "report.html")

    @application.post("/api/interviews", response_model=StartResponse)
    async def start_interview(request: StartRequest) -> StartResponse:
        try:
            interview_id, question = coach.start(request.topic, request.difficulty)
        except ProviderRejected as exc:
            raise HTTPException(exc.status_code, exc.public_message) from exc
        except ProviderError as exc:
            raise HTTPException(exc.status_code, exc.public_message) from exc
        except ModelOutputError as exc:
            raise HTTPException(502, exc.public_message) from exc
        return StartResponse(
            interview_id=interview_id,
            question=question,
            question_number=1,
            max_questions=MAX_QUESTIONS,
        )

    @application.get(
        "/api/interviews/{interview_id}", response_model=InterviewStateResponse
    )
    async def interview_state(interview_id: str) -> InterviewStateResponse:
        try:
            state = coach.get_state(interview_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc).strip("'")) from exc
        return InterviewStateResponse.model_validate(state)

    @application.post(
        "/api/interviews/{interview_id}/answers", response_model=AnswerResponse
    )
    async def submit_answer(
        interview_id: str, request: AnswerRequest
    ) -> AnswerResponse:
        try:
            result = coach.submit_answer(interview_id, request.answer)
        except ProviderRejected as exc:
            raise HTTPException(exc.status_code, exc.public_message) from exc
        except KeyError as exc:
            raise HTTPException(404, str(exc).strip("'")) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        except ProviderError as exc:
            raise HTTPException(exc.status_code, exc.public_message) from exc
        except ModelOutputError as exc:
            raise HTTPException(502, exc.public_message) from exc
        return AnswerResponse.model_validate(result)

    return application


app = create_app()
