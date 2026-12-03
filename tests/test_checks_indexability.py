from __future__ import annotations

from conftest import ORIGIN, make_ctx, run_check, site_ctx
from seo_audit.checks.indexability import is_noindex, parse_directives, parse_x_robots_tag
from seo_audit.context import SiteInfo
from seo_audit.models import Severity
from seo_audit.robots import RobotsInfo, RobotsTxt
from seo_audit.sitemap import SitemapInfo, parse_sitemap


def _site(robots_text: str | None = None, status: int = 200) -> SiteInfo:
    site = SiteInfo.for_url(ORIGIN)
    robots = RobotsTxt.parse(robots_text) if robots_text is not None else None
    site.robots = RobotsInfo(f"{ORIGIN}/robots.txt", status, None, robots)
    return site


def test_parse_directives():
    assert parse_directives("NoIndex, Follow max-snippet:0") == {
        "noindex",
        "follow",
        "max-snippet:0",
    }
    assert is_noindex({"none"}) and not is_noindex({"nofollow"})


def test_x_robots_tag_targets():
    assert "noindex" in parse_x_robots_tag("noindex, nofollow")
    assert "noindex" in parse_x_robots_tag("googlebot: noindex")
    assert "noindex" not in parse_x_robots_tag("bingbot: noindex")
    assert "noindex" not in parse_x_robots_tag("otherbot: noindex, nofollow")


def test_http_status_levels():
    assert run_check("http-status", make_ctx(fixture="good.html")) == []
    assert (
        run_check("http-status", make_ctx(fixture="good.html", status=404))[0].severity
        is Severity.CRITICAL
    )
    assert (
        run_check("http-status", make_ctx(fixture="good.html", status=503))[0].severity
        is Severity.CRITICAL
    )
    f = run_check("http-status", make_ctx(None, status=None, error="timed out"))
    assert f[0].severity is Severity.CRITICAL and "timed out" in f[0].found


def test_redirect_chain():
    assert run_check("redirect-chain", make_ctx(fixture="good.html")) == []
    one = make_ctx(fixture="good.html", redirects=[(f"{ORIGIN}/old/", 301)])
    assert all(f.severity is not Severity.CRITICAL for f in run_check("redirect-chain", one))
    long = make_ctx(fixture="good.html", redirects=[(f"{ORIGIN}/{i}/", 301) for i in range(10)])
    assert run_check("redirect-chain", long)[0].severity is Severity.CRITICAL


def test_soft_404_signal():
    soft = make_ctx("<title>Page not found</title><h1>404</h1><p>Sorry.</p>")
    assert run_check("soft-404-signal", soft)
    assert run_check("soft-404-signal", make_ctx(fixture="good.html")) == []


def test_js_shell_detection():
    assert run_check("js-shell-detected", make_ctx(fixture="spa_shell.html"))
    assert run_check("js-shell-detected", make_ctx(fixture="spa_shell.html", rendered=True)) is None
    assert run_check("js-shell-detected", make_ctx(fixture="good.html")) == []


def test_robots_blocks_googlebot():
    blocked = make_ctx(fixture="good.html", site=_site("User-agent: *\nDisallow: /page/"))
    assert run_check("robots-blocks-googlebot", blocked)[0].severity is Severity.CRITICAL
    ok = make_ctx(fixture="good.html", site=_site("User-agent: *\nDisallow: /private/"))
    assert run_check("robots-blocks-googlebot", ok) == []
    assert (
        run_check("robots-blocks-googlebot", make_ctx(fixture="good.html", site=_site(None, 404)))
        is None
    )


def test_meta_robots_noindex_and_header():
    html = '<meta name="robots" content="noindex"><title>t</title>'
    # noindex may be intentional, so it is a warning, not critical
    assert run_check("meta-robots", make_ctx(html))[0].severity is Severity.WARNING
    hdr = make_ctx("<title>t</title>", headers={"x-robots-tag": "noindex"})
    assert run_check("meta-robots", hdr)[0].severity is Severity.WARNING
    assert run_check("meta-robots", make_ctx(fixture="good.html")) == []


def test_noindex_conflict_with_robots_block():
    ctx = make_ctx(
        '<meta name="robots" content="noindex">',
        site=_site("User-agent: *\nDisallow: /page/"),
    )
    assert run_check("noindex-conflict", ctx)


def test_canonical_checks():
    assert run_check("canonical-present", make_ctx(fixture="good.html")) == []
    assert (
        run_check("canonical-present", make_ctx(fixture="bare.html"))[0].severity is Severity.INFO
    )
    multi = run_check("canonical-valid", make_ctx(fixture="problems.html"))
    assert multi and multi[0].severity in (Severity.WARNING, Severity.CRITICAL)
    assert run_check("canonical-valid", make_ctx(fixture="good.html")) == []
    other = make_ctx(
        fixture="good.html", url=f"{ORIGIN}/coffee/?utm=1", final_url=f"{ORIGIN}/coffee/?utm=1"
    )
    assert run_check("canonical-target", other)[0].severity is Severity.INFO
    same = make_ctx(fixture="good.html", url=f"{ORIGIN}/coffee/")
    assert run_check("canonical-target", same) == []


def test_robots_txt_site_check():
    def run(info: RobotsInfo):
        s = SiteInfo.for_url(ORIGIN)
        s.robots = info
        return run_check("robots-txt", site_ctx([make_ctx(fixture="good.html", site=s)]))

    assert run(RobotsInfo("u", 500, None, None))[0].severity is Severity.CRITICAL
    assert run(RobotsInfo("u", 404, None, None))[0].severity is Severity.INFO
    assert run(RobotsInfo("u", None, "boom", None))[0].severity is Severity.WARNING
    block = RobotsInfo("u", 200, None, RobotsTxt.parse("User-agent: *\nDisallow: /"))
    assert run(block)[0].severity is Severity.CRITICAL
    fine = RobotsInfo("u", 200, None, RobotsTxt.parse("User-agent: *\nDisallow: /private/"))
    assert run(fine) == []


def test_sitemap_checks():
    site = _site("User-agent: *\nAllow: /")
    ctx = make_ctx(fixture="good.html", site=site)
    assert run_check("sitemap-discovered", site_ctx([ctx]))[0].severity is Severity.INFO
    xml = b'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.test/a/</loc><lastmod>yesterday</lastmod><priority>0.9</priority></url></urlset>'
    site.sitemaps = [parse_sitemap(f"{ORIGIN}/sitemap.xml", xml)]
    assert run_check("sitemap-discovered", site_ctx([ctx])) == []
    msgs = run_check("sitemap-valid", site_ctx([ctx]))
    assert {f.severity for f in msgs} == {Severity.INFO}  # bad lastmod + ignored priority
    site.sitemaps = [SitemapInfo(url="u", kind="invalid", error="bad xml")]
    assert run_check("sitemap-valid", site_ctx([ctx]))[0].severity is Severity.WARNING
