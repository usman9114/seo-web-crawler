from __future__ import annotations

import httpx
import pytest

from seo_audit.fetcher import HttpxFetcher, RateLimiter


def fetcher(handler, **kw) -> HttpxFetcher:
    sleeps: list[float] = []
    f = HttpxFetcher(transport=httpx.MockTransport(handler), sleep=sleeps.append, backoff=0.1, **kw)
    f.sleeps = sleeps  # type: ignore[attr-defined]
    return f


def test_simple_get_sets_polite_user_agent():
    seen = {}

    def h(req: httpx.Request) -> httpx.Response:
        seen["ua"] = req.headers["user-agent"]
        return httpx.Response(200, text="<p>hi</p>", headers={"content-type": "text/html"})

    res = fetcher(h).get("https://a.test/")
    assert res.ok and res.is_html and res.text == "<p>hi</p>"
    assert seen["ua"].startswith("seo-audit/") and "robots.txt" in seen["ua"]


def test_redirect_chain_recorded():
    def h(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/a":
            return httpx.Response(301, headers={"location": "/b"})
        if req.url.path == "/b":
            return httpx.Response(302, headers={"location": "https://a.test/c"})
        return httpx.Response(200, text="end")

    res = fetcher(h).get("https://a.test/a")
    assert res.status == 200 and res.final_url == "https://a.test/c"
    assert res.redirects == [("https://a.test/a", 301), ("https://a.test/b", 302)]


def test_redirect_loop_and_limit():
    loop = fetcher(lambda r: httpx.Response(302, headers={"location": str(r.url)}))
    assert "loop" in (loop.get("https://a.test/x").error or "")

    def endless(req: httpx.Request) -> httpx.Response:
        n = int(req.url.path.strip("/") or 0)
        return httpx.Response(302, headers={"location": f"/{n + 1}"})

    res = fetcher(endless).get("https://a.test/0")
    assert "redirects" in (res.error or "")


def test_retry_on_503_then_success_and_backoff():
    calls = []

    def h(req: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(503 if len(calls) < 3 else 200, text="ok")

    f = fetcher(h, retries=2)
    res = f.get("https://a.test/")
    assert res.status == 200 and len(calls) == 3
    assert len(f.sleeps) == 2 and f.sleeps[1] >= f.sleeps[0]  # exponential-ish backoff


def test_gives_up_after_retries_and_returns_last_status():
    f = fetcher(lambda r: httpx.Response(503, text="down"), retries=1)
    res = f.get("https://a.test/")
    assert res.status == 503 and res.error is None


def test_retry_after_header_respected():
    calls = []

    def h(req: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after": "2"})
        return httpx.Response(200, text="ok")

    f = fetcher(h, retries=1)
    assert f.get("https://a.test/").status == 200
    assert f.sleeps[0] >= 2


def test_transport_error_becomes_error_not_exception():
    def h(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    res = fetcher(h, retries=1).get("https://a.test/")
    assert res.status is None and "ConnectError" in (res.error or "")


def test_timeout_becomes_error():
    def h(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    res = fetcher(h, retries=0).get("https://a.test/")
    assert res.status is None and "ReadTimeout" in (res.error or "")


def test_body_is_capped():
    f = fetcher(lambda r: httpx.Response(200, content=b"x" * 5000))
    res = f.get("https://a.test/", max_bytes=1000)
    assert len(res.body) == 1000 and res.truncated


def test_head_has_no_body_and_unsupported_scheme_rejected():
    f = fetcher(lambda r: httpx.Response(200, content=b"body"))
    assert f.get("https://a.test/", method="HEAD").body == b""
    assert f.get("ftp://a.test/x").error
    assert f.get("file:///etc/passwd").error


def test_rate_limiter_spaces_requests_per_host():
    now = [0.0]
    slept: list[float] = []

    def sleep(s: float) -> None:
        slept.append(s)
        now[0] += s

    rl = RateLimiter(1.0, clock=lambda: now[0], sleep=sleep)
    rl.wait("a.test")
    rl.wait("a.test")
    rl.wait("b.test")  # different host: no wait
    assert slept == [pytest.approx(1.0)]
