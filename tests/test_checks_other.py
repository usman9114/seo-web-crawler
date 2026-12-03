from __future__ import annotations

from conftest import ORIGIN, make_ctx, run_check, site_ctx
from seo_audit.checks.ai import crawler_status
from seo_audit.checks.mobile import parse_viewport
from seo_audit.checks.structured_data import jsonld_nodes, node_types
from seo_audit.context import LlmsTxtInfo, SiteInfo
from seo_audit.models import Severity
from seo_audit.robots import RobotsInfo, RobotsTxt

# ----------------------------------------------------------------------------- links ---------


def test_link_checks():
    bad = make_ctx(fixture="problems.html")
    assert run_check("link-text-generic", bad)[0].severity is Severity.WARNING
    assert run_check("link-empty", bad)
    assert run_check("link-not-crawlable", bad)
    assert run_check("nofollow-internal", bad)
    good = make_ctx(fixture="good.html")
    for cid in ("link-text-generic", "link-empty", "link-not-crawlable", "nofollow-internal"):
        assert run_check(cid, good) == [], cid


def test_internal_links_requires_enough_text():
    assert run_check("internal-links", make_ctx(fixture="bare.html")) is None
    assert run_check("internal-links", make_ctx(fixture="good.html")) == []


def test_broken_links_site_check():
    page = make_ctx('<a href="/gone/">x</a><a href="/ok/">y</a>', url=f"{ORIGIN}/p/")
    assert run_check("broken-links", site_ctx([page])) is None  # no link check ran
    sc = site_ctx([page], status_by_url={f"{ORIGIN}/gone/": 404, f"{ORIGIN}/ok/": 200})
    f = run_check("broken-links", sc)
    assert f[0].severity is Severity.WARNING and f[0].details["count"] == 1
    ok = site_ctx([page], status_by_url={f"{ORIGIN}/gone/": 200, f"{ORIGIN}/ok/": 200})
    assert run_check("broken-links", ok) == []


# ----------------------------------------------------------------------------- images --------


def test_image_checks():
    bad = make_ctx(fixture="problems.html")
    assert run_check("img-alt-missing", bad)[0].severity is Severity.WARNING
    good = make_ctx(fixture="good.html")
    assert run_check("img-alt-missing", good) == []
    assert run_check("img-dimensions", good) == []
    assert run_check("img-lazy-first", good) == []
    assert run_check("img-fetchpriority", good) == []
    assert run_check("img-modern-format", good) == []


def test_lazy_loaded_first_image_is_flagged_as_info():
    html = '<img src="/hero.jpg" alt="h" loading="lazy" width="1" height="1"><img src="/b.jpg" alt="b">'
    # a heuristic (the first image is often, not always, the LCP element), so info only
    assert run_check("img-lazy-first", make_ctx(html))[0].severity is Severity.INFO


def test_legacy_formats_flagged_only_when_no_modern_alternative():
    legacy = "".join(f'<img src="/{i}.jpg" alt="a" width="1" height="1">' for i in range(3))
    assert run_check("img-modern-format", make_ctx(legacy))
    assert run_check("img-modern-format", make_ctx(legacy + '<img src="/x.webp" alt="a">')) == []


# ----------------------------------------------------------------------------- structured data


def test_jsonld_valid_and_context():
    bad = make_ctx(fixture="problems.html")
    assert run_check("jsonld-valid", bad)[0].severity is Severity.WARNING
    assert run_check("jsonld-valid", make_ctx(fixture="good.html")) == []
    assert run_check("jsonld-valid", make_ctx(fixture="bare.html")) is None
    # one valid block that lacks @context/@type
    ctx = make_ctx('<script type="application/ld+json">{"name": "x"}</script>')
    assert run_check("jsonld-context-type", ctx)[0].severity is Severity.WARNING
    assert run_check("jsonld-context-type", make_ctx(fixture="good.html")) == []


