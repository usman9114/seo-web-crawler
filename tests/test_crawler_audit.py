from __future__ import annotations

import json

import pytest

from conftest import FakeFetcher, fixture_html
from seo_audit.audit import AuditResult, run_audit
from seo_audit.context import AuditOptions
from seo_audit.crawler import Frontier, extract_links, robots_token
from seo_audit.models import Finding, Severity
from seo_audit.parser import parse_html
from seo_audit.psi import parse_psi
from seo_audit.reporters import render
from seo_audit.robots import RobotsInfo, RobotsTxt
from seo_audit.score import compute_score
from seo_audit.urls import is_crawlable_href, normalize_url, same_site

H = {"content-type": "text/html; charset=utf-8"}


def page(title: str, links: list[str]) -> tuple[int, dict[str, str], str]:
    body = "".join(f'<a href="{u}">{u} link text</a> ' for u in links)
    return (
        200,
        H,
        f"<html lang='en'><head><title>{title}</title></head><body><h1>{title}</h1>{body}</body></html>",
    )


SITE = {
    "https://a.test/": page(
        "Home", ["/a/", "/b/", "/private/x", "https://other.test/", "/file.pdf", "mailto:x@y.z"]
    ),
    "https://a.test/a/": page("A", ["/", "/c/"]),
    "https://a.test/b/": page("B", ["/a/"]),
    "https://a.test/c/": page("C", ["/d/"]),
    "https://a.test/d/": page("D", []),
    "https://a.test/private/x": page("Private", []),
    "https://a.test/robots.txt": (
        200,
        {"content-type": "text/plain"},
        "User-agent: *\nDisallow: /private/\n",
    ),
}


def test_urls_helpers():
    assert normalize_url("HTTP://Example.com:80/a#frag") == "http://example.com/a"
    assert normalize_url("../x", "https://a.test/d/e/") == "https://a.test/d/x"
    assert same_site("https://www.a.test/x", "a.test") and not same_site(
        "https://b.test/", "a.test"
    )
    assert (
        not is_crawlable_href("mailto:a@b.c")
        and not is_crawlable_href("#top")
        and is_crawlable_href("/x")
    )


def test_robots_token():
    assert robots_token("seo-audit/2.0 (open-source)") == "seo-audit"


def test_extract_links_dedupes_and_resolves():
    p = parse_html(
        '<base href="https://a.test/dir/"><a href="x">1</a><a href="x#f">2</a><a href="mailto:a@b.c">m</a>'
    )
    assert extract_links(p, "https://a.test/") == ["https://a.test/dir/x"]


def test_frontier_limits_depth_and_scope():
    f = Frontier("a.test", None, "seo-audit/2", max_pages=3, max_depth=1)
    assert f.add("https://a.test/", 0)
    assert not f.add("https://a.test/", 0)  # duplicate
    assert not f.add("https://other.test/", 1)  # other domain
    assert not f.add("https://a.test/deep", 2)  # beyond depth
    assert not f.add("https://a.test/doc.pdf", 1)  # non-HTML
    assert f.add("https://www.a.test/w", 1)  # www counts as same site
    assert f.add("https://a.test/x", 1)
    assert not f.add("https://a.test/y", 1) and f.skipped_limit == 1  # page cap reached
    assert [u for u, _ in iter(f.pop, None)] == [
        "https://a.test/",
        "https://www.a.test/w",
        "https://a.test/x",
    ]


def test_frontier_respects_robots_but_not_for_start_url():
    ri = RobotsInfo("u", 200, None, RobotsTxt.parse("User-agent: *\nDisallow: /"))
    f = Frontier("a.test", ri, "seo-audit/2")
    assert f.add("https://a.test/", 0, force=True)
    assert not f.add("https://a.test/other", 1) and f.skipped_robots == ["https://a.test/other"]


def test_hard_cap_on_pages():
    assert Frontier("a.test", None, "x", max_pages=10_000).max_pages == 500


def audit(opts: AuditOptions | None = None, routes=None, url="https://a.test/") -> AuditResult:
    opts = opts or AuditOptions()
    return run_audit(url, opts, fetcher=FakeFetcher(routes or SITE))


def test_single_page_audit_fetches_only_one_page():
    f = FakeFetcher(SITE)
    res = run_audit("https://a.test/", AuditOptions(), fetcher=f)
    html_gets = [u for m, u in f.requests if m == "GET" and u.endswith("/") and u.count("/") == 3]
    assert len(res.pages) == 1
    assert "https://a.test/a/" not in [u for _, u in f.requests]
    assert html_gets  # the start page itself


def test_crawl_respects_depth_robots_and_scope():
    res = audit(AuditOptions(crawl=True, max_depth=1, max_pages=50))
    urls = {p.url for p in res.pages}
    assert urls == {
        "https://a.test/",
        "https://a.test/a/",
        "https://a.test/b/",
    }  # not /c/ (depth 2), /private/, other domain, pdf
    assert any("robots.txt disallows" in n for n in res.notes)


def test_crawl_page_limit_note():
    res = audit(AuditOptions(crawl=True, max_depth=5, max_pages=2))
    assert len(res.pages) == 2 and any("max-pages" in n for n in res.notes)


def test_check_links_marks_broken_internal_links():
    routes = dict(SITE)
    routes["https://a.test/"] = page("Home", ["/gone/", "/a/"])
    res = audit(AuditOptions(check_links=True), routes)
    assert any(f.id == "broken-links" and f.details["count"] == 1 for f in res.findings)


