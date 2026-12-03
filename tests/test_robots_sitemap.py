from __future__ import annotations

import gzip

from conftest import FakeFetcher
from seo_audit.robots import RobotsInfo, RobotsTxt, fetch_robots
from seo_audit.sitemap import discover_sitemaps, parse_sitemap

ROBOTS = """
# comment
User-agent: *
Disallow: /private/
Allow: /private/public/
Disallow: /*.pdf$
Crawl-delay: 3

User-agent: GPTBot
Disallow: /

Sitemap: https://example.test/sitemap.xml
"""


def test_longest_match_wins_over_order():
    r = RobotsTxt.parse(ROBOTS)
    assert not r.allowed("seo-audit", "/private/x")
    assert r.allowed("seo-audit", "/private/public/page")  # longer Allow beats shorter Disallow
    assert r.allowed("seo-audit", "/other/")


def test_wildcards_and_end_anchor():
    r = RobotsTxt.parse(ROBOTS)
    assert not r.allowed("x", "/files/a.pdf")
    assert r.allowed("x", "/files/a.pdf?download=1")  # `$` anchors the match
    assert r.allowed("x", "/files/a.pdfx")


def test_specific_group_replaces_star_group():
    r = RobotsTxt.parse(ROBOTS)
    assert not r.allowed("GPTBot", "/anything")
    assert r.allowed("ClaudeBot", "/anything")
    assert r.explicit_group("gptbot") and not r.explicit_group("claudebot")


def test_allow_wins_a_tie_and_empty_disallow_allows_all():
    r = RobotsTxt.parse("User-agent: *\nAllow: /a\nDisallow: /a\n")
    assert r.allowed("x", "/a")
    assert RobotsTxt.parse("User-agent: *\nDisallow:\n").allowed("x", "/anything")


def test_crawl_delay_sitemaps_and_robots_txt_itself_always_allowed():
    r = RobotsTxt.parse(ROBOTS)
    assert r.crawl_delay("seo-audit") == 3
    assert r.sitemaps == ["https://example.test/sitemap.xml"]
    assert RobotsTxt.parse("User-agent: *\nDisallow: /\n").allowed("x", "/robots.txt")


def test_oversize_file_is_truncated_at_500kib():
    big = "User-agent: *\nDisallow: /a\n" + "# pad\n" * 120_000
    r = RobotsTxt.parse(big)
    assert r.oversize


def test_status_code_policy_per_rfc_9309():
    assert RobotsInfo("u", 404, None, None).can_fetch(
        "x", "https://a.test/"
    )  # 4xx: no restrictions
    assert not RobotsInfo("u", 503, None, None).can_fetch(
        "x", "https://a.test/"
    )  # 5xx: assume disallow
    assert not RobotsInfo("u", 429, None, None).can_fetch("x", "https://a.test/")
    assert not RobotsInfo("u", None, "timeout", None).can_fetch("x", "https://a.test/")


def test_fetch_robots_uses_fetcher():
    f = FakeFetcher({"https://a.test/robots.txt": (200, {"content-type": "text/plain"}, ROBOTS)})
    info = fetch_robots(f, "https://a.test")
    assert info.exists and not info.can_fetch("x", "https://a.test/private/")
    assert fetch_robots(FakeFetcher(), "https://a.test").status == 404


URLSET = b"""<?xml version="1.0"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://a.test/1</loc><lastmod>2025-01-01</lastmod></url>
<url><loc>https://a.test/2</loc></url></urlset>"""
INDEX = b"""<?xml version="1.0"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<sitemap><loc>https://a.test/s1.xml</loc></sitemap></sitemapindex>"""


def test_parse_urlset_and_index():
    s = parse_sitemap("u", URLSET)
    assert s.kind == "urlset" and s.urls == ["https://a.test/1", "https://a.test/2"]
    assert parse_sitemap("u", INDEX).kind == "index"


def test_parse_gzip_and_invalid():
    assert parse_sitemap("u", gzip.compress(URLSET)).kind == "urlset"
    bad = parse_sitemap("u", b"<urlset><url>")
    assert bad.kind == "invalid" and bad.error


def test_xml_entity_bombs_rejected():
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>&a;</loc></url></urlset>'
    assert parse_sitemap("u", bomb).kind == "invalid"


def test_bad_lastmod_and_ignored_tags_counted():
    xml = b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://a.test/</loc><lastmod>soon</lastmod><priority>1</priority><changefreq>daily</changefreq></url></urlset>'
    s = parse_sitemap("u", xml)
    assert s.bad_lastmod == 1 and s.ignored_tags == {"priority", "changefreq"}


def test_discover_sitemaps_follows_index_and_defaults_to_sitemap_xml():
    f = FakeFetcher(
        {
            "https://a.test/sitemap.xml": (200, {}, INDEX),
            "https://a.test/s1.xml": (200, {}, URLSET),
        }
    )
    found = discover_sitemaps(f, "https://a.test", [])
    assert found[0].kind == "index" and found[0].all_urls == [
        "https://a.test/1",
        "https://a.test/2",
    ]
    assert discover_sitemaps(FakeFetcher(), "https://a.test", [])[0].kind == "missing"
