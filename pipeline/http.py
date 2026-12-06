"""One HTTP client for every source: polite User-Agent, per-host spacing, retries with backoff."""

from __future__ import annotations

import time
from urllib.parse import urlsplit

import httpx

from pipeline.config import USER_AGENT, contact_email

RETRY_STATUSES = {429, 500, 502, 503, 504}
_last_call: dict[str, float] = {}


class FetchError(RuntimeError):
    def __init__(self, status: int | None, url: str):
        super().__init__(f"fetch failed ({status}) for {url}")
        self.status = status
        self.url = url


def make_client(transport: httpx.BaseTransport | None = None, timeout: float = 30.0) -> httpx.Client:
    email = contact_email()
    ua = f"{USER_AGENT} (mailto:{email})" if email else USER_AGENT
    return httpx.Client(
        headers={"User-Agent": ua},
        timeout=httpx.Timeout(timeout),
        follow_redirects=True,
        transport=transport,
    )


def _space(host: str, min_interval: float) -> None:
    now = time.monotonic()
    last = _last_call.get(host)
    if last is not None and now - last < min_interval:
        time.sleep(min_interval - (now - last))


def _request(client: httpx.Client, url: str, params: dict | None, min_interval: float, retries: int,
             headers: dict | None = None) -> httpx.Response:
    host = urlsplit(url).netloc
    delay = 1.0
    status: int | None = None
    for attempt in range(retries + 1):
        _space(host, min_interval)
        try:
            response = client.get(url, params=params, headers=headers)
            status = response.status_code
        except httpx.TransportError:
            response, status = None, None
        _last_call[host] = time.monotonic()
        if response is not None and response.status_code < 400:
            return response
        if response is not None and status not in RETRY_STATUSES:
            break
        if attempt == retries:
            break
        wait = delay
        if response is not None and response.headers.get("Retry-After", "").isdigit():
            wait = float(response.headers["Retry-After"])
        time.sleep(wait)
        delay *= 2
    raise FetchError(status, url)


def get_json(client: httpx.Client, url: str, params: dict | None = None, *, min_interval: float = 1.0,
             retries: int = 4, headers: dict | None = None) -> dict:
    return _request(client, url, params, min_interval, retries, headers).json()


def get_text(client: httpx.Client, url: str, params: dict | None = None, *, min_interval: float = 1.0,
             retries: int = 4, headers: dict | None = None) -> str:
    return _request(client, url, params, min_interval, retries, headers).text
