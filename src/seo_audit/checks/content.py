"""Content and structure: title, meta description, headings, thin-content signal, duplicates.

What this module deliberately does NOT do (Google's docs say it doesn't matter - see RESEARCH.md A2):
fixed character limits for titles/descriptions, keyword density, stop-word removal, meta keywords,
word-count targets, heading-order enforcement for ranking.
"""

from __future__ import annotations

from collections import defaultdict

from seo_audit.checks import finding, page_check, site_check
from seo_audit.checks.indexability import is_noindex, robots_directives
from seo_audit.context import PageContext, SiteContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC

CRITICAL, WARNING, INFO = Severity.CRITICAL, Severity.WARNING, Severity.INFO
_GENERIC_TITLES = {
    "home",
    "index",
    "untitled",
    "untitled document",
    "new page",
    "welcome",
    "default",
    "page",
    "profile",
}


def _html_ok(ctx: PageContext) -> bool:
    return ctx.page is not None and ctx.fetch.status == 200


@page_check("title-present", category="content", title="Title element", source=SRC["title"])
def title_present(ctx: PageContext) -> list[Finding] | None:
    if not _html_ok(ctx):
        return None
    titles = ctx.page.title_texts  # type: ignore[union-attr]
    if not titles:
        return [
            finding(
                CRITICAL,
                "No <title> element.",
                "The title is the main source of the title link shown in search results; without one Google writes its own.",
                "Add a unique, descriptive <title> in <head>.",
                SRC["title"],
            )
        ]
    out: list[Finding] = []
    first = titles[0]
    if not first:
        out.append(
            finding(
                CRITICAL,
                "The <title> element is empty.",
                "An empty title gives search engines and users nothing to show.",
                "Write a descriptive title for the page.",
                SRC["title"],
            )
        )
    elif first.lower() in _GENERIC_TITLES:
        out.append(
            finding(
                WARNING,
                f"Title is a vague descriptor: '{first}'.",
                "Google advises to 'avoid vague descriptors like \"Home\" for your home page'.",
                "Describe what the page is, e.g. brand + what it offers.",
                SRC["title"],
            )
        )
    if len(titles) > 1:
        out.append(
            finding(
                WARNING,
                f"{len(titles)} <title> elements found.",
                "Only one title is valid; the others may be ignored or confuse title selection.",
                "Keep a single <title> in <head>.",
                SRC["title"],
            )
        )
    return out


@page_check(
    "title-length", category="content", title="Title length (advisory)", source=SRC["title"]
)
def title_length(ctx: PageContext) -> list[Finding] | None:
    if not _html_ok(ctx) or not ctx.page.title_texts or not ctx.page.title_texts[0]:  # type: ignore[union-attr]
        return None
    n = len(ctx.page.title_texts[0])  # type: ignore[union-attr]
    if n > 70:
        return [
            finding(
                INFO,
                f"Title is {n} characters.",
                "There is no length limit, but 'the title link is truncated in Google Search results as needed, typically to fit the device width'. Very long titles may lose their end.",
                "Put the most important words first; trim filler. This is advisory, not a rule.",
                SRC["title"],
                length=n,
            )
        ]
    return []


@page_check(
    "meta-description-present", category="content", title="Meta description", source=SRC["snippet"]
)
def meta_description(ctx: PageContext) -> list[Finding] | None:
    if not _html_ok(ctx):
        return None
    desc = ctx.page.meta("description")  # type: ignore[union-attr]
    if desc is None:
        return [
            finding(
                WARNING,
                "No meta description.",
                "Google 'sometimes' uses the meta description for the snippet when it describes the page better than the page text, so a good one gives you control over the pitch.",
                'Add a unique 1-2 sentence <meta name="description"> summarising the page. There is no length limit.',
                SRC["snippet"],
            )
        ]
    if not desc.strip():
        return [
            finding(
                WARNING,
                "The meta description is empty.",
                "An empty description can never be used for the snippet.",
                "Write a short, unique summary.",
                SRC["snippet"],
            )
        ]
    return []


@page_check("h1-present", category="content", title="H1 heading", source=SRC["title"])
def h1_present(ctx: PageContext) -> list[Finding] | None:
    if not _html_ok(ctx):
        return None
    h1s = [t for lvl, t in ctx.page.headings if lvl == 1]  # type: ignore[union-attr]
    if not h1s and ctx.page.root_ids and ctx.page.word_count < 40 and not ctx.rendered:  # type: ignore[union-attr]
        # Empty JS app shell: the heading probably exists after rendering, so don't claim a defect.
        return [
            finding(
                INFO,
                "No <h1> in the server HTML (empty JavaScript app shell, so it may exist once rendered).",
                "Google renders JavaScript, but a main heading in the initial HTML is more reliable and helps other crawlers and screen readers.",
                "Re-run with --render to check the rendered DOM; consider server-side rendering.",
                SRC["title"],
            )
        ]
    if not h1s:
        return [
            finding(
                WARNING,
                "No <h1> in the HTML.",
                "Google uses 'the main visual title, heading elements, and other large and prominent text' when building title links; a clear main heading helps users and screen readers too.",
                "Add one <h1> that names the page's main topic. (If this is a JavaScript-rendered page, re-run with --render.)",
                SRC["title"],
            )
        ]
    out: list[Finding] = []
    if not any(h1s):
        out.append(
            finding(
                WARNING,
                "The <h1> is empty.",
                "An empty heading gives no information.",
                "Fill in the heading text.",
                SRC["title"],
            )
        )
    return out


