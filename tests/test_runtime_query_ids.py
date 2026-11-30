import json

import pytest

from laserbeak.runtime_query_ids import QueryIdDiscoveryError, RuntimeQueryIdsOptions, create_runtime_query_id_store


@pytest.mark.parametrize(
    ("discovery", "bundles"),
    [
        (
            '<script>key:' + json.dumps('current-id{"focalTweetId":"123"}') + ',name:"TweetDetail"</script>',
            {},
        ),
        (
            '<script src="https://abs.twimg.com/responsive-web/client-web/main.abc.js"></script>',
            {
                "https://abs.twimg.com/responsive-web/client-web/main.abc.js": (
                    'e.exports={queryId:"current-id",operationName:"TweetDetail"}'
                ),
            },
        ),
    ],
    ids=["relay-document", "legacy-bundle"],
)
def test_refresh_persists_discovered_tweet_detail_id(tmp_path, discovery, bundles):
    def fetch(url: str) -> str:
        return bundles[url] if url.startswith("https://abs.twimg.com/") else discovery

    cache = str(tmp_path / "query-ids.json")
    store = create_runtime_query_id_store(RuntimeQueryIdsOptions(cachePath=cache, fetchImpl=fetch))

    store.refresh(["TweetDetail"], force=True)

    reloaded = create_runtime_query_id_store(RuntimeQueryIdsOptions(cachePath=cache))
    assert reloaded.get_query_id("TweetDetail") == "current-id"


def test_partial_refresh_keeps_previously_discovered_ids(tmp_path):
    page = 'id:"previous-likes-id",name:"Likes",variables:{}'
    store = create_runtime_query_id_store(
        RuntimeQueryIdsOptions(cachePath=str(tmp_path / "query-ids.json"), fetchImpl=lambda _: page)
    )
    store.refresh(["Likes"], force=True)

    page = '<script>key:' + json.dumps('current-tweet-id{"focalTweetId":"123"}') + ',name:"TweetDetail"</script>'
    result = store.refresh(["TweetDetail", "Likes"], force=True)

    assert result is not None
    assert result.snapshot.ids == {"Likes": "previous-likes-id", "TweetDetail": "current-tweet-id"}
    assert result.snapshot.discovery["operations"] == ["TweetDetail"]

    page = "<html>No operations available</html>"
    with pytest.raises(QueryIdDiscoveryError):
        store.refresh(["TweetDetail", "Likes"], force=True)
    reloaded = create_runtime_query_id_store(RuntimeQueryIdsOptions(cachePath=str(tmp_path / "query-ids.json")))
    cached = reloaded.get_snapshot_info()
    assert cached is not None
    assert cached.snapshot == result.snapshot
