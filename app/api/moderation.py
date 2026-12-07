"""HTTP endpoint for comparing both spam filters."""

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.moderation.filters import SpamVerdict
from app.moderation.services import ModerationService

router = APIRouter()


class ModerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value


class FilterCheckResponse(BaseModel):
    verdict: str | None
    latency_ms: float


class LLMFilterCheckResponse(FilterCheckResponse):
    category: str | None = None
    reason: str | None = None


class ModerationResponse(BaseModel):
    classifier: FilterCheckResponse
    llm: LLMFilterCheckResponse


def _format_verdict(result) -> str | None:
    verdict: SpamVerdict | None = result.verdict
    return None if verdict is None else ("spam" if verdict.is_spam else "ok")


@router.post("/moderation/check", response_model=ModerationResponse)
def check_moderation(
    body: ModerationRequest, request: Request
) -> ModerationResponse:
    service: ModerationService = request.app.state.moderation_service
    results = service.check_both(body.text)
    classifier_result = results["classifier"]
    llm_result = results["llm"]
    return ModerationResponse(
        classifier=FilterCheckResponse(
            verdict=_format_verdict(classifier_result),
            latency_ms=classifier_result.latency_ms,
        ),
        llm=LLMFilterCheckResponse(
            verdict=_format_verdict(llm_result),
            latency_ms=llm_result.latency_ms,
            category=None if llm_result.verdict is None else llm_result.verdict.category,
            reason=None if llm_result.verdict is None else llm_result.verdict.reason,
        ),
    )
