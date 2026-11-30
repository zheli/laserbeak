from __future__ import annotations

import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import httpx

VIEWER_OPERATION = "viewerQuery"
RELAY_BUNDLE_URL = re.compile(r"https://abs\.twimg\.com/x-web/[A-Za-z0-9_./-]+\.js")
_BUNDLE_REFERENCE = re.compile(r"""["'\x60]((?:\./|assets/)[A-Za-z0-9_/.-]+\.js)["'\x60]""")
_VIEWER_DESCRIPTOR = re.compile(
    r"""params:\s*\{\s*id:\s*["'\x60]([A-Za-z0-9_-]+)["'\x60]\s*,\s*"""
    r"""metadata:\s*\{[^{}]*\}\s*,\s*name:\s*["'\x60]viewerQuery["'\x60]\s*,\s*"""
    r"""operationKind:\s*["'\x60]query["'\x60]"""
)
_MAX_BUNDLES = 48
_WORKERS = 8


def discover_viewer_id(fetch: Callable[[str], str], bundles: list[str]) -> tuple[str, str] | None:
    pending = list(dict.fromkeys(url for url in bundles if RELAY_BUNDLE_URL.fullmatch(url)))
    seen = set(pending)
    loaded = 0

    def load(url: str) -> str:
        try:
            return fetch(url)
        except (httpx.HTTPError, OSError, RuntimeError):
            return ""

    with ThreadPoolExecutor(max_workers=_WORKERS) as pool:
        while pending and loaded < _MAX_BUNDLES:
            size = min(_WORKERS, _MAX_BUNDLES - loaded)
            batch, pending = pending[:size], pending[size:]
            loaded += len(batch)
            for url, contents in zip(batch, pool.map(load, batch), strict=True):
                if match := _VIEWER_DESCRIPTOR.search(contents):
                    return match[1], url.rsplit("/", 1)[-1]

                for reference in _BUNDLE_REFERENCE.findall(contents):
                    child = urljoin(url, reference)
                    if child not in seen and RELAY_BUNDLE_URL.fullmatch(child):
                        seen.add(child)
                        pending.append(child)
    return None
