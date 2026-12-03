"""Shared test helpers: fixture loading, a fake network and a one-call check runner."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from seo_audit.checks import REGISTRY, load_checks
from seo_audit.context import AuditOptions, PageContext, SiteContext, SiteInfo
from seo_audit.models import FetchResult, Finding

FIXTURES = Path(__file__).parent / "fixtures"
ORIGIN = "https://example.test"
HTML_HEADERS = {"content-type": "text/html; charset=utf-8"}


def fixture_html(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def make_ctx(
    html: str | None = None,
    *,
    url: str = f"{ORIGIN}/page/",
    status: int | None = 200,
    headers: dict[str, str] | None = None,
    fixture: str | None = None,
    site: SiteInfo | None = None,
    options: AuditOptions | None = None,
    redirects: list[tuple[str, int]] | None = None,
    final_url: str | None = None,
    rendered: bool = False,
    error: str | None = None,
) -> PageContext:
    from seo_audit.audit import build_page_context

    if fixture:
        html = fixture_html(fixture)
    hdrs = {**HTML_HEADERS, **(headers or {})}
    fetch = FetchResult(
        url=url,
        final_url=final_url or url,
        status=status,
        headers=hdrs,
        body=(html or "").encode(),
        redirects=redirects or [],
        error=error,
    )
    return build_page_context(
        fetch, site or SiteInfo.for_url(url), options or AuditOptions(), rendered=rendered
    )


def run_check(check_id: str, target: PageContext | SiteContext) -> list[Finding] | None:
    """Run one registered check; stamps ids like the real runner does."""
    load_checks()
    spec = REGISTRY[check_id]
    result = spec.func(target)
    for f in result or []:
        f.id, f.category = spec.id, spec.category
    return result


def site_ctx(pages: list[PageContext], **kw: object) -> SiteContext:
    site = pages[0].site if pages else SiteInfo.for_url(ORIGIN)
    return SiteContext(site=site, pages=pages, options=AuditOptions(), **kw)  # type: ignore[arg-type]


class FakeFetcher:
    """In-memory network: ``routes`` maps URL -> (status, headers, body) or a FetchResult."""

    def __init__(self, routes: dict[str, object] | None = None) -> None:
        self.routes = routes or {}
        self.user_agent = "seo-audit-test/0 (tests)"
        self.requests: list[tuple[str, str]] = []

    def get(self, url: str, *, max_bytes: int = 0, method: str = "GET") -> FetchResult:
        self.requests.append((method, url))
        route = self.routes.get(url)
        if route is None:
            return FetchResult(url=url, final_url=url, status=404, headers=HTML_HEADERS, body=b"nf")
        if isinstance(route, FetchResult):
            return route
        status, headers, body = route  # type: ignore[misc]
        if isinstance(body, str):
            body = body.encode()
        return FetchResult(url=url, final_url=url, status=status, headers=headers, body=body)


@pytest.fixture
def ids() -> Callable[[list[Finding] | None], list[str]]:
    return lambda fs: [f.id for f in (fs or [])]
