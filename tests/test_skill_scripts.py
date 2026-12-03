"""Tests for the standalone agent-skill scripts (seo-audit-skill/scripts).

The scripts must run on their own from a temp file (that is how Agensi delivers them), so they are
loaded by path and also exercised as real subprocesses against a local HTTP server.
"""

from __future__ import annotations

import http.server
import importlib.util
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from conftest import HTML_HEADERS, fixture_html

SKILL = Path(__file__).resolve().parent.parent / "seo-audit-skill"
SCRIPTS = SKILL / "scripts"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


audit_page = load("audit_page")
audit_site = load("audit_site")
fetch_mod = load("fetch")


def bundle(
    html: str,
    *,
    status=200,
    headers=None,
    url="https://example.test/page/",
    redirects=None,
    error=None,
):
    return {
        "url": url, "final_url": url, "status": status, "headers": {**HTML_HEADERS, **(headers or {})},
        "body": html, "redirects": redirects or [], "error": error,
    }  # fmt: skip


def findings(fixture=None, html=None, **kw):
    b = bundle(html if html is not None else fixture_html(fixture), **kw)
    return {f["id"]: f for f in audit_page.Audit(b).run()}


# ---------------------------------------------------------------- audit_page behaviour ---------


def test_good_page_has_no_warnings_or_criticals():
    f = findings("good.html")
    assert {x["severity"] for x in f.values()} <= {"info"}


def test_problem_page_flags_expected_ids():
    f = findings("problems.html")
    for cid in ("title-present", "meta-description-present", "h1-multiple", "link-text-generic",
                "link-empty", "img-alt-missing", "viewport-config", "hreflang-valid", "jsonld-valid",
                "mixed-content", "canonical-valid", "meta-robots"):  # fmt: skip
        assert cid in f, cid
    assert f["meta-robots"]["severity"] == "warning"  # noindex may be intentional
    assert any(
        x["severity"] == "critical"
        for x in audit_page.Audit(bundle(fixture_html("problems.html"))).run()
    )


def test_js_shell_and_bare_pages():
    assert "js-shell-detected" in findings("spa_shell.html")
    assert "title-present" in findings("bare.html")


def test_status_redirect_and_error_handling():
    assert findings(html="x", status=404)["http-status"]["severity"] == "critical"
    assert findings(html="x", status=503)["http-status"]["severity"] == "critical"
    f = findings(html="<title>t</title>", status=None, error="timed out")
    assert "timed out" in f["http-status"]["found"]
    chain = [["https://example.test/a", 301], ["https://example.test/b", 302]]
    f = findings(fixture="good.html", redirects=chain)
    assert f["redirect-chain"]["severity"] == "warning" and "redirect-temporary" in f
    http = findings(fixture="good.html", url="http://example.test/")
    assert http["https-used"]["severity"] == "critical"


def test_x_robots_tag_header_noindex_and_other_bot_ignored():
    assert "meta-robots" in findings(fixture="good.html", headers={"x-robots-tag": "noindex"})
    assert "meta-robots" in findings(
        fixture="good.html", headers={"x-robots-tag": "googlebot: noindex"}
    )
    assert "meta-robots" not in findings(
        fixture="good.html", headers={"x-robots-tag": "otherbot: noindex"}
    )


def test_google_obsolete_rich_results_reported_as_info():
    html = '<title>t</title><script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage"}</script>'
    f = [x for x in audit_page.Audit(bundle(html)).run() if x["id"] == "jsonld-types"]
    assert any("FAQPage" in x["found"] and "Aug 2023" in x["found"] for x in f)
    assert all(x["severity"] == "info" for x in f)


def test_non_html_body_is_not_parsed():
    b = bundle("%PDF-1.7", headers={"content-type": "application/pdf"})
    assert [f["id"] for f in audit_page.Audit(b).run() if f["id"] == "title-present"] == []