def test_site_facts_gathered():
    routes = dict(SITE)
    routes["https://a.test/llms.txt"] = (200, {"content-type": "text/plain"}, "# a\n")
    routes["http://a.test/"] = (200, H, "x")  # plain http does not redirect
    res = audit(AuditOptions(), routes)
    assert res.site.llms_txt.present and res.site.http_redirects_to_https is False
    assert any(f.id == "https-redirect" for f in res.findings)


def test_llms_txt_html_soft_404_is_not_counted():
    routes = dict(SITE)
    routes["https://a.test/llms.txt"] = (200, H, "<html>not found page</html>")
    assert not audit(AuditOptions(), routes).site.llms_txt.present


def test_unreachable_start_page_flagged():
    res = audit(routes={}, url="https://nowhere.test/")
    assert res.pages[0].fetch.status == 404  # fake network returns 404
    assert any(f.id == "http-status" and f.severity is Severity.CRITICAL for f in res.findings)


def test_invalid_url_rejected():
    with pytest.raises(ValueError):
        run_audit("ftp://a.test/", AuditOptions(), fetcher=FakeFetcher())


def test_bare_domain_gets_https():
    assert audit(url="a.test").url == "https://a.test/"


def test_a_crashing_check_becomes_an_info_finding(monkeypatch):
    from seo_audit.checks import REGISTRY

    spec = REGISTRY["h1-present"]
    monkeypatch.setitem(
        REGISTRY, "h1-present", type(spec)(**{**spec.__dict__, "func": lambda c: 1 / 0})
    )
    res = audit()
    errs = [f for f in res.findings if f.id == "check-error"]
    assert errs and errs[0].severity is Severity.INFO and "h1-present" in errs[0].found


# ----------------------------------------------------------------------------- score ----------


def F(sev: Severity, cid: str, url: str = "", debated: bool = False) -> Finding:
    return Finding(sev, "f", "w", "x", "s", id=cid, url=url, debated=debated)


def test_score_site_vs_page_weighting_and_floor():
    fs = [F(Severity.CRITICAL, "robots-txt"), F(Severity.WARNING, "h1-present", "u1")]
    s = compute_score(fs, {"robots-txt": "site", "h1-present": "page"}, {"h1-present": 4}, set())
    assert s.value == round(100 - 15 - 5 * 1 / 4)
    worst = [F(Severity.CRITICAL, f"c{i}") for i in range(10)]
    assert compute_score(worst, {f"c{i}": "site" for i in range(10)}, {}, set()).value == 0


def test_score_info_and_debated_never_deduct_and_checks_counted_once():
    fs = [F(Severity.INFO, "a"), F(Severity.WARNING, "llms-txt", debated=True)]
    assert compute_score(fs, {"a": "site", "llms-txt": "site"}, {}, {"llms-txt"}).value == 100
    twice = [F(Severity.WARNING, "x", "u1"), F(Severity.CRITICAL, "x", "u1")]
    s = compute_score(twice, {"x": "page"}, {"x": 1}, set())
    assert len(s.deductions) == 1 and s.deductions[0].severity is Severity.CRITICAL


# ----------------------------------------------------------------------------- psi --------------


def test_parse_psi_converts_cls_and_ignores_missing():
    payload = {
        "loadingExperience": {
            "metrics": {
                "LARGEST_CONTENTFUL_PAINT_MS": {"percentile": 2100, "category": "FAST"},
                "CUMULATIVE_LAYOUT_SHIFT_SCORE": {"percentile": 12, "category": "FAST"},
            }
        }
    }
    out = parse_psi(payload)
    assert (
        out["LCP"]["percentile"] == 2100 and out["CLS"]["percentile"] == 0.12 and "INP" not in out
    )
    assert parse_psi({}) == {}


def test_psi_failure_is_a_note_not_a_crash():
    res = run_audit(
        "https://a.test/",
        AuditOptions(psi=True),
        fetcher=FakeFetcher(SITE),
        psi_fetcher=FakeFetcher({}),  # every PSI request 404s
    )
    assert any("Core Web Vitals not included" in n for n in res.notes)


# ----------------------------------------------------------------------------- reporters --------


def full_result() -> AuditResult:
    routes = dict(SITE)
    routes["https://a.test/"] = (200, H, fixture_html("problems.html"))
    return audit(AuditOptions(), routes)


def test_json_report_schema():
    d = json.loads(render(full_result(), "json"))
    assert d["schema_version"] == 1 and d["tool"]["name"] == "seo-audit"
    assert {"score", "counts", "site", "pages", "checks", "findings", "notes"} <= set(d)
    f = d["findings"][0]
    assert {"id", "severity", "found", "why", "fix", "source", "category", "url", "debated"} <= set(
        f
    )
    assert d["findings"] == sorted(
        d["findings"],
        key=lambda x: ({"critical": 0, "warning": 1, "info": 2}[x["severity"]], x["id"], x["url"]),
    )


def test_markdown_report_has_score_method_and_sources():
    md = render(full_result(), "markdown")
    assert "## How the score works" in md and "**Fix:**" in md and "**Source:** <https://" in md
    assert "## Limitations" in md and "DEBATED" in md


def test_html_report_escapes_page_content():
    routes = dict(SITE)
    routes["https://a.test/"] = (
        200,
        H,
        '<title>x</title><a href="/"><script>alert(1)</script>&lt;b&gt;</a><img src=\'"><script>alert(2)</script>\'>',
    )
    html = render(audit(AuditOptions(), routes), "html")
    assert "<script>alert" not in html
    assert (
        html.startswith("<!doctype html>")
        and "<style>" in html
        and "http://" not in html.split("</style>")[0]
    )


def test_unknown_format_rejected():
    with pytest.raises(ValueError):
        render(full_result(), "pdf")
