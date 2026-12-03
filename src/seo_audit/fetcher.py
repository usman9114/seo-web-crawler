"""HTTP fetching. Two interchangeable implementations behind one ``Fetcher`` protocol.

* ``HttpxFetcher``  - default; timeouts, retries with backoff, per-host rate limiting.
* ``UrllibFetcher`` - standard-library fallback (used by the single-file agent-skill build).

Neither raises on network problems: failures are returned in ``FetchResult.error`` so that an
unreachable page becomes a *finding*, not a crash. Redirects are followed manually so the full
chain is recorded (Google follows up to 10 hops - see RESEARCH.md A1).
"""

from __future__ import annotations

import logging
import random
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Protocol
from urllib.parse import urljoin, urlsplit

from seo_audit import __version__
from seo_audit.models import FetchResult

log = logging.getLogger("seo_audit.fetch")

DEFAULT_USER_AGENT = f"seo-audit/{__version__} (open-source SEO audit tool; honours robots.txt)"
MAX_REDIRECTS = 10
REDIRECT_STATUSES = {301, 302, 303, 307, 308}
RETRY_STATUSES = {429, 502, 503, 504}
DEFAULT_MAX_BYTES = 5 * 1024 * 1024


class Fetcher(Protocol):
    user_agent: str

    def get(
        self, url: str, *, max_bytes: int = DEFAULT_MAX_BYTES, method: str = "GET"
    ) -> FetchResult: ...


class RateLimiter:
    """Guarantees at least ``min_interval`` seconds between requests to the same host."""

    def __init__(
        self,
        min_interval: float = 1.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.min_interval = max(0.0, min_interval)
        self._clock, self._sleep = clock, sleep
        self._next_ok: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, host: str, extra: float = 0.0) -> None:
        interval = max(self.min_interval, extra)
        with self._lock:
            now = self._clock()
            ready = self._next_ok.get(host, now)
            delay = max(0.0, ready - now)
            self._next_ok[host] = max(now, ready) + interval
        if delay:
            self._sleep(delay)


def _backoff(attempt: int, base: float, retry_after: str | None) -> float:
    if retry_after and retry_after.strip().isdigit():
        return min(float(retry_after), 30.0)
    return float(min(base * (2**attempt) + random.uniform(0, base / 2), 10.0))


def _check_scheme(url: str) -> str | None:
    scheme = urlsplit(url).scheme.lower()
    if scheme not in ("http", "https"):
        return f"unsupported URL scheme {scheme!r}"
    if not urlsplit(url).netloc:
        return "URL has no host"
    return None


