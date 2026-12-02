"""Links: anchor text, crawlable links, internal link structure, broken links."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from seo_audit.checks import finding, page_check, site_check
from seo_audit.context import PageContext, SiteContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC, is_crawlable_href, normalize_url, same_site

WARNING, INFO = Severity.WARNING, Severity.INFO
GENERIC_ANCHORS = {
    "click here", "here", "read more", "more", "learn more", "link", "this", "this link", "this page",
    "page", "article", "details", "continue", "click", "go", "read", "more info", "more information",
}  # fmt: skip
_PUNCT = re.compile(r"[^\w\s]+", re.UNICODE)


def _ok(ctx: PageContext) -> bool:
    return ctx.page is not None and ctx.fetch.status == 200


def anchor_name(a: dict[str, Any]) -> str:
    """Accessible name: text, else aria-label, else image alt."""
    text = (a.get("text") or "").strip()
    if text:
        return text
    if (a.get("aria_label") or "").strip():
        return str(a["aria_label"]).strip()
    return " ".join(x for x in a.get("img_alts", []) if x).strip()


@page_check(
    "link-text-generic", category="links", title="Descriptive link text", source=SRC["links"]
)
def link_text_generic(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    bad = []
    for a in ctx.page.anchors:  # type: ignore[union-attr]
        if not is_crawlable_href(a.get("href")):
            continue
        name = _PUNCT.sub("", anchor_name(a)).strip().casefold()
        if name in GENERIC_ANCHORS:
            bad.append((name, a["href"]))
    if not bad:
        return []
    sev = WARNING if len(bad) >= 3 else INFO
    return [
        finding(
            sev,
            f"{len(bad)} link(s) use generic text such as '{bad[0][0]}'.",
            "Anchor text 'tells people and Google something about the page you're linking to'; generic text wastes that.",
            "Replace with text that describes the destination, e.g. 'pricing plans' instead of 'click here'.",
            SRC["links"],
            examples=[{"text": t, "href": h} for t, h in bad[:5]],
            count=len(bad),
        )
    ]


@page_check("link-empty", category="links", title="Links without text", source=SRC["links"])
def link_empty(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    assert ctx.page is not None
    bad = [
        a["href"]
        for a in ctx.page.anchors
        if is_crawlable_href(a.get("href")) and not anchor_name(a)
    ]
    if not bad:
        return []
    return [
        finding(
            WARNING,
            f"{len(bad)} link(s) have no text, aria-label or image alt.",
            "Links without anchor text give crawlers and screen-reader users nothing to understand the target.",
            "Add visible text, an aria-label, or alt text on the linked image.",
            SRC["links"],
            examples=bad[:5],
            count=len(bad),
        )
    ]


@page_check("link-not-crawlable", category="links", title="Crawlable links", source=SRC["links"])
def link_not_crawlable(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    assert ctx.page is not None
    bad = [
        a["href"]
        for a in ctx.page.anchors
        if (a.get("href") or "").strip().lower().startswith("javascript:")
    ]
    if not bad:
        return []
    return [
        finding(
            INFO,
            f"{len(bad)} link(s) use javascript: URLs instead of real hrefs.",
            "Google can only follow '<a href>' links with resolvable URLs.",
            'Use <a href="/real/url"> and enhance with JavaScript on top.',
            SRC["links"],
            count=len(bad),
        )
    ]


@page_check("internal-links", category="links", title="Internal links on page", source=SRC["links"])
def internal_links(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx) or ctx.page.word_count < 40:  # type: ignore[union-attr]
        return None
    host = ctx.site.host
    internal = [
        a
        for a in ctx.page.anchors  # type: ignore[union-attr]
        if is_crawlable_href(a.get("href"))
        and same_site(normalize_url(a["href"], ctx.final_url), host)
    ]
    if not internal:
        return [
            finding(
                INFO,
                "No internal links found on this page.",
                "Internal links are how crawlers (and people) discover other pages; a page with none is a dead end.",
                "Link to related pages with descriptive anchor text.",
                SRC["links"],
            )
        ]
    return []


@page_check(
    "nofollow-internal", category="links", title="nofollow on internal links", source=SRC["links"]
)
def nofollow_internal(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    host = ctx.site.host
    bad = [
        a["href"]
        for a in ctx.page.anchors  # type: ignore[union-attr]
        if "nofollow" in a.get("rel", [])
        and is_crawlable_href(a.get("href"))
        and same_site(normalize_url(a["href"], ctx.final_url), host)
    ]
    if bad:
        return [
            finding(
                INFO,
                f"{len(bad)} internal link(s) are rel=nofollow.",
                "Google says to use nofollow 'only when you don't trust the source'; on your own pages it just blocks signal flow.",
                "Remove nofollow from internal links unless there is a reason.",
                SRC["links"],
                examples=bad[:5],
            )
        ]
    return []


@site_check("broken-links", category="links", title="Broken links", source=SRC["status"])
def broken_links(sc: SiteContext) -> list[Finding] | None:
    if not sc.status_by_url:
        return None
    broken: list[dict[str, Any]] = []
    for c in sc.pages:
        if c.page is None:
            continue
        seen: set[str] = set()
        for a in c.page.anchors:
            if not is_crawlable_href(a.get("href")):
                continue
            target = normalize_url(a["href"], c.final_url)
            if target in seen or urlsplit(target).scheme not in ("http", "https"):
                continue
            seen.add(target)
            status = sc.status_by_url.get(target)
            if status is not None and status >= 400:
                broken.append({"from": c.final_url, "to": target, "status": status})
    if not broken:
        return []
    return [
        finding(
            WARNING,
            f"{len(broken)} broken link(s), e.g. {broken[0]['to']} (HTTP {broken[0]['status']}) linked from {broken[0]['from']}.",
            "Links to 4xx/5xx pages send users and crawlers to dead ends and waste crawl budget.",
            "Update or remove the links, or 301-redirect the old URLs.",
            SRC["status"],
            links=broken[:50],
            count=len(broken),
        )
    ]
