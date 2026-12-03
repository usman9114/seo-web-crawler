"""Mobile and performance hints (HTML-level). Real Core Web Vitals come from the optional PSI step."""

from __future__ import annotations

import re

from seo_audit.checks import finding, page_check, site_check
from seo_audit.context import PageContext, SiteContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC

WARNING, INFO = Severity.WARNING, Severity.INFO

# "Good" targets from web.dev (75th percentile): LCP <= 2.5 s, INP <= 200 ms, CLS <= 0.1.
CWV_GOOD = {"LCP": (2500, "ms"), "INP": (200, "ms"), "CLS": (0.1, "")}


def _ok(ctx: PageContext) -> bool:
    return ctx.page is not None and ctx.fetch.status == 200


def parse_viewport(content: str) -> dict[str, str]:
    return {
        k.strip().lower(): v.strip().lower()
        for k, _, v in (p.partition("=") for p in re.split(r"[,;]", content) if p.strip())
    }


@page_check(
    "viewport-present", category="mobile", title="Viewport meta tag", source=SRC["viewport"]
)
def viewport_present(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    vp = ctx.page.meta("viewport")  # type: ignore[union-attr]
    if vp is None:
        return [
            finding(
                WARNING,
                'No <meta name="viewport">.',
                "Google 'uses the mobile version of a site's content … for indexing and ranking'; without a viewport tag mobile browsers render a zoomed-out desktop layout.",
                'Add <meta name="viewport" content="width=device-width, initial-scale=1">.',
                SRC["mobile_first"],
            )
        ]
    return []


@page_check(
    "viewport-config", category="mobile", title="Viewport configuration", source=SRC["viewport"]
)
def viewport_config(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    vp = ctx.page.meta("viewport")  # type: ignore[union-attr]
    if not vp:
        return None
    cfg = parse_viewport(vp)
    out: list[Finding] = []
    width = cfg.get("width", "")
    if width and width != "device-width" and width.replace(".", "").isdigit():
        out.append(
            finding(
                WARNING,
                f"Viewport uses a fixed width ({width}px) instead of device-width.",
                "A fixed layout width is not responsive: phones scale the page down instead of using the available width.",
                'Use content="width=device-width, initial-scale=1" and responsive CSS.',
                SRC["viewport"],
                viewport=vp,
            )
        )
    max_scale = cfg.get("maximum-scale", "")
    if cfg.get("user-scalable") in ("no", "0") or (
        max_scale.replace(".", "").isdigit() and float(max_scale) < 2
    ):
        out.append(
            finding(
                INFO,
                "Viewport restricts pinch-zoom (user-scalable=no or low maximum-scale).",
                "Blocking zoom harms low-vision users (accessibility); many browsers ignore it.",
                "Remove user-scalable=no / maximum-scale.",
                SRC["viewport"],
                viewport=vp,
            )
        )
    return out


@page_check(
    "render-blocking-scripts",
    category="performance",
    title="Render-blocking script heuristic",
    source=SRC["lcp"],
)
def render_blocking(ctx: PageContext) -> list[Finding] | None:
    if not _ok(ctx):
        return None
    blocking = [
        s["src"]
        for s in ctx.page.scripts  # type: ignore[union-attr]
        if s["src"] and s["in_head"] and not s["async"] and not s["defer"] and s["type"] != "module"
    ]
    if len(blocking) >= 3:
        return [
            finding(
                INFO,
                f"{len(blocking)} synchronous <script src> tags in <head>.",
                "Synchronous scripts in the head block HTML parsing and delay rendering. (Heuristic from the HTML only; confirm with a lab tool.)",
                "Add defer/async where scripts don't need to run before first paint.",
                SRC["lcp"],
                examples=blocking[:5],
            )
        ]
    return []


@site_check(
    "core-web-vitals",
    category="performance",
    title="Core Web Vitals (field data, optional)",
    source=SRC["vitals"],
)
def core_web_vitals(sc: SiteContext) -> list[Finding] | None:
    psi = sc.site.psi
    if not psi:
        return None
    out: list[Finding] = []
    for name, data in psi.items():
        cat = str(data.get("category", "")).upper()
        val = data.get("percentile")
        if cat in ("", "NONE"):
            continue
        good, unit = CWV_GOOD.get(name, (None, ""))
        if cat != "FAST":
            out.append(
                finding(
                    WARNING,
                    f"{name} is '{cat}' in field data (p75 ≈ {val}{unit}; good ≤ {good}{unit}).",
                    "Core Web Vitals 'are used by our ranking systems' but 'there is no single signal'; slow loading, delayed interactions and layout shifts also hurt users.",
                    {
                        "LCP": "Optimise the LCP element (preload/fetchpriority, no lazy-load, faster server).",
                        "INP": "Reduce long JavaScript tasks and event-handler work.",
                        "CLS": "Reserve space for images/ads/embeds; avoid late-injected content.",
                    }.get(name, "See web.dev/vitals."),
                    SRC["vitals"],
                    metric=name,
                    percentile=val,
                    category=cat,
                )
            )
    return out
