from __future__ import annotations

import re
from html.parser import HTMLParser

import httpx

from .types import TweetData

PUBLIC_POST_URL = "https://x.com/i/web/status/{tweet_id}"

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
_POST_URL = re.compile(r"https://x\.com/([A-Za-z0-9_]{1,15})/status/([0-9]+)/?")
_PREVIEW_FIELDS = {"og:url", "og:title", "og:description", "twitter:creator"}


def fetch_public_page(url: str, *, timeout: float = 10) -> str:
    response = httpx.get(url, headers=_HEADERS, timeout=timeout, follow_redirects=True)
    response.raise_for_status()
    return response.text


class _PostPreview(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.metadata: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return
        attributes = dict(attrs)
        name = attributes.get("property") or attributes.get("name")
        value = attributes.get("content")
        if name is not None and name in _PREVIEW_FIELDS and value:
            self.metadata.setdefault(name, value)


def read_public_post(tweet_id: str, *, timeout_ms: int | None = None, include_raw: bool = False) -> TweetData | None:
    if not re.fullmatch(r"[0-9]+", tweet_id):
        return None
    timeout = timeout_ms / 1000 if timeout_ms and timeout_ms > 0 else 10
    try:
        html = fetch_public_page(PUBLIC_POST_URL.format(tweet_id=tweet_id), timeout=timeout)
    except httpx.HTTPError:
        return None

    parser = _PostPreview()
    parser.feed(html)
    metadata = parser.metadata
    match = _POST_URL.fullmatch(metadata.get("og:url", ""))
    description = metadata.get("og:description", "").strip()
    if not match or match[2] != tweet_id or not description:
        return None

    username = match[1]
    if metadata.get("twitter:creator", "").casefold() != f"@{username.casefold()}":
        return None
    title = re.match(
        rf"(.+?)(?: \(@{re.escape(username)}\) on X$| on X:)", metadata.get("og:title", ""), re.IGNORECASE
    )
    name = title[1].strip() if title else username
    tweet: TweetData = {"id": tweet_id, "text": description, "author": {"name": name, "username": username}}
    if include_raw:
        tweet["_raw"] = metadata
    return tweet
