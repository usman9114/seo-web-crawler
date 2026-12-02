"""Images: alt text, dimensions, lazy-loading of the likely LCP image, modern formats."""

from __future__ import annotations

import re
from typing import Any

from seo_audit.checks import finding, page_check
from seo_audit.context import PageContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC

WARNING, INFO = Severity.WARNING, Severity.INFO
_MODERN = re.compile(r"\.(webp|avif|svg)(\?|#|$)", re.I)
_LEGACY = re.compile(r"\.(jpe?g|png|gif)(\?|#|$)", re.I)


def _imgs(ctx: PageContext) -> list[dict[str, Any]] | None:
    if ctx.page is None or ctx.fetch.status != 200:
        return None
    return [i for i in ctx.page.images if not i["in_noscript"] and not i["src"].startswith("data:")]


@page_check(
    "img-alt-missing", category="images", title="Image alt attributes", source=SRC["starter"]
)
def img_alt_missing(ctx: PageContext) -> list[Finding] | None:
    imgs = _imgs(ctx)
    if imgs is None:
        return None
    # alt="" is VALID for decorative images; only a missing attribute is flagged.
    bad = [i["src"] or "(no src)" for i in imgs if i["alt"] is None]
    if not bad:
        return []
    return [
        finding(
            WARNING,
            f"{len(bad)} of {len(imgs)} image(s) have no alt attribute.",
            "Google: 'Add descriptive alt text to the image'. Without the attribute, screen readers may read the file name and search engines lose context.",
            'Add a short descriptive alt to meaningful images; use alt="" for purely decorative ones.',
            SRC["images"],
            examples=bad[:5],
            count=len(bad),
            total=len(imgs),
        )
    ]


@page_check(
    "img-dimensions", category="images", title="Image width/height attributes", source=SRC["lazy"]
)
def img_dimensions(ctx: PageContext) -> list[Finding] | None:
    imgs = _imgs(ctx)
    if imgs is None:
        return None
    bad = [i["src"] for i in imgs if not (i["width"] and i["height"])]
    if bad and len(bad) >= 3:
        return [
            finding(
                INFO,
                f"{len(bad)} image(s) lack width and height attributes.",
                "web.dev: 'we recommend adding width and height attributes to all <img> tags' to reserve space and avoid layout shift (CLS).",
                "Add intrinsic width/height (CSS can still scale them).",
                SRC["lazy"],
                examples=bad[:5],
                count=len(bad),
            )
        ]
    return []


@page_check(
    "img-lazy-first", category="images", title="Lazy-loading of the first image", source=SRC["lcp"]
)
def img_lazy_first(ctx: PageContext) -> list[Finding] | None:
    imgs = _imgs(ctx)
    if imgs is None or not imgs:
        return None
    first = imgs[0]
    if first["loading"] == "lazy" and first["fetchpriority"] != "low":
        return [
            finding(
                WARNING,
                f'The first image on the page is loading="lazy" ({first["src"][:80]}).',
                "web.dev: 'Never lazy-load your LCP image, as that will always lead to unnecessary resource load delay.' (Heuristic: the first image is often the hero/LCP element.)",
                'Remove loading="lazy" from above-the-fold images; optionally add fetchpriority="high" to the LCP image only.',
                SRC["lcp"],
            )
        ]
    return []


@page_check(
    "img-fetchpriority", category="images", title="fetchpriority overuse", source=SRC["lcp"]
)
def img_fetchpriority(ctx: PageContext) -> list[Finding] | None:
    imgs = _imgs(ctx)
    if imgs is None:
        return None
    n = sum(1 for i in imgs if i["fetchpriority"] == "high")
    if n > 2:
        return [
            finding(
                INFO,
                f'{n} images have fetchpriority="high".',
                "web.dev: 'setting a high priority on more than one or two images makes priority setting unhelpful in reducing LCP'.",
                'Keep fetchpriority="high" on the single LCP image.',
                SRC["lcp"],
                count=n,
            )
        ]
    return []


@page_check("img-modern-format", category="images", title="Image formats", source=SRC["images"])
def img_modern_format(ctx: PageContext) -> list[Finding] | None:
    imgs = _imgs(ctx)
    if imgs is None:
        return None
    legacy = [i for i in imgs if _LEGACY.search(i["src"]) and not i["in_picture"]]
    modern = [i for i in imgs if _MODERN.search(i["src"]) or i["in_picture"]]
    if len(legacy) >= 3 and not modern:
        return [
            finding(
                INFO,
                f"All {len(legacy)} images use JPEG/PNG/GIF; none use WebP or AVIF.",
                "Modern formats are usually smaller at the same quality, which helps load time. (File size is not measured by this audit.)",
                "Consider serving WebP/AVIF via <picture> or your image CDN.",
                SRC["images"],
                count=len(legacy),
            )
        ]
    return []
