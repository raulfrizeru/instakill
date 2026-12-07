"""HTTP endpoints for creating posts and updating their content."""

from fastapi import APIRouter, HTTPException, Path, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.models import Post
from app.services.posts import (
    InvalidPostError,
    PostService,
    UnknownPostError,
    UnknownUserError,
)

router = APIRouter()


class CreatePostRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(gt=0)
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("content must not be blank")
        return value


class UpdatePostRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("content must not be blank")
        return value


def _handle_post_error(error: Exception) -> None:
    if isinstance(error, UnknownUserError):
        raise HTTPException(status_code=404, detail="unknown user_id") from None
    if isinstance(error, UnknownPostError):
        raise HTTPException(status_code=404, detail="unknown post_id") from None
    if isinstance(error, InvalidPostError):
        raise HTTPException(status_code=422, detail=str(error)) from None
    raise error


@router.post("/posts", response_model=Post, status_code=201)
def create_post(body: CreatePostRequest, request: Request) -> Post:
    service: PostService = request.app.state.post_service
    try:
        return service.create(body.user_id, body.content)
    except (UnknownUserError, InvalidPostError) as error:
        _handle_post_error(error)


@router.patch("/posts/{post_id}", response_model=Post)
def update_post_content(
    request: Request,
    body: UpdatePostRequest,
    post_id: int = Path(ge=1),
) -> Post:
    service: PostService = request.app.state.post_service
    try:
        return service.update_content(post_id, body.content)
    except (UnknownPostError, InvalidPostError) as error:
        _handle_post_error(error)
