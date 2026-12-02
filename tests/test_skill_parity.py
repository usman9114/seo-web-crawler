"""The lean skill script and the full package must agree on every check they share."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import HTML_HEADERS, fixture_html, make_ctx
from seo_audit.audit import _run_page_checks
from seo_audit.checks import load_checks
from test_skill_scripts import audit_page

FIXTURES = [
    "good.html", "bare.html", "problems.html", "spa_shell.html", "hreflang_en.html",
    "example_com.html", "todomvc_react_shell.html",
]  # fmt: skip
# The skill splits some package checks into finer ids, and reports "no JSON-LD" less eagerly when the
# JSON-LD present was invalid (the invalid-JSON finding already says so).
REFERENCE = Path(__file__).resolve().parent.parent / "seo-audit-skill" / "references" / "checks.md"
SKILL_ONLY = {"meta-robots-nofollow", "meta-robots-snippet", "redirect-temporary"}
KNOWN_PACKAGE_ONLY = {("problems.html", "jsonld-types"), ("problems.html", "meta-robots")}


@pytest.mark.parametrize("fixture", FIXTURES)
def test_skill_matches_package(fixture):
    url = "https://example.test/page/"
    ctx = make_ctx(fixture=fixture, url=url)
    page_checks = {k: v for k, v in load_checks().items() if v.scope == "page"}
    _run_page_checks(ctx, page_checks)
    skill = audit_page.Audit(
        {
            "url": url,
            "final_url": url,
            "status": 200,
            "headers": HTML_HEADERS,
            "body": fixture_html(fixture),
            "redirects": [],
        }
    ).run()
    skill_pairs = {(f["id"], f["severity"]) for f in skill}
    # ids the skill implements = those documented in its reference, restricted to page-scope checks
    documented = set(re.findall(r"^### `([a-z0-9-]+)`", REFERENCE.read_text(), re.M))
    implemented = (documented & set(page_checks)) | SKILL_ONLY
    package_pairs = {(f.id, f.severity.value) for f in ctx.findings if f.id in implemented}
    missing = {p for p in package_pairs - skill_pairs if (fixture, p[0]) not in KNOWN_PACKAGE_ONLY}
    extra = {p for p in skill_pairs - package_pairs if p[0] not in SKILL_ONLY}
    assert not missing and not extra, (missing, extra)
