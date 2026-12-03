from __future__ import annotations

from conftest import ORIGIN, make_ctx, run_check, site_ctx
from seo_audit.context import AuditOptions
from seo_audit.models import Severity


def test_good_page_passes_content_checks():
    ctx = make_ctx(fixture="good.html")
    for cid in (
        "title-present",
        "title-length",
        "meta-description-present",
        "h1-present",
        "h1-multiple",
        "heading-order",
        "thin-content-signal",
    ):
        assert run_check(cid, ctx) == [], cid


def test_title_missing_is_critical():
    f = run_check("title-present", make_ctx(fixture="bare.html"))
    assert [x.severity for x in f] == [Severity.CRITICAL]


def test_generic_and_duplicate_titles_warn():
    f = run_check("title-present", make_ctx(fixture="problems.html"))
    assert {x.severity for x in f} == {Severity.WARNING}
    assert len(f) == 2  # vague "Home" + two <title> elements


def test_title_length_is_advisory_only():
    long_title = "x" * 120
    f = run_check(
        "title-length",
        make_ctx(f"<html><head><title>{long_title}</title></head><body>b</body></html>"),
    )
    assert f[0].severity is Severity.INFO
    assert run_check("title-length", make_ctx("<title>" + "y" * 60 + "</title>")) == []


def test_meta_description_missing_and_empty():
    assert (
        run_check("meta-description-present", make_ctx(fixture="bare.html"))[0].severity
        is Severity.WARNING
    )
    assert (
        run_check("meta-description-present", make_ctx(fixture="problems.html"))[0].severity
        is Severity.WARNING
    )


def test_h1_checks():
    assert run_check("h1-present", make_ctx(fixture="bare.html"))
    assert run_check("h1-multiple", make_ctx(fixture="problems.html"))[0].severity is Severity.INFO
    assert (
        run_check("heading-order", make_ctx(fixture="problems.html"))[0].severity is Severity.INFO
    )


def test_thin_content_and_js_shell_are_distinct():
    assert run_check("thin-content-signal", make_ctx(fixture="bare.html"))
    assert run_check("thin-content-signal", make_ctx(fixture="spa_shell.html")) is None


def test_checks_not_applicable_on_non_200():
    ctx = make_ctx(fixture="good.html", status=404)
    assert run_check("title-present", ctx) is None


def test_keyword_usage_only_with_keyword():
    ctx = make_ctx(fixture="good.html")
    assert run_check("keyword-usage", ctx) is None
    kw = make_ctx(fixture="good.html", options=AuditOptions(keyword="coffee"))
    assert run_check("keyword-usage", kw) == []
    miss = make_ctx(fixture="good.html", options=AuditOptions(keyword="submarine"))
    assert run_check("keyword-usage", miss)[0].severity is Severity.INFO


def test_duplicate_titles_across_pages():
    a = make_ctx("<title>Same</title><h1>a</h1>", url=f"{ORIGIN}/a/")
    b = make_ctx("<title>Same</title><h1>b</h1>", url=f"{ORIGIN}/b/")
    c = make_ctx("<title>Different</title>", url=f"{ORIGIN}/c/")
    assert run_check("title-duplicate", site_ctx([a, b, c]))
    assert run_check("title-duplicate", site_ctx([a, c])) == []
    assert not run_check(
        "meta-description-duplicate", site_ctx([a, b])
    )  # none declared -> nothing to compare


def test_duplicate_meta_descriptions():
    d = '<meta name="description" content="identical text">'
    a = make_ctx(d, url=f"{ORIGIN}/a/")
    b = make_ctx(d, url=f"{ORIGIN}/b/")
    assert run_check("meta-description-duplicate", site_ctx([a, b]))


def test_missing_h1_in_empty_js_shell_is_info_not_warning():
    shell = run_check("h1-present", make_ctx(fixture="spa_shell.html"))
    assert shell[0].severity is Severity.INFO and "may exist once rendered" in shell[0].found
    rendered = make_ctx(fixture="spa_shell.html", rendered=True)
    assert run_check("h1-present", rendered)[0].severity is Severity.WARNING
