import json

import httpx
import pytest
from typer.testing import CliRunner

from laserbeak.cli import CliContext, app
from laserbeak.twitter_client import TwitterClient


@pytest.mark.parametrize(
    ("canonical_id", "signed_in", "authenticated_text", "expected"),
    [
        ("123", False, None, "Public & readable"),
        ("456", False, None, None),
        ("123", True, None, "Public & readable"),
        ("123", True, "Full authenticated post text", "Full authenticated post text"),
    ],
    ids=["public-post", "different-post", "failed-graphql", "successful-graphql"],
)
def test_read_falls_back_to_matching_public_preview(
    monkeypatch: pytest.MonkeyPatch, canonical_id: str, signed_in: bool, authenticated_text: str | None,
    expected: str | None,
):
    author = {"name": "Example", "username": "example"}
    cookies = {"authToken": "test-session", "ct0": "test-csrf"} if signed_in else {}
    monkeypatch.setattr(CliContext, "resolve_credentials_from_options", lambda *_: {"cookies": cookies, "warnings": []})

    def get_tweet(_client: TwitterClient, tweet_id: str, *, include_raw: bool = False) -> dict:
        if authenticated_text is None:
            return {"success": False, "error": "GraphQL rejected the request"}
        return {"success": True, "tweet": {"id": tweet_id, "text": authenticated_text, "author": author}}

    monkeypatch.setattr(TwitterClient, "get_tweet", get_tweet)
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            text=f"""
                <meta property="og:url" content="https://x.com/example/status/{canonical_id}">
                <meta property="og:title" content="Example (@example) on X">
                <meta property="og:description" content="Public &amp; readable">
                <meta name="twitter:creator" content="@example">
            """,
        )
    )
    with httpx.Client(transport=transport) as client:
        monkeypatch.setattr(httpx, "get", client.get)
        result = CliRunner().invoke(app, ["read", "123", "--json"])

    if expected is not None:
        assert result.exit_code == 0
        assert json.loads(result.stdout) == {"id": "123", "text": expected, "author": author}
    else:
        assert result.exit_code == 1
        assert result.stdout == ""
