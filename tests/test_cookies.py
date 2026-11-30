import sys
from http.cookiejar import Cookie, CookieJar
from pathlib import Path

import pytest

from laserbeak.cookies import extract_cookies_from_chrome


@pytest.mark.parametrize("profile", [None, "Profile 2"])
def test_chrome_session_uses_supported_loader(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, profile: str | None):
    root = tmp_path / "Library" / "Application Support" / "Google" / "Chrome"
    database = root / (profile or "Default") / "Network" / "Cookies"
    database.parent.mkdir(parents=True)
    database.touch()
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(sys, "platform", "darwin")

    def load_chrome(cookie_file: str | None = None, domain_name: str = "", key_file: str | None = None) -> CookieJar:
        jar = CookieJar()
        if (cookie_file is None and profile is None or cookie_file == str(database)) and domain_name == "x.com":
            for name, value in (("auth_token", "test-session"), ("ct0", "test-csrf")):
                jar.set_cookie(
                    Cookie(
                        0, name, value, None, False, ".x.com", True, True, "/", True, True, None, True, None, None, {}
                    )
                )
        return jar

    monkeypatch.setattr("laserbeak.cookies.browser_cookie3.chrome", load_chrome)

    result = extract_cookies_from_chrome(profile)

    assert result["warnings"] == []
    assert result["cookies"]["cookieHeader"] == "auth_token=test-session; ct0=test-csrf"
