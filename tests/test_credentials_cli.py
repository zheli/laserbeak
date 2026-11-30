import json
import os
import stat
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from laserbeak.cli import app
from laserbeak.config import LaserbeakConfig
from laserbeak.runtime_query_ids import RuntimeQueryIdsOptions, create_runtime_query_id_store

SESSION = "synthetic-session-token"
CSRF = "synthetic-csrf-token"


@pytest.fixture
def isolated_runner(monkeypatch: pytest.MonkeyPatch) -> CliRunner:
    monkeypatch.setattr("laserbeak.cli.load_config", lambda _: LaserbeakConfig())
    monkeypatch.delenv("LASERBEAK_CREDENTIALS_FILE", raising=False)
    return CliRunner()


@pytest.mark.parametrize("stale_cache", [False, True], ids=["cold-cache", "stale-cache"])
def test_exported_file_authenticates_viewer_query(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, isolated_runner: CliRunner, stale_cache: bool
) -> None:
    monkeypatch.setenv("AUTH_TOKEN", SESSION)
    monkeypatch.setenv("CT0", CSRF)
    path = tmp_path / "credentials.json"
    runner = isolated_runner

    export = runner.invoke(app, ["export-credentials", str(path)])

    assert export.exit_code == 0, export.output
    assert json.loads(path.read_text()) == {"authToken": SESSION, "ct0": CSRF}
    assert SESSION not in export.output and CSRF not in export.output
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600

    repeated = runner.invoke(app, ["export-credentials", str(path)])
    assert repeated.exit_code != 0
    assert json.loads(path.read_text()) == {"authToken": SESSION, "ct0": CSRF}

    monkeypatch.setenv("AUTH_TOKEN", "unrelated-session")
    monkeypatch.setenv("CT0", "unrelated-csrf")
    monkeypatch.setenv("LASERBEAK_CREDENTIALS_FILE", str(tmp_path / "unrelated.json"))
    entry = "https://abs.twimg.com/x-web/x-web/entry-client-test.js"
    chunk = "https://abs.twimg.com/x-web/x-web/assets/viewer-test.js"

    def fetch_discovery(url: str) -> str:
        if url == entry:
            return 'import "./assets/viewer-test.js";'
        if url == chunk:
            return 'params:{id:"discovered-test-id",metadata:{},name:"viewerQuery",operationKind:"query"}'
        return f'<script type="module" src="{entry}"></script>' if url.startswith("https://x.com/") else ""

    cache_path = str(tmp_path / "query-ids.json")
    if stale_cache:
        seed = create_runtime_query_id_store(
            RuntimeQueryIdsOptions(
                cachePath=cache_path,
                fetchImpl=lambda _: 'id:"stale-test-id",name:"viewerQuery",variables:{}',
            )
        )
        seed.refresh(["viewerQuery"])
    monkeypatch.setattr(
        "laserbeak.twitter_client_base.runtime_query_ids",
        create_runtime_query_id_store(RuntimeQueryIdsOptions(cachePath=cache_path, fetchImpl=fetch_discovery)),
    )

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/graphql/discovered-test-id/viewerQuery":
            assert request.url.host == "api.x.com"
            assert request.headers["cookie"] == f"auth_token={SESSION}; ct0={CSRF}"
            assert request.headers["x-csrf-token"] == CSRF
            assert json.loads(request.url.params["variables"])[
                "__relay_internal__pv__xclientsfeaturesappviewerisloggedinrelayprovider"
            ] is True
            return httpx.Response(
                200,
                json={
                    "data": {"viewer": {"user_results": {"result": {
                        "rest_id": "123", "core": {"screen_name": "example", "name": "Example"}
                    }}}}
                },
            )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(httpx, "request", client.request)
        identity = runner.invoke(app, ["--credentials-file", str(path), "whoami"])

    assert identity.exit_code == 0, identity.output
    assert "@example (Example)" in identity.output
    assert SESSION not in identity.output and CSRF not in identity.output
    assert json.loads(Path(cache_path).read_text())["ids"]["viewerQuery"] == "discovered-test-id"


def test_selected_invalid_file_does_not_fall_back_or_echo_contents(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, isolated_runner: CliRunner
) -> None:
    path = tmp_path / "invalid.json"
    path.write_text('{"authToken": "' + SESSION)
    monkeypatch.setenv("LASERBEAK_CREDENTIALS_FILE", str(path))
    monkeypatch.setenv("AUTH_TOKEN", "unrelated-session")
    monkeypatch.setenv("CT0", "unrelated-csrf")

    result = isolated_runner.invoke(app, ["check"])

    assert result.exit_code != 0
    assert "Invalid JSON" in result.output
    assert SESSION not in result.output


def test_check_does_not_echo_credential_prefixes(
    monkeypatch: pytest.MonkeyPatch, isolated_runner: CliRunner
) -> None:
    monkeypatch.setenv("AUTH_TOKEN", SESSION)
    monkeypatch.setenv("CT0", CSRF)

    result = isolated_runner.invoke(app, ["check"])

    assert result.exit_code == 0
    assert SESSION[:10] not in result.output and CSRF[:10] not in result.output


@pytest.mark.skipif(os.environ.get("LASERBEAK_LIVE") != "1", reason="Requires a live X session file")
def test_live_whoami_uses_credentials_file() -> None:
    if not os.environ.get("LASERBEAK_CREDENTIALS_FILE"):
        pytest.fail("Set LASERBEAK_CREDENTIALS_FILE to run the live identity check.")

    result = CliRunner().invoke(app, ["--plain", "--timeout", "10000", "whoami"])

    if result.exit_code != 0:
        pytest.fail("Live X identity check failed. Verify that the exported session is valid.")
