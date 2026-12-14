import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from mcp import Client
from mcp.types import TextContent

from app.domain.models import Post
from app.mcp_server import ToolServices, create_server
from app.moderation.llm import LLMUnavailableError
from app.services.feed import FeedRowResult


@dataclass
class SearchResult:
    post_id: int
    user_id: int
    content: str
    score: float


class FakeSearchService:
    def search(self, query, limit):
        return [SearchResult(7, 2, f"matched {query}", 0.9)][:limit]


class FakeFeedService:
    def __init__(self):
        self.calls = []

    def get_feed(self, user_id, strategy, limit):
        self.calls.append((user_id, strategy, limit))
        return [
            FeedRowResult(
                post_id=8,
                user_id=2,
                content="feed result",
                created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
        ][:limit]


class FakeFunnyfyService:
    def rewrite(self, text):
        raise LLMUnavailableError("private connection detail")


class FakePostService:
    def __init__(self):
        self.calls = []

    def create(self, user_id, content):
        self.calls.append((user_id, content))
        return Post(
            id=21,
            user_id=user_id,
            content=content,
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            spam_status="ok",
        )


def build_server():
    feed = FakeFeedService()
    posts = FakePostService()
    services = ToolServices(
        search=FakeSearchService(),
        feed=feed,
        funnyfy=FakeFunnyfyService(),
        moderation=SimpleNamespace(check_both=lambda text: {}),
        posts=posts,
    )
    return create_server(services, user_id=4), feed, posts


def call_client(server, test):
    async def run():
        async with Client(server) as client:
            await test(client)

    asyncio.run(run())


def test_server_exposes_only_five_tools_with_correct_hints_and_no_user_id():
    server, _, _ = build_server()

    async def check(client):
        listed = await client.list_tools()
        tools = {tool.name: tool for tool in listed.tools}
        assert set(tools) == {
            "search_posts",
            "get_feed",
            "funnyfy",
            "check_spam",
            "create_post",
        }
        assert {
            name: tool.annotations.read_only_hint for name, tool in tools.items()
        } == {
            "search_posts": True,
            "get_feed": True,
            "funnyfy": True,
            "check_spam": True,
            "create_post": False,
        }
        for tool in tools.values():
            assert "user_id" not in tool.input_schema["properties"]

    call_client(server, check)


def test_create_post_uses_configured_demo_user():
    server, _, posts = build_server()

    async def check(client):
        result = await client.call_tool("create_post", {"content": "hello"})
        assert result.is_error is False
        assert json.loads(result.content[0].text)["user_id"] == 4
        assert posts.calls == [(4, "hello")]

    call_client(server, check)


def test_funnyfy_unavailable_is_a_clean_tool_error():
    server, _, _ = build_server()

    async def check(client):
        result = await client.call_tool("funnyfy", {"text": "hello"})
        assert result.is_error is True
        assert len(result.content) == 1
        assert isinstance(result.content[0], TextContent)
        assert result.content[0].text == (
            "Error executing tool funnyfy: "
            "The local language model is unavailable or timed out."
        )
        assert "private connection detail" not in result.content[0].text
        assert "Traceback" not in result.content[0].text

    call_client(server, check)


def test_tools_validate_limits_before_calling_services():
    server, _, posts = build_server()

    async def check(client):
        result = await client.call_tool(
            "create_post", {"content": "x" * 501}
        )
        assert result.is_error is True
        assert not posts.calls

    call_client(server, check)


@pytest.mark.parametrize("strategy", ["for_you", "chronological", "learned"])
def test_feed_uses_fixed_demo_user_and_allowed_strategy(strategy):
    server, feed, _ = build_server()

    async def check(client):
        result = await client.call_tool(
            "get_feed", {"strategy": strategy, "limit": 1}
        )
        assert result.is_error is False
        assert json.loads(result.content[0].text)["user_id"] == 4
        assert feed.calls == [(4, strategy, 1)]

    call_client(server, check)
