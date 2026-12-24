# -*- coding: utf-8 -*-
"""Tiny HTTP layer with an on-disk cache. Standard library only.

Why a cache: SEC EDGAR asks every client to identify itself and to avoid
hammering the API (https://www.sec.gov/os/webmaster-faq#developers).
Yahoo's public endpoints start returning 429 when hit repeatedly from the
same IP. Caching keeps a normal run at one request per URL per few hours.

Set HS_OFFLINE=1 (or pass offline=True) to work from cache only.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import time
import urllib.error
import urllib.request

# A short, plain UA string. A long spoofed "Chrome/122..." UA string is what
# gets Yahoo's chart endpoint to answer 429 (tested 2026-12-24).
DEFAULT_UA = "Mozilla/5.0"
# SEC requires a User-Agent that names the tool and a contact address.
SEC_UA = "halal-signals/0.2 (research tool; contact: apdoo0x0@gmail.com)"

CACHE_DIR = os.environ.get(
    "HS_CACHE", os.path.join(os.path.expanduser("~"), ".cache", "halal-signals")
)
OFFLINE = os.environ.get("HS_OFFLINE", "") not in ("", "0", "false", "False")


class HttpError(RuntimeError):
    """Raised when a request fails and no cached copy can stand in."""


def _paths(url: str):
    h = hashlib.sha1(url.encode("utf-8")).hexdigest()
    base = os.path.join(CACHE_DIR, h[:2], h)
    return base + ".bin", base + ".json"


def _read_cache(url: str):
    body_path, meta_path = _paths(url)
    if not (os.path.exists(body_path) and os.path.exists(meta_path)):
        return None
    try:
        with open(meta_path, "r", encoding="utf-8") as fh:
            meta = json.load(fh)
        with open(body_path, "rb") as fh:
            body = fh.read()
        return meta, body
    except (OSError, ValueError):
        return None


def _write_cache(url: str, body: bytes, status: int):
    body_path, meta_path = _paths(url)
    try:
        os.makedirs(os.path.dirname(body_path), exist_ok=True)
        with open(body_path, "wb") as fh:
            fh.write(body)
        with open(meta_path, "w", encoding="utf-8") as fh:
            json.dump({"url": url, "fetched_at": time.time(), "status": status}, fh)
    except OSError:
        pass  # a read-only home directory must not break a run


def get(
    url: str,
    *,
    ua: str | None = None,
    headers: dict | None = None,
    ttl: float = 6 * 3600,
    offline: bool | None = None,
    timeout: float = 30.0,
    max_bytes: int = 40 * 1024 * 1024,
) -> bytes:
    """GET a URL as bytes, using the cache when it is fresh or when offline."""
    use_offline = OFFLINE if offline is None else offline
    cached = _read_cache(url)
    if cached:
        meta, body = cached
        fresh = (time.time() - float(meta.get("fetched_at", 0))) <= ttl
        if use_offline or fresh:
            return body
    if use_offline:
        raise HttpError(f"offline mode and no cached copy for {url}")

    hdrs = {"User-Agent": ua or DEFAULT_UA, "Accept-Encoding": "gzip"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(max_bytes)
            status = resp.status
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
    except urllib.error.HTTPError as exc:
        # Serve a stale cache rather than failing the whole run.
        if cached:
            return cached[1]
        raise HttpError(f"HTTP {exc.code} for {url}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if cached:
            return cached[1]
        raise HttpError(f"network error for {url}: {exc}") from exc

    _write_cache(url, raw, status)
    return raw


def get_text(url: str, **kwargs) -> str:
    return get(url, **kwargs).decode("utf-8", errors="replace")


def get_json(url: str, **kwargs):
    body = get(url, **kwargs)
    try:
        return json.loads(body)
    except ValueError as exc:
        raise HttpError(f"response from {url} was not JSON: {exc}") from exc