@page_check("h1-multiple", category="content", title="Multiple H1 headings", source=SRC["starter"])
def h1_multiple(ctx: PageContext) -> list[Finding] | None:
    if not _html_ok(ctx):
        return None
    n = len([1 for lvl, _ in ctx.page.headings if lvl == 1])  # type: ignore[union-attr]
    if n > 1:
        return [
            finding(
                INFO,
                f"{n} <h1> elements.",
                "Not an error for Google ('There's also no magical, ideal amount of headings'), but 'make it clear which text is the main title'.",
                "Keep one clearly dominant main heading unless the document structure needs more.",
                SRC["starter"],
                count=n,
            )
        ]
    return []


@page_check(
    "heading-order",
    category="content",
    title="Heading outline (accessibility)",
    source=SRC["starter"],
)
def heading_order(ctx: PageContext) -> list[Finding] | None:
    if not _html_ok(ctx) or not ctx.page.headings:  # type: ignore[union-attr]
        return None
    prev = 0
    for lvl, text in ctx.page.headings:  # type: ignore[union-attr]
        if prev and lvl > prev + 1:
            return [
                finding(
                    INFO,
                    f"Heading level jumps from h{prev} to h{lvl} ('{text[:40]}').",
                    "Google says order 'doesn't matter' for Search, but a logical outline is 'fantastic for screen readers'.",
                    "Use consecutive heading levels where practical. Accessibility advice, not an SEO ranking rule.",
                    SRC["starter"],
                )
            ]
        prev = lvl
    return []


@page_check(
    "thin-content-signal", category="content", title="Almost no visible text", source=SRC["starter"]
)
def thin_content(ctx: PageContext) -> list[Finding] | None:
    if not _html_ok(ctx) or (ctx.page.root_ids and ctx.page.word_count < 40 and not ctx.rendered):  # type: ignore[union-attr]
        return None  # JS shell: handled by js-shell-detected
    n = ctx.page.word_count  # type: ignore[union-attr]
    if n < 20:
        return [
            finding(
                INFO,
                f"Only {n} words of visible text.",
                "Not a ranking rule ('there's no magical word count target, minimum or maximum'), but a page with almost no text gives search engines little to understand.",
                "If this page should rank, add useful, original content that answers the visitor's question.",
                SRC["starter"],
                words=n,
            )
        ]
    return []


@page_check(
    "keyword-usage",
    category="content",
    title="Target keyword placement (optional)",
    source=SRC["starter"],
)
def keyword_usage(ctx: PageContext) -> list[Finding] | None:
    kw = (ctx.options.keyword or "").strip().casefold()
    if not kw or not _html_ok(ctx):
        return None
    p = ctx.page
    where = {
        "title": any(kw in t.casefold() for t in p.title_texts),  # type: ignore[union-attr]
        "h1": any(kw in t.casefold() for lvl, t in p.headings if lvl == 1),  # type: ignore[union-attr]
        "meta description": kw in (p.meta("description") or "").casefold(),  # type: ignore[union-attr]
        "body text": kw in p.text.casefold(),  # type: ignore[union-attr]
    }
    missing = [k for k, v in where.items() if not v]
    if missing:
        return [
            finding(
                INFO,
                f"Keyword '{ctx.options.keyword}' not found in: {', '.join(missing)}.",
                "Writing naturally with the words people search for helps users and search engines; Google also warns against stuffing.",
                "Use the phrase where it reads naturally. Never repeat it to hit a count.",
                SRC["starter"],
                where=where,
            )
        ]
    return []


# ---------------------------------------------------------------- site-level -----------------


def _indexable_html(sc: SiteContext) -> list[PageContext]:
    out = []
    for c in sc.pages:
        if c.page is None or c.fetch.status != 200:
            continue
        d = robots_directives(c)
        if is_noindex(d["meta"] | d["header"]):
            continue
        out.append(c)
    return out


@site_check("title-duplicate", category="content", title="Duplicate titles", source=SRC["title"])
def title_duplicate(sc: SiteContext) -> list[Finding] | None:
    pages = _indexable_html(sc)
    if len(pages) < 2:
        return None
    groups: dict[str, list[str]] = defaultdict(list)
    for c in pages:
        t = c.page.title_texts[0].strip().casefold() if c.page.title_texts else ""  # type: ignore[union-attr]
        if t:
            groups[t].append(c.final_url)
    dups = {t: u for t, u in groups.items() if len(u) > 1}
    return (
        [
            finding(
                WARNING,
                f"{len(dups)} title(s) are shared by several pages, e.g. '{next(iter(dups))[:60]}' on {len(next(iter(dups.values())))} pages.",
                "Google notes 'repeated boilerplate text in <title> elements' as a reason it may rewrite titles; unique titles distinguish pages.",
                "Give each indexable page a unique title.",
                SRC["title"],
                groups={k[:80]: v[:10] for k, v in list(dups.items())[:10]},
            )
        ]
        if dups
        else []
    )


@site_check(
    "meta-description-duplicate",
    category="content",
    title="Duplicate meta descriptions",
    source=SRC["snippet"],
)
def description_duplicate(sc: SiteContext) -> list[Finding] | None:
    pages = _indexable_html(sc)
    if len(pages) < 2:
        return None
    groups: dict[str, list[str]] = defaultdict(list)
    for c in pages:
        d = (c.page.meta("description") or "").strip().casefold()  # type: ignore[union-attr]
        if d:
            groups[d].append(c.final_url)
    dups = {k: v for k, v in groups.items() if len(v) > 1}
    return (
        [
            finding(
                INFO,
                f"{len(dups)} meta description(s) are reused across pages.",
                "A good meta description is 'short, unique to one particular page'.",
                "Write page-specific descriptions or drop the duplicates.",
                SRC["starter"],
                groups={k[:80]: v[:10] for k, v in list(dups.items())[:10]},
            )
        ]
        if dups
        else []
    )