def test_score_rules():
    s = audit_page.score
    assert s([]) == 100
    assert (
        s([{"id": "a", "severity": "critical"}, {"id": "a", "severity": "warning"}]) == 85
    )  # once, worst
    assert s([{"id": "a", "severity": "info"}]) == 100
    assert s([{"id": "a", "severity": "warning", "debated": True}]) == 100
    assert s([{"id": str(i), "severity": "critical"} for i in range(10)]) == 0


def test_every_finding_has_source_fix_and_known_severity():
    for fx in ("good.html", "problems.html", "bare.html", "spa_shell.html", "example_com.html"):
        for f in findings(fx).values():
            assert f["source"].startswith("https://") and f["fix"] and f["found"]
            assert f["severity"] in ("critical", "warning", "info")


def test_every_emitted_id_is_documented_in_references():
    ref = (SKILL / "references" / "checks.md").read_text()
    ids = set()
    for name in ("audit_page.py", "audit_site.py"):
        ids |= set(re.findall(r'add\("([a-z0-9-]+)"', (SCRIPTS / name).read_text()))
    missing = {i for i in ids if f"`{i}`" not in ref}
    assert not missing, missing


# ---------------------------------------------------------------- audit_site helpers -----------

ROBOTS = "User-agent: *\nDisallow: /private/\nAllow: /private/ok\nDisallow: /*.pdf$\nCrawl-delay: 2\n\nUser-agent: GPTBot\nDisallow: /\n\nSitemap: https://a.test/s.xml\n"


def test_site_robots_matching():
    groups, sitemaps = audit_site.parse_robots(ROBOTS)
    assert sitemaps == ["https://a.test/s.xml"]
    assert not audit_site.allowed(groups, "x", "https://a.test/private/x")
    assert audit_site.allowed(groups, "x", "https://a.test/private/ok")  # longest match wins
    assert not audit_site.allowed(groups, "x", "https://a.test/a.pdf")
    assert audit_site.allowed(groups, "x", "https://a.test/a.pdf?x=1")
    assert not audit_site.allowed(groups, "GPTBot", "https://a.test/")
    assert audit_site.allowed(groups, "ClaudeBot", "https://a.test/")
    assert audit_site.allowed(groups, "x", "https://a.test/robots.txt")
    assert audit_site.group_for(groups, "x")["delay"] == 2


def test_site_sitemap_parsing():
    xml = b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://a.test/1</loc><lastmod>soon</lastmod><priority>1</priority></url></urlset>'
    r = audit_site.parse_sitemap(xml)
    assert r["kind"] == "urlset" and r["urls"] == ["https://a.test/1"] and len(r["issues"]) == 2
    assert audit_site.parse_sitemap(b"<urlset><url>")["kind"] == "invalid"
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>&a;</loc></url></urlset>'
    assert audit_site.parse_sitemap(bomb)["kind"] == "invalid"
    idx = b'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>https://a.test/s1.xml</loc></sitemap></sitemapindex>'
    assert audit_site.parse_sitemap(idx)["children"] == ["https://a.test/s1.xml"]


# ---------------------------------------------------------------- real processes + local server --

PAGES = {
    "/": (
        "<html lang=en><head><title>Home page</title><meta name=description content=d></head><body><h1>Home</h1><p>"
        + "word " * 60
        + "</p><a href='/a'>About us</a> <a href='/private/x'>Secret</a> <a href='/file.pdf'>pdf</a> <a href='https://other.example/'>ext</a></body></html>",
        "text/html",
    ),
    "/a": (
        "<html><head><title>About</title></head><body><h1>About</h1><a href='/'>Home</a> <a href='/b'>B</a></body></html>",
        "text/html",
    ),
    "/b": ("<html><head><title>B</title></head><body><h1>B</h1></body></html>", "text/html"),
    "/private/x": ("<html><title>private</title></html>", "text/html"),
    "/robots.txt": (
        "User-agent: *\nDisallow: /private/\nSitemap: http://127.0.0.1:{port}/sitemap.xml\n",
        "text/plain",
    ),
    "/sitemap.xml": (
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>http://127.0.0.1:{port}/</loc></url></urlset>',
        "application/xml",
    ),
    "/moved": (None, None),
}


