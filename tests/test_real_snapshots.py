"""Saved snapshots of real public pages (fetched 2026-12-02): the checks must behave on real HTML."""

from __future__ import annotations

from conftest import make_ctx, run_check


def test_example_com_snapshot():
    ctx = make_ctx(fixture="example_com.html", url="https://example.com/")
    assert run_check("title-present", ctx) == []
    assert run_check("meta-description-present", ctx)  # example.com really has none
    assert run_check("h1-present", ctx)
    assert run_check("viewport-present", ctx) == []
    assert run_check("lang-present", ctx) == []
    assert run_check("js-shell-detected", ctx) == []  # 25 words of real text is not a JS shell


def test_todomvc_react_is_a_js_shell_until_rendered():
    url = "https://todomvc.com/examples/react/dist/"
    shell = run_check("js-shell-detected", make_ctx(fixture="todomvc_react_shell.html", url=url))
    assert shell and "empty #root container" in shell[0].found
    # once the DOM is rendered (--render) the shell warning no longer applies
    assert (
        run_check(
            "js-shell-detected",
            make_ctx(fixture="todomvc_react_shell.html", url=url, rendered=True),
        )
        is None
    )
