"""Indexability: status codes, redirects, robots.txt, meta robots / X-Robots-Tag, canonical, sitemap."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from seo_audit.checks import finding, page_check, site_check
from seo_audit.context import PageContext, SiteContext
from seo_audit.models import Finding, Severity
from seo_audit.urls import SRC, normalize_url

CRITICAL, WARNING, INFO = Severity.CRITICAL, Severity.WARNING, Severity.INFO
_NOT_FOUND = re.compile(
    r"\b(404|page not found|not found|no longer available|does(?:n't| not) exist)\b", re.I
)


def parse_directives(value: str) -> set[str]:
    """Split a robots directive string into lower-case tokens (``max-snippet:0`` kept whole)."""
    return {t.strip().lower() for t in re.split(r"[,\s]+", value) if t.strip()}


_KNOWN_DIRECTIVES = {
    "all", "noindex", "nofollow", "none", "noarchive", "nosnippet", "notranslate", "noimageindex",
    "unavailable_after", "max-snippet", "max-image-preview", "max-video-preview", "indexifembedded",
}  # fmt: skip


def parse_x_robots_tag(value: str) -> set[str]:
    """Directives from an ``X-Robots-Tag`` value that apply to Google / all bots.

    Handles ``noindex, nofollow``, ``googlebot: noindex`` and ``otherbot: noindex, nofollow``
    (a ``name:`` prefix that is not a known directive switches the target bot).
    """
    target: str | None = None  # None = all bots
    out: set[str] = set()
    for raw in value.split(","):
        tok = raw.strip().lower()
        if ":" in tok:
            head, _, rest = tok.partition(":")
            if head.strip() not in _KNOWN_DIRECTIVES:
                target, tok = head.strip(), rest.strip()
        if tok and target in (None, "googlebot", "robots"):
            out.add(tok.replace(": ", ":"))
    return out


def robots_directives(ctx: PageContext) -> dict[str, set[str]]:
    """Directives from ``<meta name=robots|googlebot>`` and ``X-Robots-Tag`` (bots that matter)."""
    out: dict[str, set[str]] = {"meta": set(), "header": set()}
    if ctx.page:
        for m in ctx.page.metas:
            if m.get("name", "").lower() in ("robots", "googlebot"):
                out["meta"] |= parse_directives(m.get("content", ""))
    out["header"] = parse_x_robots_tag(ctx.header.get("x-robots-tag", ""))
    return out


def is_noindex(directives: set[str]) -> bool:
    return bool({"noindex", "none"} & directives)


@page_check("http-status", category="indexability", title="HTTP status code", source=SRC["status"])
def http_status(ctx: PageContext) -> list[Finding]:
    f = ctx.fetch
    if f.error and f.status is None:
        return [
            finding(
                CRITICAL,
                f"Could not fetch the page: {f.error}.",
                "A page that cannot be fetched cannot be crawled or indexed.",
                "Check DNS, TLS, firewall/WAF rules, and server availability.",
                SRC["status"],
            )
        ]
    s = f.status or 0
    if f.error:
        return [
            finding(
                CRITICAL,
                f"Fetch ended with an error after status {s}: {f.error}.",
                "Redirect problems stop crawlers from reaching content.",
                "Fix the redirect loop/chain so the URL resolves to one final 200 page.",
                SRC["redirects"],
            )
        ]
    if s >= 500:
        return [
            finding(
                CRITICAL,
                f"Server error: HTTP {s}.",
                "5xx and 429 make Google's crawlers slow down; already-indexed URLs are 'preserved in the index, but eventually dropped'.",
                "Fix the server error and make sure the URL returns 200.",
                SRC["status"],
            )
        ]
    if s == 429:
        return [
            finding(
                WARNING,
                "HTTP 429 (too many requests).",
                "Rate limiting makes crawlers back off.",
                "Raise rate limits for known crawlers or retry later.",
                SRC["status"],
            )
        ]
    if s >= 400:
        return [
            finding(
                CRITICAL,
                f"Client error: HTTP {s}.",
                "All 4xx (except 429) tell Google the content doesn't exist, so the URL will not be indexed.",
                "Restore the page, or 301-redirect to the closest equivalent; remove internal links to it.",
                SRC["status"],
            )
        ]
    if 300 <= s < 400:
        return [
            finding(
                WARNING,
                f"HTTP {s} without a usable Location header.",
                "A redirect without a target cannot be followed.",
                "Send a Location header or return 200.",
                SRC["redirects"],
            )
        ]
    return []


@page_check(
    "redirect-chain", category="indexability", title="Redirect chain", source=SRC["redirects"]
)
def redirect_chain(ctx: PageContext) -> list[Finding] | None:
    chain = ctx.fetch.redirects
    if not chain:
        return []
    n = len(chain)
    detail = [{"from": u, "status": s} for u, s in chain] + [
        {"from": ctx.final_url, "status": ctx.fetch.status}
    ]
    out: list[Finding] = []
    if n >= 10:
        out.append(
            finding(
                CRITICAL,
                f"{n} redirect hops before the final URL.",
                "Google's crawlers follow up to 10 hops; beyond that the URL is not reached.",
                "Point links and redirects straight at the final URL.",
                SRC["status"],
                chain=detail,
            )
        )
    elif n >= 2:
        out.append(
            finding(
                WARNING,
                f"Redirect chain of {n} hops: "
                + " -> ".join(u for u, _ in chain)
                + f" -> {ctx.final_url}.",
                "Each hop adds latency and risks signal loss; Google follows at most 10.",
                "Redirect the first URL directly to the final destination in a single hop.",
                SRC["status"],
                chain=detail,
            )
        )
    temp = [(u, s) for u, s in chain if s in (302, 303, 307)]
    if temp:
        out.append(
            finding(
                INFO,
                f"Temporary redirect ({temp[0][1]}) from {temp[0][0]}.",
                "Permanent redirects show the new target in search results; temporary ones may keep the old URL.",
                "Use 301/308 if the move is permanent.",
                SRC["redirects"],
                chain=detail,
            )
        )
    return out


@page_check("soft-404-signal", category="indexability", title="Possible soft 404", source=SRC["js"])
def soft_404(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200:
        return None
    h1 = next((t for lvl, t in ctx.page.headings if lvl == 1), "")
    title = ctx.page.title_texts[0] if ctx.page.title_texts else ""
    if _NOT_FOUND.search(title) or _NOT_FOUND.search(h1):
        return [
            finding(
                WARNING,
                f"Page returns 200 but its title/H1 reads like an error page ('{(title or h1)[:80]}').",
                "Error pages served as 200 are 'soft 404s': they waste crawl budget and can pollute the index.",
                'Return a real 404/410 status; in single-page apps add <meta name="robots" content="noindex"> to error routes.',
                SRC["js"],
            )
        ]
    return []


@page_check(
    "js-shell-detected",
    category="indexability",
    title="Likely JavaScript-rendered page",
    source=SRC["js"],
)
def js_shell(ctx: PageContext) -> list[Finding] | None:
    p = ctx.page
    if p is None or ctx.rendered or ctx.fetch.status != 200:
        return None
    has_script = any(s.get("src") for s in p.scripts)
    if (p.root_ids and p.word_count < 40) or (has_script and p.word_count < 15):
        return [
            finding(
                INFO,
                f"The server HTML has only {p.word_count} words of visible text and loads scripts"
                + (f" (empty #{p.root_ids[0]} container)" if p.root_ids else "")
                + ".",
                "Googlebot renders JavaScript, but many other crawlers (and this audit) see only the server HTML, so the results below describe the empty shell, not the rendered page.",
                "Re-run with --render (Playwright) to audit the rendered DOM; consider server-side rendering or pre-rendering for important pages.",
                SRC["js"],
                words=p.word_count,
            )
        ]
    return []


@page_check(
    "robots-blocks-googlebot",
    category="indexability",
    title="URL allowed by robots.txt",
    source=SRC["robots_txt"],
)
def robots_blocks(ctx: PageContext) -> list[Finding] | None:
    info = ctx.site.robots
    if info is None or info.robots is None or info.server_error:
        return None
    if not info.robots.allowed("googlebot", ctx.final_url):
        rule = info.robots.matching_rule("googlebot", urlsplit(ctx.final_url).path or "/")
        return [
            finding(
                CRITICAL,
                f"robots.txt disallows Googlebot from this URL (rule: {'Allow' if rule and rule.allow else 'Disallow'}: {rule.pattern if rule else '?'}).",
                "Disallowed URLs are not crawled; Google 'may still index URLs that are disallowed in robots.txt without their content'.",
                "Remove or narrow the Disallow rule if the page should be indexed. To keep a page out of the index use noindex on a crawlable page.",
                SRC["robots_txt"],
            )
        ]
    return []


@page_check(
    "meta-robots",
    category="indexability",
    title="Meta robots / X-Robots-Tag",
    source=SRC["robots_meta"],
)
def meta_robots(ctx: PageContext) -> list[Finding] | None:
    if ctx.fetch.status is None:
        return None
    d = robots_directives(ctx)
    allv = d["meta"] | d["header"]
    out: list[Finding] = []
    where = " and ".join(k for k in ("meta", "header") if is_noindex(d[k])) or "directive"
    if is_noindex(allv):
        src = (
            "X-Robots-Tag header"
            if is_noindex(d["header"]) and not is_noindex(d["meta"])
            else "meta robots tag"
        )
        out.append(
            finding(
                WARNING,
                f"Page is set to noindex via {src} ({where}).",
                "noindex removes the page from Google Search results.",
                "Remove the noindex directive if the page should rank; keep it for private/utility pages.",
                SRC["robots_meta"],
                directives=sorted(allv),
            )
        )
    if {"nofollow", "none"} & allv:
        out.append(
            finding(
                INFO,
                "Page-level nofollow: links on this page are not followed.",
                "Linked pages may not be discovered or receive link signals from here.",
                "Remove nofollow unless intended.",
                SRC["robots_meta"],
            )
        )
    snippet = [t for t in allv if t == "nosnippet" or t == "max-snippet:0"]
    if snippet:
        out.append(
            finding(
                INFO,
                f"Snippet restriction present ({snippet[0]}).",
                "This prevents text snippets in Search results, including generative AI features that use snippets.",
                "Remove it if you want text excerpts shown; keep it if intentional.",
                SRC["robots_meta"],
            )
        )
    return out


@page_check(
    "noindex-conflict",
    category="indexability",
    title="Conflicting indexing signals",
    source=SRC["robots_meta"],
)
def noindex_conflict(ctx: PageContext) -> list[Finding] | None:
    if ctx.fetch.status != 200:
        return None
    d = robots_directives(ctx)
    noindex = is_noindex(d["meta"] | d["header"])
    out: list[Finding] = []
    info = ctx.site.robots
    if (
        noindex
        and info
        and info.robots
        and not info.server_error
        and not info.robots.allowed("googlebot", ctx.final_url)
    ):
        out.append(
            finding(
                CRITICAL,
                "The page is noindex AND disallowed in robots.txt.",
                "Google cannot see a noindex on a page it is not allowed to crawl: 'any information about indexing or serving rules will not be found and will therefore be ignored'.",
                "Allow crawling in robots.txt so the noindex can be read, or drop the noindex if blocking is the goal.",
                SRC["robots_meta"],
            )
        )
    if noindex and normalize_url(ctx.final_url) in {
        normalize_url(u) for u in ctx.site.sitemap_urls
    }:
        out.append(
            finding(
                WARNING,
                "A noindex page is listed in the sitemap.",
                "Sitemaps should list URLs you want indexed; mixed signals waste crawl budget.",
                "Remove the URL from the sitemap or remove the noindex.",
                SRC["sitemap"],
            )
        )
    if noindex and ctx.page:
        canon = [lk.get("href", "") for lk in ctx.page.link_rels("canonical")]
        if canon and normalize_url(canon[0], ctx.final_url) != normalize_url(ctx.final_url):
            out.append(
                finding(
                    WARNING,
                    "noindex page also declares a different canonical URL.",
                    "Google advises against using noindex to select a canonical: it 'will completely block the page from Search'.",
                    "Use either a canonical to the preferred URL or noindex, not both.",
                    SRC["canonical"],
                )
            )
    return out


@page_check(
    "canonical-present",
    category="indexability",
    title="Canonical link present",
    source=SRC["canonical"],
)
def canonical_present(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200:
        return None
    if not ctx.page.link_rels("canonical"):
        return [
            finding(
                INFO,
                "No rel=canonical link found.",
                "Without a canonical, Google chooses one itself when URL variants (tracking parameters, http/https, www) show the same content.",
                'Add <link rel="canonical" href="https://…"> pointing to the preferred absolute URL.',
                SRC["canonical"],
            )
        ]
    return []


@page_check(
    "canonical-valid",
    category="indexability",
    title="Canonical link is well-formed",
    source=SRC["canonical"],
)
def canonical_valid(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200:
        return None
    links = ctx.page.link_rels("canonical")
    if not links:
        return None
    out: list[Finding] = []
    hrefs = [lk.get("href", "").strip() for lk in links]
    if len({normalize_url(h, ctx.final_url) for h in hrefs if h}) > 1:
        out.append(
            finding(
                WARNING,
                f"Multiple different canonical URLs: {', '.join(hrefs[:3])}.",
                "Conflicting canonicals are ignored or resolved unpredictably.",
                "Keep exactly one rel=canonical.",
                SRC["canonical"],
            )
        )
    href = hrefs[0]
    if not href:
        out.append(
            finding(
                WARNING,
                "rel=canonical has an empty href.",
                "An empty canonical is ignored.",
                "Set an absolute canonical URL.",
                SRC["canonical"],
            )
        )
    elif not re.match(r"^https?://", href, re.I):
        out.append(
            finding(
                WARNING,
                f"Canonical is not an absolute URL: '{href}'.",
                "Google recommends absolute URLs: 'Use absolute paths rather than relative paths with the rel=\"canonical\" link element'.",
                "Use the full https:// URL.",
                SRC["canonical"],
            )
        )
    return out


@page_check(
    "canonical-target",
    category="indexability",
    title="Canonical points to this page",
    source=SRC["canonical"],
)
def canonical_target(ctx: PageContext) -> list[Finding] | None:
    if ctx.page is None or ctx.fetch.status != 200:
        return None
    links = ctx.page.link_rels("canonical")
    if not links or not links[0].get("href", "").strip():
        return None
    target = normalize_url(links[0]["href"].strip(), ctx.final_url)
    here = normalize_url(ctx.final_url)
    if target == here:
        return []
    if urlsplit(target).netloc != urlsplit(here).netloc:
        return [
            finding(
                INFO,
                f"Canonical points to a different host: {target}.",
                "This page asks Google to index another site's URL instead. Fine for syndicated content, harmful if accidental.",
                "Confirm this is intentional.",
                SRC["canonical"],
            )
        ]
    if ctx.final_url.startswith("https://") and target.startswith("http://"):
        return [
            finding(
                WARNING,
                f"HTTPS page canonicalises to an HTTP URL: {target}.",
                "This points Google at the insecure version.",
                "Use the https:// URL.",
                SRC["canonical"],
            )
        ]
    return [
        finding(
            INFO,
            f"Canonical points to a different URL: {target}.",
            "This page is treated as a duplicate of that URL and may not be indexed itself.",
            "Confirm this is intentional; otherwise set a self-referencing canonical.",
            SRC["canonical"],
        )
    ]


# ---------------------------------------------------------------- site-level -----------------


@site_check("robots-txt", category="indexability", title="robots.txt", source=SRC["robots_txt"])
def robots_txt(sc: SiteContext) -> list[Finding] | None:
    info = sc.site.robots
    if info is None:
        return None
    if info.error and info.status is None:
        return [
            finding(
                WARNING,
                f"robots.txt could not be fetched: {info.error}.",
                "If robots.txt is unreachable, crawlers following RFC 9309 'MUST assume complete disallow'.",
                "Ensure /robots.txt is reachable.",
                SRC["rfc9309"],
            )
        ]
    if info.status is not None and (info.status >= 500 or info.status == 429):
        return [
            finding(
                CRITICAL,
                f"robots.txt returns HTTP {info.status}.",
                "A 5xx/429 robots.txt makes crawlers assume the whole site is disallowed (RFC 9309) and slows Google's crawling.",
                "Fix the error so /robots.txt returns 200 (or 404 if you have none).",
                SRC["robots_txt"],
            )
        ]
    if info.status == 404 or (info.status and 400 <= info.status < 500):
        return [
            finding(
                INFO,
                f"No robots.txt (HTTP {info.status}).",
                "That's allowed: Google treats 4xx as 'no crawl restrictions'. A robots.txt is the standard place to declare your Sitemap: line.",
                "Optional: add /robots.txt with a Sitemap: line.",
                SRC["robots_txt"],
            )
        ]
    out: list[Finding] = []
    rb = info.robots
    if rb and rb.oversize:
        out.append(
            finding(
                WARNING,
                f"robots.txt is {rb.size:,} bytes (over 500 KiB).",
                "Google enforces a 500 KiB limit: 'Content which is after the maximum file size is ignored.'",
                "Consolidate rules.",
                SRC["robots_txt"],
            )
        )
    if rb:
        g = rb.group_for("*")
        if (
            g
            and any((not r.allow) and r.pattern in ("/", "/*") for r in g.rules)
            and not any(r.allow for r in g.rules)
        ):
            out.append(
                finding(
                    CRITICAL,
                    "robots.txt blocks all crawlers (User-agent: * / Disallow: /).",
                    "Nothing on the site can be crawled by compliant bots, including search engines.",
                    "Remove 'Disallow: /' for production sites (common after a staging launch).",
                    SRC["robots_txt"],
                )
            )
    return out


@site_check(
    "sitemap-discovered", category="indexability", title="Sitemap discovery", source=SRC["sitemap"]
)
def sitemap_discovered(sc: SiteContext) -> list[Finding] | None:
    if sc.site.robots is None:
        return None
    found = [s for s in sc.site.sitemaps if s.kind in ("urlset", "index")]
    if found:
        return []
    declared = sc.site.robots.robots.sitemaps if sc.site.robots.robots else []
    return [
        finding(
            INFO,
            "No sitemap found"
            + (
                " (declared in robots.txt but not fetchable by this tool: "
                + "; ".join(
                    f"{m.url} -> {'HTTP ' + str(m.status) if m.status else m.error or 'no response'}"
                    for m in sc.site.sitemaps[:3]
                )
                + "). Some servers answer differently to unknown bots, so check it in a browser."
                if declared
                else " in robots.txt or at /sitemap.xml."
            ),
            "Optional for small, well-linked sites (Google can usually discover linked pages itself), but a sitemap helps discovery on large, new or poorly linked sites.",
            "Publish an XML sitemap and add 'Sitemap: https://…/sitemap.xml' to robots.txt.",
            SRC["sitemap"],
        )
    ]


@site_check(
    "sitemap-valid", category="indexability", title="Sitemap validity", source=SRC["sitemap"]
)
def sitemap_valid(sc: SiteContext) -> list[Finding] | None:
    maps = [s for s in sc.site.sitemaps if s.kind != "missing"]
    if not maps:
        return None
    out: list[Finding] = []
    for s in maps:
        for m in [s, *s.child_infos]:
            if m.kind == "invalid":
                out.append(
                    finding(
                        WARNING,
                        f"Sitemap {m.url} is invalid: {m.error}.",
                        "Google cannot use malformed sitemaps.",
                        "Fix the XML so it validates against the sitemap protocol.",
                        SRC["sitemap"],
                    )
                )
            if m.over_limit:
                out.append(
                    finding(
                        CRITICAL,
                        f"Sitemap {m.url} exceeds Google's limits (50 MB uncompressed or 50,000 URLs).",
                        "Over-limit sitemaps are not fully processed.",
                        "Split into several sitemaps with a sitemap index.",
                        SRC["sitemap"],
                    )
                )
            if m.bad_lastmod:
                out.append(
                    finding(
                        INFO,
                        f"{m.bad_lastmod} <lastmod> value(s) in {m.url} are not W3C datetimes.",
                        "Google uses lastmod only if it's 'consistently and verifiably' accurate.",
                        "Use ISO 8601 dates and only update lastmod on significant changes.",
                        SRC["sitemap"],
                    )
                )
            if m.ignored_tags:
                out.append(
                    finding(
                        INFO,
                        f"{m.url} uses <{'>, <'.join(sorted(m.ignored_tags))}>.",
                        "'Google ignores <priority> and <changefreq> values.' They are harmless but add no value.",
                        "Optional: remove them.",
                        SRC["sitemap"],
                    )
                )
    return out
