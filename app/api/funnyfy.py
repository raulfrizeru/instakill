"""HTTP endpoint for model-generated rewrite suggestions."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.moderation.llm import LLMUnavailableError
from app.moderation.services import FunnyfyService, InvalidToolCallError

router = APIRouter()


class FunnyfyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value


class FunnyfyResponse(BaseModel):
    original: str
    rewritten: str
    style: Literal["pun", "sarcasm", "absurd"]
    model: str


@router.post("/funnyfy", response_model=FunnyfyResponse)
def funnyfy(body: FunnyfyRequest, request: Request) -> FunnyfyResponse:
    service: FunnyfyService = request.app.state.funnyfy_service
    try:
        return FunnyfyResponse(**service.rewrite(body.text))
    except (LLMUnavailableError, TimeoutError, OSError):
        raise HTTPException(
            status_code=503, detail="local LLM server is unavailable or timed out"
        ) from None
    except InvalidToolCallError:
        raise HTTPException(
            status_code=502, detail="local LLM did not return a valid rewrite"
        ) from None