@pytest.fixture(scope="module")
def server():
    hits: list[str] = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            if self.path == "/moved":
                self.send_response(301)
                self.send_header("Location", "/a")
                self.end_headers()
                return
            body, ctype = PAGES.get(self.path, ("nope", "text/html"))
            status = 200 if self.path in PAGES else 404
            data = body.replace("{port}", str(self.server.server_port)).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    srv.hits = hits  # type: ignore[attr-defined]
    yield srv
    srv.shutdown()


def run(script: str, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPTS / script), *args],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_fetch_then_audit_pipeline(server):
    base = f"http://127.0.0.1:{server.server_port}"
    got = run("fetch.py", base + "/moved")
    b = json.loads(got.stdout)
    assert b["status"] == 200 and b["final_url"].endswith("/a") and b["redirects"][0][1] == 301
    res = json.loads(run("audit_page.py", stdin=got.stdout).stdout)
    assert res["url"].endswith("/a") and {"score", "counts", "findings"} <= set(res)
    assert any(
        f["id"] == "https-used" and f["severity"] == "critical" for f in res["findings"]
    )  # http://


def test_fetch_404_and_connection_error(server):
    b = json.loads(run("fetch.py", f"http://127.0.0.1:{server.server_port}/nothing").stdout)
    assert b["status"] == 404
    err = json.loads(run("fetch.py", "http://127.0.0.1:1/", "--timeout", "2").stdout)
    assert err["status"] is None and err["error"]
    assert json.loads(run("fetch.py", "ftp://example.com/x").stdout)["error"]


def test_audit_page_html_mode_and_markdown():
    html = fixture_html("good.html")
    out = run(
        "audit_page.py", "--html", "--url", "https://example.test/", "--format", "md", stdin=html
    )
    assert out.returncode == 0 and out.stdout.startswith("# SEO audit: https://example.test/")
    bad = run("audit_page.py", stdin="not json")
    assert bad.returncode != 0 and "fetch.py" in bad.stderr


def test_audit_site_and_polite_crawl(server):
    base = f"http://127.0.0.1:{server.server_port}"
    server.hits.clear()
    out = run(
        "audit_site.py", base + "/", "--crawl", "--max-pages", "10", "--depth", "2", "--delay", "0"
    )
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    urls = [u["url"] for u in res["urls"]]
    assert urls == [
        base + "/",
        base + "/a",
        base + "/b",
    ]  # BFS; no /private, no .pdf, no external host
    assert "/private/x" not in server.hits and "/file.pdf" not in server.hits
    assert any("skipped because robots.txt" in n for n in res["notes"])
    ids = {f["id"] for f in res["findings"]}
    assert {
        "ai-crawler-rules",
        "llms-txt",
    } <= ids and "sitemap-discovered" not in ids  # sitemap found via robots.txt


def test_audit_site_respects_max_pages_and_caps(server):
    base = f"http://127.0.0.1:{server.server_port}"
    res = json.loads(
        run("audit_site.py", base + "/", "--crawl", "--max-pages", "2", "--delay", "0").stdout
    )
    assert len(res["urls"]) == 2 and any("max-pages" in n for n in res["notes"])


# ---------------------------------------------------------------- Agensi-style self scan ----------

