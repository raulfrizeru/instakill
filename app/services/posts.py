"""Application service operations for posts."""

import logging

from app.domain.models import Post
from app.moderation.filters import SpamFilter, SpamVerdict
from app.repositories.posts import PostRepository

logger = logging.getLogger(__name__)

class UnknownUserError(Exception):
    pass


class UnknownPostError(Exception):
    pass


class InvalidPostError(Exception):
    pass


class PostService:
    def __init__(
        self, repository: PostRepository, spam_filter: SpamFilter | None
    ) -> None:
        self.repository = repository
        self.spam_filter = spam_filter

    def create(self, user_id: int, content: str) -> Post:
        normalized = self._normalize_content(content)
        if not self.repository.user_exists(user_id):
            raise UnknownUserError
        return self.repository.create(
            user_id, normalized, self._spam_status(normalized)
        )

    def update_content(self, post_id: int, content: str) -> Post:
        normalized = self._normalize_content(content)
        if not self.repository.post_exists(post_id):
            raise UnknownPostError
        post = self.repository.update_content(
            post_id, normalized, self._spam_status(normalized)
        )
        if post is None:
            raise UnknownPostError
        return post

    @staticmethod
    def _normalize_content(content: str) -> str:
        normalized = content.strip()
        if not normalized:
            raise InvalidPostError("content must not be blank")
        return normalized

    def _spam_status(self, content: str) -> str:
        if self.spam_filter is None:
            return "unchecked"
        try:
            verdict = self.spam_filter.check(content)
        except Exception:
            logger.exception("Spam filter failed; storing post as unchecked")
            return "unchecked"
        if verdict is None:
            return "unchecked"
        return "spam" if verdict.is_spam else "ok"


def create_post(user_id: int, content: str) -> Post:
    """Create a validated Post domain object for a future create-post use case."""
    if user_id <= 0:
        raise ValueError("user_id must be positive")

    normalized_content = content.strip()
    if not normalized_content:
        raise ValueError("content must not be blank")

    return Post(user_id=user_id, content=normalized_content)
