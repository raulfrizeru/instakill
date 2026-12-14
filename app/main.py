from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI

from app.db.database import init_db
from app.api.search import router as search_router
from app.api.feed import router as feed_router
from app.api.funnyfy import router as funnyfy_router
from app.api.moderation import router as moderation_router
from app.api.posts import router as posts_router
from app.repositories.posts import PostRepository
from app.search.encoder import HashingTextEncoder
from app.services.search import SearchService
from app.repositories.feed import FeedRepository
from app.services.feed import FeedService
from app.feed.learned import LikeModel
from app.moderation.filters import ClassifierSpamFilter
from app.moderation.llm import LocalLLMClient
from app.moderation.services import FunnyfyService, LLMSpamFilter, ModerationService
from app.services.posts import PostService
from pathlib import Path

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_services(app)
    yield


def initialize_services(app: FastAPI) -> None:
    init_db()
    posts = PostRepository().list_posts()
    app.state.search_service = SearchService(posts, HashingTextEncoder())
    model_path = Path(__file__).resolve().parent.parent / "like_model.npz"
    app.state.feed_service = FeedService(
        FeedRepository(), learned_model=LikeModel.load(model_path)
    )
    timeout_seconds = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
    if timeout_seconds <= 0:
        raise ValueError("LLM_TIMEOUT_SECONDS must be greater than zero")
    llm_url = os.getenv("LLM_URL", "")
    llm_model = os.getenv("LLM_MODEL", "")
    llm_client = LocalLLMClient(llm_url, llm_model, timeout_seconds)
    classifier_filter = ClassifierSpamFilter()
    llm_filter = LLMSpamFilter(llm_client)
    selected_filter = os.getenv("SPAM_FILTER", "classifier").strip().lower()
    if selected_filter not in {"classifier", "llm", "off"}:
        raise ValueError("SPAM_FILTER must be classifier, llm, or off")
    active_filter = {
        "classifier": classifier_filter,
        "llm": llm_filter,
        "off": None,
    }[selected_filter]
    app.state.post_service = PostService(PostRepository(), active_filter)
    app.state.funnyfy_service = FunnyfyService(llm_client, llm_model)
    app.state.moderation_service = ModerationService(
        classifier_filter, llm_filter
    )
    logger.info("Spam filter mode: %s", selected_filter)


app = FastAPI(title="InstaKill", lifespan=lifespan)
app.include_router(search_router)
app.include_router(feed_router)
app.include_router(funnyfy_router)
app.include_router(posts_router)
app.include_router(moderation_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