def test_jsonld_types_reports_google_deprecations():
    faq = make_ctx(
        '<script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage"}</script>'
    )
    f = run_check("jsonld-types", faq)
    assert any("FAQPage" in x.found and "rich results" in x.why for x in f)
    assert all(x.severity is Severity.INFO for x in f)
    assert run_check("jsonld-types", make_ctx(fixture="bare.html"))[0].severity is Severity.INFO
    types = run_check("jsonld-types", make_ctx(fixture="good.html"))
    assert "Article" in types[-1].found and "Person" in types[-1].found


def test_jsonld_helpers():
    doc = {
        "@graph": [{"@type": "WebSite"}, {"@type": ["Organization", "https://schema.org/Brand"]}]
    }
    names = [t for n in jsonld_nodes(doc) for t in node_types(n)]
    assert {"WebSite", "Organization", "Brand"} <= set(names)


def test_microdata_noted_when_no_jsonld():
    ctx = make_ctx('<div itemscope itemtype="https://schema.org/Product"></div>')
    assert "Microdata" in run_check("jsonld-types", ctx)[0].found


# ----------------------------------------------------------------------------- social ---------


def test_social_checks():
    assert run_check("og-required", make_ctx(fixture="good.html")) == []
    f = run_check("og-required", make_ctx(fixture="bare.html"))
    assert f[0].severity is Severity.INFO and "og:title" in f[0].found
    assert run_check("twitter-card", make_ctx(fixture="good.html")) == []
    assert run_check("twitter-card", make_ctx(fixture="bare.html"))[0].severity is Severity.INFO


# ----------------------------------------------------------------------------- international ---


def test_lang_and_hreflang():
    assert run_check("lang-present", make_ctx(fixture="good.html")) == []
    assert run_check("lang-present", make_ctx(fixture="bare.html"))[0].severity is Severity.INFO
    assert (
        run_check("lang-present", make_ctx('<html lang="e n"><body>x'))[0].severity
        is Severity.WARNING
    )
    bad = make_ctx(fixture="problems.html")
    msgs = run_check("hreflang-valid", bad)
    assert msgs and "en-uk" in msgs[0].found and "GB" in msgs[0].found
    assert run_check("hreflang-valid", make_ctx(fixture="hreflang_en.html")) == []
    assert run_check("hreflang-valid", make_ctx(fixture="good.html")) is None
    en = make_ctx(fixture="hreflang_en.html", url=f"{ORIGIN}/en/")
    assert run_check("hreflang-self-reference", en) == []
    assert run_check("hreflang-x-default", en) == []
    assert run_check(
        "hreflang-self-reference", make_ctx(fixture="hreflang_en.html", url=f"{ORIGIN}/fr/")
    )
    assert run_check(
        "hreflang-x-default", make_ctx(fixture="hreflang_de_noreturn.html", url=f"{ORIGIN}/de/")
    )


def test_hreflang_return_links():
    en = make_ctx(fixture="hreflang_en.html", url=f"{ORIGIN}/en/")
    de = make_ctx(fixture="hreflang_de_noreturn.html", url=f"{ORIGIN}/de/")
    f = run_check("hreflang-reciprocal", site_ctx([en, de]))
    assert f[0].severity is Severity.WARNING and "/en/" in f[0].found
    assert run_check("hreflang-reciprocal", site_ctx([en])) is None


# ----------------------------------------------------------------------------- mobile ----------


def test_viewport_checks():
    assert run_check("viewport-present", make_ctx(fixture="good.html")) == []
    assert (
        run_check("viewport-present", make_ctx(fixture="bare.html"))[0].severity is Severity.WARNING
    )
    cfg = run_check("viewport-config", make_ctx(fixture="problems.html"))
    assert {f.severity for f in cfg} == {Severity.WARNING, Severity.INFO}
    assert run_check("viewport-config", make_ctx(fixture="good.html")) == []
    assert parse_viewport("width=device-width, initial-scale=1") == {
        "width": "device-width",
        "initial-scale": "1",
    }


def test_render_blocking_scripts_heuristic():
    assert run_check("render-blocking-scripts", make_ctx(fixture="problems.html"))
    assert run_check("render-blocking-scripts", make_ctx(fixture="good.html")) == []


