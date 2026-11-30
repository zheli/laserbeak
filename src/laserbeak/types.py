from __future__ import annotations

from typing import Literal, TypedDict


class TwitterCookies(TypedDict, total=False):
    authToken: str | None
    ct0: str | None
    cookieHeader: str | None
    source: str | None


class CookieExtractionResult(TypedDict):
    cookies: TwitterCookies
    warnings: list[str]


CookieSource = Literal["safari", "chrome", "firefox"]


class TweetMedia(TypedDict, total=False):
    type: Literal["photo", "video", "animated_gif"]
    url: str
    previewUrl: str
    width: int | None
    height: int | None
    videoUrl: str
    durationMs: int


class TweetAuthor(TypedDict):
    username: str
    name: str


class TweetData(TypedDict, total=False):
    id: str
    text: str
    author: TweetAuthor
    authorId: str | None
    createdAt: str | None
    replyCount: int | None
    retweetCount: int | None
    likeCount: int | None
    conversationId: str | None
    inReplyToStatusId: str | None
    quotedTweet: TweetData | None
    media: list[TweetMedia] | None
    _raw: dict


class GetTweetResult(TypedDict, total=False):
    success: bool
    tweet: TweetData
    error: str


class SearchResult(TypedDict, total=False):
    success: bool
    tweets: list[TweetData]
    error: str
    nextCursor: str


class CurrentUserResult(TypedDict, total=False):
    success: bool
    user: dict
    error: str


class TwitterUser(TypedDict, total=False):
    id: str
    username: str
    name: str
    description: str | None
    followersCount: int | None
    followingCount: int | None
    isBlueVerified: bool | None
    profileImageUrl: str | None
    createdAt: str | None


class FollowingResult(TypedDict, total=False):
    success: bool
    users: list[TwitterUser]
    error: str


class TweetResult(TypedDict, total=False):
    success: bool
    tweetId: str
    error: str


class BookmarkMutationResult(TypedDict, total=False):
    success: bool
    error: str


class UploadMediaResult(TypedDict, total=False):
    success: bool
    mediaId: str
    error: str


class TwitterList(TypedDict, total=False):
    id: str
    name: str
    description: str
    memberCount: int
    subscriberCount: int
    isPrivate: bool
    createdAt: str
    owner: dict


class ListsResult(TypedDict, total=False):
    success: bool
    lists: list[TwitterList]
    error: str


class TwitterClientOptions(TypedDict, total=False):
    cookies: TwitterCookies
    userAgent: str
    timeoutMs: int | None
    quoteDepth: int | None
