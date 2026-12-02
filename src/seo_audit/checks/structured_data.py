"""Structured data: JSON-LD parsing and a review against Google's *current* supported types.

Limits (stated in every report): this checks JSON syntax, @context/@type presence and which types
still produce Google rich results. It does NOT replace Google's Rich Results Test, and does not
validate property-level requirements for each feature.
"""

from __future__ import annotations

import json
from typing import Any

from seo_audit.checks import finding, page_check
from seo_audit.context import PageContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC

WARNING, INFO = Severity.WARNING, Severity.INFO

# Types for which Google no longer shows (or has sharply limited) rich results. Valid schema.org
# otherwise: other search engines/tools may still use it. Sources are cited per type.
NO_GOOGLE_RICH_RESULT: dict[str, tuple[str, str]] = {
    "FAQPage": ("FAQ rich results were reduced in Aug 2023 and FAQ is absent from Google's current feature gallery.", SRC["faq_howto"]),
    "HowTo": ("How-To rich results were limited to desktop in Aug 2023 and are absent from the current gallery.", SRC["faq_howto"]),
    "ClaimReview": ("Phased out of Google Search results in the June 2025 simplification.", SRC["sd_2025"]),
    "EstimatedSalary": ("Phased out of Google Search results in the June 2025 simplification.", SRC["sd_2025"]),
    "SpecialAnnouncement": ("Phased out of Google Search results in the June 2025 simplification.", SRC["sd_2025"]),
    "SearchAction": ("The sitelinks search box was removed from Google Search from 21 Nov 2024.", SRC["sitelinks_box"]),
}  # fmt: skip


def jsonld_nodes(data: Any) -> list[dict[str, Any]]:
    """Flatten a JSON-LD document into its node objects (handles lists and @graph)."""
    out: list[dict[str, Any]] = []
    if isinstance(data, list):
        for d in data:
            out += jsonld_nodes(d)
    elif isinstance(data, dict):
        if "@graph" in data:
            out += jsonld_nodes(data["@graph"])
        out.append(data)
        for v in data.values():
            if isinstance(v, (dict, list)):
                out += [n for n in jsonld_nodes(v) if "@type" in n]
    return out


def node_types(node: dict[str, Any]) -> list[str]:
    t = node.get("@type")
    if isinstance(t, str):
        return [t.rsplit("/", 1)[-1]]
    if isinstance(t, list):
        return [str(x).rsplit("/", 1)[-1] for x in t]
    return []


def _parse_blocks(ctx: PageContext) -> tuple[list[Any], list[str]]:
    docs, errors = [], []
    for i, raw in enumerate(ctx.page.jsonld_blocks, 1):  # type: ignore[union-attr]
        try:
            docs.append(json.loads(raw))
        except (json.JSONDecodeError, RecursionError) as exc:
            errors.append(f"block {i}: {str(exc)[:80]}")
    return docs, errors


@page_check(
    "jsonld-valid",
    category="structured-data",
    title="JSON-LD is valid JSON",
    source=SRC["sd_policies"],
)
def jsonld_valid(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200 or not ctx.page.jsonld_blocks:
        return None
    _, errors = _parse_blocks(ctx)
    if errors:
        return [
            finding(
                WARNING,
                f"{len(errors)} JSON-LD block(s) are not valid JSON ({errors[0]}).",
                "Invalid JSON-LD is ignored entirely, so the page loses any rich-result eligibility it was meant to have.",
                "Fix the syntax (commonly a trailing comma or unescaped quote) and re-test in Google's Rich Results Test.",
                SRC["sd_policies"],
                errors=errors,
            )
        ]
    return []


@page_check(
    "jsonld-context-type",
    category="structured-data",
    title="JSON-LD has @context and @type",
    source=SRC["schemaorg"],
)
def jsonld_context_type(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200 or not ctx.page.jsonld_blocks:
        return None
    docs, _ = _parse_blocks(ctx)
    if not docs:
        return None
    problems = []
    for d in docs:
        top = (
            d
            if isinstance(d, dict)
            else (d[0] if isinstance(d, list) and d and isinstance(d[0], dict) else None)
        )
        if top is None:
            problems.append("top-level value is not an object")
            continue
        if "@context" not in top and not (
            isinstance(d, list) and all("@context" in x for x in d if isinstance(x, dict))
        ):
            problems.append("missing @context")
        if "@type" not in top and "@graph" not in top and not isinstance(d, list):
            problems.append("missing @type")
    if problems:
        return [
            finding(
                WARNING,
                f"JSON-LD problem(s): {', '.join(sorted(set(problems)))}.",
                "Without @context (https://schema.org) and @type the data cannot be interpreted.",
                'Add "@context": "https://schema.org" and an "@type".',
                SRC["schemaorg"],
            )
        ]
    return []


@page_check(
    "jsonld-types",
    category="structured-data",
    title="Structured data types vs Google rich results",
    source=SRC["sd_gallery"],
    debated=False,
)
def jsonld_types(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200:
        return None
    docs, _ = _parse_blocks(ctx)
    types: list[str] = []
    for d in docs:
        for n in jsonld_nodes(d):
            types += node_types(n)
    types = sorted(set(types))
    if not types:
        if ctx.page.itemscope_count:
            return [
                finding(
                    INFO,
                    "Microdata found (itemscope) but no JSON-LD.",
                    "Google 'recommends' JSON-LD but supports microdata and RDFa too.",
                    "Optional: migrate to JSON-LD for easier maintenance.",
                    SRC["sd_policies"],
                )
            ]
        return [
            finding(
                INFO,
                "No structured data found.",
                "Not required. Structured data makes a page eligible for rich results for supported types, but Google does not guarantee they show.",
                "Add JSON-LD only for types in Google's gallery that match visible content (e.g. Article, Product, Organization, BreadcrumbList).",
                SRC["sd_gallery"],
            )
        ]
    out: list[Finding] = []
    obsolete = [t for t in types if t in NO_GOOGLE_RICH_RESULT]
    for t in obsolete:
        why, src = NO_GOOGLE_RICH_RESULT[t]
        out.append(
            finding(
                INFO,
                f"{t} markup found.",
                why + " It is still valid schema.org, and other consumers may use it.",
                "Don't add this markup expecting Google rich results; keeping existing markup is harmless.",
                src,
                type=t,
            )
        )
    out.append(
        finding(
            INFO,
            "Structured data types found: " + ", ".join(types) + ".",
            "For information: confirm each type matches visible page content (Google: 'Don't mark up content that is not visible to readers').",
            "Validate eligibility in Google's Rich Results Test; this audit checks syntax only.",
            SRC["sd_policies"],
            types=types,
        )
    )
    return out