class HttpxFetcher:
    """Fetcher built on ``httpx`` (sync)."""

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = 15.0,
        retries: int = 2,
        backoff: float = 0.5,
        rate_limiter: RateLimiter | None = None,
        transport: object | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        import httpx

        self._httpx = httpx
        self.user_agent = user_agent
        self.retries = max(0, retries)
        self.backoff = backoff
        self.rate = rate_limiter or RateLimiter(0.0)
        self._sleep = sleep
        self._client = httpx.Client(
            headers={
                "User-Agent": user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.5",
            },
            timeout=httpx.Timeout(timeout, connect=min(timeout, 10.0)),
            follow_redirects=False,
            transport=transport,  # type: ignore[arg-type]
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpxFetcher:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def get(
        self, url: str, *, max_bytes: int = DEFAULT_MAX_BYTES, method: str = "GET"
    ) -> FetchResult:
        started = time.monotonic()
        result = FetchResult(url=url, final_url=url)
        if err := _check_scheme(url):
            result.error = err
            return result
        current = url
        for _hop in range(MAX_REDIRECTS + 1):
            resp = self._request_with_retries(current, max_bytes, method, result)
            if resp is None:
                break
            status, headers, body, truncated = resp
            result.status, result.headers, result.body, result.truncated = (
                status,
                headers,
                body,
                truncated,
            )
            result.final_url = current
            loc = headers.get("location")
            if status in REDIRECT_STATUSES and loc:
                result.redirects.append((current, status))
                nxt = urljoin(current, loc)
                if err := _check_scheme(nxt):
                    result.error = f"redirect to unsupported target: {err}"
                    break
                if nxt == current or any(nxt == u for u, _ in result.redirects):
                    result.error = "redirect loop"
                    break
                current = nxt
                continue
            break
        else:
            result.error = f"more than {MAX_REDIRECTS} redirects"
        result.elapsed = time.monotonic() - started
        return result

    def _request_with_retries(
        self, url: str, max_bytes: int, method: str, result: FetchResult
    ) -> tuple[int, dict[str, str], bytes, bool] | None:
        httpx = self._httpx
        host = urlsplit(url).netloc
        for attempt in range(self.retries + 1):
            self.rate.wait(host)
            try:
                with self._client.stream(method, url) as resp:
                    headers = {k.lower(): v for k, v in resp.headers.items()}
                    body = bytearray()
                    truncated = False
                    if method != "HEAD":
                        for chunk in resp.iter_bytes():
                            body += chunk
                            if len(body) > max_bytes:
                                truncated = True
                                del body[max_bytes:]
                                break
                    if resp.status_code in RETRY_STATUSES and attempt < self.retries:
                        delay = _backoff(attempt, self.backoff, headers.get("retry-after"))
                        log.info("%s -> %s, retry in %.1fs", url, resp.status_code, delay)
                        self._sleep(delay)
                        continue
                    result.error = None
                    return resp.status_code, headers, bytes(body), truncated
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                result.error = f"{type(exc).__name__}: {exc}"[:200]
                if attempt < self.retries:
                    self._sleep(_backoff(attempt, self.backoff, None))
                    continue
            except httpx.HTTPError as exc:  # pragma: no cover - defensive
                result.error = f"{type(exc).__name__}: {exc}"[:200]
                return None
        return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


class UrllibFetcher:
    """Standard-library fetcher with the same behaviour (timeouts, retries, manual redirects)."""

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = 15.0,
        retries: int = 2,
        backoff: float = 0.5,
        rate_limiter: RateLimiter | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.user_agent, self.timeout = user_agent, timeout
        self.retries, self.backoff = max(0, retries), backoff
        self.rate = rate_limiter or RateLimiter(0.0)
        self._sleep = sleep
        self._opener = urllib.request.build_opener(_NoRedirect)

    def get(
        self, url: str, *, max_bytes: int = DEFAULT_MAX_BYTES, method: str = "GET"
    ) -> FetchResult:
        started = time.monotonic()
        result = FetchResult(url=url, final_url=url)
        if err := _check_scheme(url):
            result.error = err
            return result
        current = url
        for _hop in range(MAX_REDIRECTS + 1):
            got = self._once(current, max_bytes, method, result)
            if got is None:
                break
            result.status, result.headers, result.body, result.truncated = got
            result.final_url = current
            loc = result.headers.get("location")
            if result.status in REDIRECT_STATUSES and loc:
                result.redirects.append((current, result.status))
                nxt = urljoin(current, loc)
                if err := _check_scheme(nxt):
                    result.error = f"redirect to unsupported target: {err}"
                    break
                if any(nxt == u for u, _ in result.redirects) or nxt == current:
                    result.error = "redirect loop"
                    break
                current = nxt
                continue
            break
        else:
            result.error = f"more than {MAX_REDIRECTS} redirects"
        result.elapsed = time.monotonic() - started
        return result

    def _once(
        self, url: str, max_bytes: int, method: str, result: FetchResult
    ) -> tuple[int, dict[str, str], bytes, bool] | None:
        host = urlsplit(url).netloc
        for attempt in range(self.retries + 1):
            self.rate.wait(host)
            req = urllib.request.Request(
                url,
                method=method,
                headers={
                    "User-Agent": self.user_agent,
                    "Accept": "*/*",
                    "Accept-Encoding": "identity",
                },
            )
            try:
                try:
                    resp = self._opener.open(req, timeout=self.timeout)
                except urllib.error.HTTPError as exc:
                    resp = exc  # HTTPError is also a response
                with resp:
                    headers = {k.lower(): v for k, v in resp.headers.items()}
                    body = b"" if method == "HEAD" else resp.read(max_bytes + 1)
                    truncated = len(body) > max_bytes
                    status = int(resp.status if hasattr(resp, "status") else resp.code)
                if status in RETRY_STATUSES and attempt < self.retries:
                    self._sleep(_backoff(attempt, self.backoff, headers.get("retry-after")))
                    continue
                result.error = None
                return status, headers, body[:max_bytes], truncated
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
                result.error = f"{type(exc).__name__}: {exc}"[:200]
                if attempt < self.retries:
                    self._sleep(_backoff(attempt, self.backoff, None))
                    continue
        return None