def test_core_web_vitals_site_check():
    site = SiteInfo.for_url(ORIGIN)
    ctx = make_ctx(fixture="good.html", site=site)
    assert run_check("core-web-vitals", site_ctx([ctx])) is None
    site.psi = {
        "LCP": {"percentile": 4200, "category": "SLOW"},
        "INP": {"percentile": 100, "category": "FAST"},
        "CLS": {"percentile": 0.3, "category": "AVERAGE"},
    }
    f = run_check("core-web-vitals", site_ctx([ctx]))
    assert sorted(x.details["metric"] for x in f) == ["CLS", "LCP"]


# ----------------------------------------------------------------------------- security --------


def test_https_checks():
    assert run_check("https-used", make_ctx(fixture="good.html")) == []
    http = make_ctx(fixture="good.html", url="http://example.test/")
    assert run_check("https-used", http)[0].severity is Severity.CRITICAL


def test_mixed_content_active_vs_passive():
    html = '<script src="http://x.test/a.js"></script><img src="http://x.test/i.png" alt="i">'
    f = run_check("mixed-content", make_ctx(html))
    assert {x.severity for x in f} == {Severity.CRITICAL, Severity.WARNING}
    assert run_check("mixed-content", make_ctx(fixture="good.html")) == []
    assert run_check("mixed-content", make_ctx(html, url="http://example.test/")) is None


def test_hsts_and_security_headers():
    no = make_ctx(fixture="good.html")
    assert run_check("hsts", no)[0].severity is Severity.INFO
    yes = make_ctx(
        fixture="good.html",
        headers={
            "strict-transport-security": "max-age=63072000",
            "x-content-type-options": "nosniff",
            "content-security-policy": "default-src 'self'",
            "referrer-policy": "no-referrer",
        },
    )
    assert run_check("hsts", yes) == []
    assert run_check("security-headers", yes) == []
    assert "Content-Security-Policy" in run_check("security-headers", no)[0].found
    assert run_check(
        "hsts",
        make_ctx(fixture="good.html", headers={"strict-transport-security": "includeSubDomains"}),
    )


def test_legacy_security_headers():
    legacy = make_ctx(
        fixture="good.html",
        headers={"x-xss-protection": "1; mode=block", "x-frame-options": "DENY"},
    )
    f = run_check("legacy-security-headers", legacy)
    assert len(f) == 2 and all(x.severity is Severity.INFO for x in f)
    assert run_check("legacy-security-headers", make_ctx(fixture="good.html")) == []


def test_https_redirect_site_check():
    def run(value):
        site = SiteInfo.for_url(ORIGIN)
        site.http_redirects_to_https = value
        return run_check("https-redirect", site_ctx([make_ctx(fixture="good.html", site=site)]))

    assert run(True) == [] and run(None) is None
    assert run(False)[0].severity is Severity.WARNING


# ----------------------------------------------------------------------------- ai ---------------


def test_ai_crawler_status():
    rb = RobotsTxt.parse("User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nDisallow: /private/\n")
    assert crawler_status(rb, "GPTBot") == "blocked"
    assert crawler_status(rb, "ClaudeBot").startswith("partially restricted")
    assert crawler_status(None, "GPTBot").startswith("allowed")
    open_rb = RobotsTxt.parse("User-agent: *\nAllow: /\n")
    assert crawler_status(open_rb, "ClaudeBot").startswith("allowed")


def test_ai_site_checks():
    site = SiteInfo.for_url(ORIGIN)
    site.robots = RobotsInfo("u", 200, None, RobotsTxt.parse("User-agent: GPTBot\nDisallow: /\n"))
    site.llms_txt = LlmsTxtInfo(present=False, status=404)
    sc = site_ctx([make_ctx(fixture="good.html", site=site)])
    crawlers = run_check("ai-crawler-rules", sc)
    assert crawlers[0].severity is Severity.INFO
    assert crawlers[0].details["crawlers"]["GPTBot"]["status"] == "blocked"
    llms = run_check("llms-txt", sc)
    assert llms[0].severity is Severity.INFO and "DEBATED" in llms[0].why
    site.robots = RobotsInfo("u", 503, None, None)
    assert run_check("ai-crawler-rules", sc) is None
