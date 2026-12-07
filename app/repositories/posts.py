"""SQLite-backed reads for post search."""

from app.db.database import get_connection
from app.domain.models import Post


class PostRepository:
    """Read posts without exposing SQLite details to the search service."""

    def list_posts(self) -> list[Post]:
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT id, user_id, content, created_at, spam_status "
                "FROM post ORDER BY id"
            ).fetchall()

        return [Post.model_validate(dict(row)) for row in rows]

    def user_exists(self, user_id: int) -> bool:
        with get_connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM user WHERE id = ?", (user_id,)
            ).fetchone()
        return row is not None

    def post_exists(self, post_id: int) -> bool:
        with get_connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM post WHERE id = ?", (post_id,)
            ).fetchone()
        return row is not None

    def create(self, user_id: int, content: str, spam_status: str) -> Post:
        with get_connection() as connection:
            cursor = connection.execute(
                "INSERT INTO post (user_id, content, spam_status) VALUES (?, ?, ?)",
                (user_id, content, spam_status),
            )
            row = connection.execute(
                "SELECT id, user_id, content, created_at, spam_status "
                "FROM post WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
            connection.commit()
        return Post.model_validate(dict(row))

    def update_content(self, post_id: int, content: str, spam_status: str) -> Post | None:
        with get_connection() as connection:
            cursor = connection.execute(
                "UPDATE post SET content = ?, spam_status = ? WHERE id = ?",
                (content, spam_status, post_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT id, user_id, content, created_at, spam_status "
                "FROM post WHERE id = ?",
                (post_id,),
            ).fetchone()
            connection.commit()
        return Post.model_validate(dict(row))