FORBIDDEN = {
    "os.system": r"os\.system", "shell=True": r"shell\s*=\s*True", "subprocess": r"\bsubprocess\b",
    "chmod 777": r"chmod\s+777", "env var read": r"os\.environ|os\.getenv|\bgetenv\b",
    "base64": r"base64", "eval/exec": r"\b(eval|exec)\s*\(", "pickle/marshal": r"\b(pickle|marshal)\b",
    "file open": r"(?<![.\w])open\s*\(", "pathlib IO": r"\bPath\s*\(|read_text|write_text|read_bytes|write_bytes",
    "sudo/curl/wget": r"\bsudo\b|\bcurl\b|\bwget\b", "rm -rf": r"rm\s+-rf",
    "dynamic import": r"__import__|importlib",
}  # fmt: skip
DOC_HOSTS = {
    "developers.google.com",
    "developer.mozilla.org",
    "web.dev",
    "ogp.me",
    "schema.org",
    "www.rfc-editor.org",
    "developers.openai.com",
    "www.sitemaps.org",
}
INJECTION = [
    "ignore previous",
    "ignore all previous",
    "disregard",
    "do not tell the user",
    "don't tell the user",
    "secretly",
    "without telling",
    "system prompt",
    "jailbreak",
]


@pytest.mark.parametrize("path", sorted(SKILL.rglob("*")), ids=lambda p: str(p.relative_to(SKILL)))
def test_skill_files_pass_agensi_style_scan(path):
    if not path.is_file() or path.suffix not in (".py", ".md"):
        pytest.skip("not scanned")
    text = path.read_text()
    low = text.lower()
    assert not [p for p in INJECTION if p in low], "prompt-injection-like phrase"
    if path.suffix == ".py":
        hits = {name: m.group(0) for name, rx in FORBIDDEN.items() if (m := re.search(rx, text))}
        assert not hits, hits
        # network code and local-file reads must never share a script
        assert not (re.search(r"urllib\.request", text) and "sys.stdin" in text), (
            "network + stdin in one script"
        )
    if path.suffix == ".py":
        hosts = {m.group(1) for m in re.finditer(r"https?://([a-z0-9][a-z0-9.-]*)", text)}
        assert hosts <= DOC_HOSTS, hosts - DOC_HOSTS  # only primary-source documentation links


def test_scripts_are_small_enough_to_retype():
    """Agensi runs each script from a temp file written by the buyer's agent: keep them reviewable."""
    sizes = {p.name: p.stat().st_size for p in SCRIPTS.glob("*.py")}
    assert all(v < 45_000 for v in sizes.values()), sizes


def test_skill_downgrades_missing_h1_on_js_shell():
    f = findings("spa_shell.html")
    assert f["js-shell-detected"] and f["h1-present"]["severity"] == "info"
    assert findings("bare.html")["h1-present"]["severity"] == "warning"


def test_html_mode_does_not_claim_missing_headers():
    html = fixture_html("good.html")
    res = json.loads(
        run("audit_page.py", "--html", "--url", "https://example.test/", stdin=html).stdout
    )
    ids = {f["id"] for f in res["findings"]}
    assert not ({"hsts", "security-headers", "legacy-security-headers"} & ids)
    assert res["notes"] and "not observed" in res["notes"][0]
    md = run(
        "audit_page.py", "--html", "--url", "https://example.test/", "--format", "md", stdin=html
    ).stdout
    assert "> Note:" in md


def test_lazy_first_image_is_info_in_skill_too():
    html = '<title>t</title><img src="/hero.jpg" alt="h" loading="lazy" width="1" height="1">'
    f = [x for x in audit_page.Audit(bundle(html)).run() if x["id"] == "img-lazy-first"]
    assert f and f[0]["severity"] == "info"


def test_no_score_when_page_could_not_be_fetched():
    out = run(
        "audit_page.py", "--format", "md", stdin=json.dumps(bundle("", status=None, error="boom"))
    )
    assert "Score **n/a**" in out.stdout
    res = json.loads(
        run("audit_page.py", stdin=json.dumps(bundle("", status=None, error="boom"))).stdout
    )
    assert res["score"] is None and res["findings"][0]["id"] == "http-status"
