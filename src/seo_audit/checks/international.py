"""International: lang attribute and hreflang."""

from __future__ import annotations

import re

from seo_audit.checks import finding, page_check, site_check
from seo_audit.context import PageContext, SiteContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC, normalize_url

WARNING, INFO = Severity.WARNING, Severity.INFO
_LANG = re.compile(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$")
# Google supports ISO 639-1 (2-letter language) + optional ISO 3166-1 alpha-2 region only.
_HREFLANG = re.compile(r"^[a-z]{2}(-[a-z]{2})?$", re.I)
_REGION_MISTAKES = {"uk": "GB", "eu": "(no single country; use a language code)"}


def _ok(ctx: PageContext) -> bool:
    return ctx.page is not None and ctx.fetch.status == 200


def hreflang_alternates(ctx: PageContext) -> list[tuple[str, str]]:
    if ctx.page is None:
        return []
    return [
        (lk.get("hreflang", "").strip(), lk.get("href", "").strip())
        for lk in ctx.page.link_rels("alternate")
        if lk.get("hreflang")
    ]


@page_check(
    "lang-present", category="international", title="html lang attribute", source=SRC["lang"]
)
def lang_present(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    lang = ctx.page.html_lang  # type: ignore[union-attr]
    if lang is None or not lang.strip():
        return [
            finding(
                INFO,
                "<html> has no lang attribute.",
                "MDN: 'It is recommended to always specify an appropriate value for this attribute, especially due to accessibility concerns.' Google does NOT use it to detect page language ('we use algorithms to determine the language').",
                'Add e.g. <html lang="en">. An accessibility/browser-behaviour fix, not a Google ranking factor.',
                SRC["lang"],
            )
        ]
    if not _LANG.match(lang.strip()):
        return [
            finding(
                WARNING,
                f'lang="{lang}" is not a valid language tag.',
                "Assistive technology and browsers rely on valid BCP 47 tags.",
                "Use a tag such as en, en-GB, de.",
                SRC["lang"],
            )
        ]
    return []


@page_check(
    "hreflang-valid", category="international", title="hreflang values", source=SRC["hreflang"]
)
def hreflang_valid(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    alts = hreflang_alternates(ctx)
    if not alts:
        return None
    out: list[Finding] = []
    bad = []
    for code, _href in alts:
        if code.lower() == "x-default":
            continue
        if not _HREFLANG.match(code):
            bad.append(
                f"{code} (Google supports ISO 639-1 language + optional ISO 3166-1 alpha-2 region)"
            )
        elif "-" in code and code.split("-")[1].lower() in _REGION_MISTAKES:
            bad.append(f"{code} (region should be {_REGION_MISTAKES[code.split('-')[1].lower()]})")
    if bad:
        out.append(
            finding(
                WARNING,
                f"Invalid hreflang value(s): {'; '.join(bad[:4])}.",
                "Codes outside ISO 639-1 / ISO 3166-1 alpha-2 (e.g. es-419) 'aren't supported'; specifying the region alone is not valid.",
                "Use values like en, en-GB, pt-BR, plus x-default.",
                SRC["hreflang"],
                invalid=bad,
            )
        )
    rel = [h for _, h in alts if h and not re.match(r"^https?://", h, re.I)]
    if rel:
        out.append(
            finding(
                WARNING,
                f"{len(rel)} hreflang URL(s) are not absolute.",
                "The hreflang link must be a 'fully-qualified URL'.",
                "Use full https:// URLs.",
                SRC["hreflang"],
            )
        )
    return out


@page_check(
    "hreflang-self-reference",
    category="international",
    title="hreflang includes this page",
    source=SRC["hreflang"],
)
def hreflang_self(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    alts = hreflang_alternates(ctx)
    if not alts:
        return None
    here = normalize_url(ctx.final_url)
    if any(normalize_url(h, ctx.final_url) == here for _, h in alts if h):
        return []
    return [
        finding(
            WARNING,
            "hreflang annotations do not include this page itself.",
            "Each page in a language set should list all variants including itself.",
            "Add a self-referencing hreflang link.",
            SRC["hreflang"],
        )
    ]


@page_check(
    "hreflang-x-default",
    category="international",
    title="hreflang x-default",
    source=SRC["hreflang"],
)
def hreflang_x_default(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    alts = hreflang_alternates(ctx)
    if not alts:
        return None
    if any(c.lower() == "x-default" for c, _ in alts):
        return []
    return [
        finding(
            INFO,
            "No x-default hreflang.",
            "Google suggests 'a fallback page for unmatched languages, especially on language/country selectors'.",
            'Consider adding hreflang="x-default".',
            SRC["hreflang"],
        )
    ]


@site_check(
    "hreflang-reciprocal",
    category="international",
    title="hreflang return links",
    source=SRC["hreflang"],
)
def hreflang_reciprocal(sc: SiteContext) -> list[Finding] | None:
    by_url = {
        normalize_url(c.final_url): c
        for c in sc.pages
        if c.page is not None and c.fetch.status == 200
    }
    problems: list[dict[str, str]] = []
    checked = 0
    for c in by_url.values():
        for _, href in hreflang_alternates(c):
            target = by_url.get(normalize_url(href, c.final_url))
            if target is None or target is c:
                continue
            checked += 1
            back = {normalize_url(h, target.final_url) for _, h in hreflang_alternates(target)}
            if normalize_url(c.final_url) not in back:
                problems.append({"page": c.final_url, "alternate": target.final_url})
    if not checked:
        return None
    if problems:
        return [
            finding(
                WARNING,
                f"{len(problems)} hreflang annotation(s) have no return link, e.g. {problems[0]['page']} -> {problems[0]['alternate']}.",
                "'If page X links to page Y, page Y must link back to page X. If this is not the case … those annotations may be ignored.'",
                "Make every alternate page list the page that points to it.",
                SRC["hreflang"],
                missing=problems[:20],
            )
        ]
    return []
