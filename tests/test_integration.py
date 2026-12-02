"""Live-network tests. Skipped unless ``SEO_AUDIT_INTEGRATION=1`` (CI runs them in a separate job)."""

from __future__ import annotations

import os

import pytest

from seo_audit.audit import run_audit
from seo_audit.context import AuditOptions

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("SEO_AUDIT_INTEGRATION") != "1", reason="set SEO_AUDIT_INTEGRATION=1 to run"
    ),
]


def test_example_com():
    res = run_audit("https://example.com/", AuditOptions(delay=0.5))
    assert res.pages[0].fetch.status == 200
    ids = {f.id for f in res.findings}
    assert "meta-description-present" in ids and "check-error" not in ids
    assert 0 <= res.score.value <= 100


def test_wikipedia_article_is_rich_and_crawlable():
    res = run_audit(
        "https://en.wikipedia.org/wiki/Search_engine_optimization", AuditOptions(delay=0.5)
    )
    page = res.pages[0]
    assert page.fetch.status == 200 and page.page and page.page.word_count > 1000
    assert not any(f.id == "title-present" for f in res.findings)
    assert "check-error" not in {f.id for f in res.findings}


def test_404_page_reported_critical():
    res = run_audit("https://httpbin.org/status/404", AuditOptions(delay=0.5))
    assert any(f.id == "http-status" and f.severity.value == "critical" for f in res.findings)


def test_small_crawl_stays_on_domain_and_within_limits():
    res = run_audit(
        "https://example.com/", AuditOptions(crawl=True, max_pages=3, max_depth=1, delay=0.5)
    )
    assert len(res.pages) <= 3
    assert all("example.com" in p.final_url or "iana.org" not in p.url for p in res.pages)
