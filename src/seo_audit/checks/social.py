"""Social sharing metadata. Affects link previews, not Google rankings (labelled as info)."""

from __future__ import annotations

from seo_audit.checks import finding, page_check
from seo_audit.context import PageContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC

INFO = Severity.INFO


@page_check(
    "og-required", category="social", title="Open Graph required properties", source=SRC["og"]
)
def og_required(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200:
        return None
    missing = [
        p
        for p in ("og:title", "og:type", "og:image", "og:url")
        if not (ctx.page.meta_property(p) or "").strip()
    ]
    if not missing:
        return []
    return [
        finding(
            INFO,
            f"Open Graph tag(s) missing: {', '.join(missing)}.",
            "The Open Graph protocol lists title, type, image and url as the four required properties; link previews on social/chat apps use them. This does not affect Google rankings.",
            'Add the missing <meta property="og:…"> tags.',
            SRC["og"],
            missing=missing,
        )
    ]


@page_check("twitter-card", category="social", title="Twitter/X card tag", source=SRC["og"])
def twitter_card(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200:
        return None
    if (ctx.page.meta("twitter:card") or "").strip():
        return []
    return [
        finding(
            INFO,
            "No twitter:card meta tag.",
            "X/Twitter uses twitter:card to pick the preview format (full requirements UNCONFIRMED: the official docs host was not reachable when this tool was researched). Not a ranking factor.",
            'Add <meta name="twitter:card" content="summary_large_image"> if you care about X previews.',
            SRC["og"],
        )
    ]
