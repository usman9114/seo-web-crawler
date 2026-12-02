"""The audit runner: gathers site facts, fetches pages, runs checks, scores the result."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import urlsplit

from seo_audit import __version__
from seo_audit.checks import CheckSpec, load_checks
from seo_audit.context import AuditOptions, LlmsTxtInfo, PageContext, SiteContext, SiteInfo
from seo_audit.crawler import Frontier, extract_links, robots_token
from seo_audit.fetcher import DEFAULT_USER_AGENT, Fetcher, HttpxFetcher, RateLimiter
from seo_audit.models import FetchResult, Finding, Severity
from seo_audit.parser import parse_html
from seo_audit.psi import fetch_psi
from seo_audit.render import RenderUnavailable, render_page
from seo_audit.robots import fetch_robots
from seo_audit.score import Score, compute_score
from seo_audit.sitemap import discover_sitemaps
from seo_audit.urls import is_crawlable_href, normalize_url, same_site

log = logging.getLogger("seo_audit")

LINK_CHECK_LIMIT = 200
MAX_CRAWL_DELAY = 30.0


@dataclass
class AuditResult:
    url: str
    options: AuditOptions
    site: SiteInfo
    pages: list[PageContext]
    findings: list[Finding]
    checks: dict[str, CheckSpec]
    evaluated: dict[str, int]
    score: Score
    notes: list[str] = field(default_factory=list)
    started: str = ""
    finished: str = ""
    user_agent: str = DEFAULT_USER_AGENT

    @property
    def start_page_failed(self) -> bool:
        p = self.pages[0] if self.pages else None
        return p is None or p.fetch.status is None

    def counts(self) -> dict[str, int]:
        out = {s.value: 0 for s in Severity}
        for f in self.findings:
            out[f.severity.value] += 1
        return out

    def to_dict(self) -> dict[str, object]:
        site = self.site
        return {
            "schema_version": 1,
            "tool": {"name": "seo-audit", "version": __version__},
            "url": self.url,
            "started": self.started,
            "finished": self.finished,
            "options": {
                "crawl": self.options.crawl,
                "max_pages": self.options.max_pages,
                "max_depth": self.options.max_depth,
                "delay": self.options.delay,
                "render": self.options.render,
                "psi": self.options.psi,
                "check_links": self.options.check_links,
                "keyword": self.options.keyword,
                "user_agent": self.user_agent,
            },
            "score": self.score.to_dict(),
            "counts": self.counts(),
            "notes": self.notes,
            "site": {
                "origin": site.origin,
                "robots_txt": {
                    "status": site.robots.status if site.robots else None,
                    "error": site.robots.error if site.robots else None,
                },
                "sitemaps": [
                    {"url": s.url, "kind": s.kind, "urls": len(s.all_urls)} for s in site.sitemaps
                ],
                "llms_txt": site.llms_txt.present,
                "http_redirects_to_https": site.http_redirects_to_https,
                "core_web_vitals": site.psi,
            },
            "pages": [
                {
                    "url": p.url,
                    "final_url": p.final_url,
                    "status": p.fetch.status,
                    "redirects": [{"url": u, "status": s} for u, s in p.fetch.redirects],
                    "fetch_seconds": round(p.fetch.elapsed, 2),
                    "rendered": p.rendered,
                    "words": p.page.word_count if p.page else None,
                    "error": p.fetch.error,
                }
                for p in self.pages
            ],
            "checks": [
                {
                    "id": c.id,
                    "category": c.category,
                    "title": c.title,
                    "scope": c.scope,
                    "source": c.source,
                    "debated": c.debated,
                    "applied_to": self.evaluated.get(c.id, 0),
                }
                for c in self.checks.values()
            ],
            "findings": [
                f.to_dict()
                for f in sorted(self.findings, key=lambda f: (f.severity.rank, f.id, f.url))
            ],
        }


# ------------------------------------------------------------------------------ helpers ------


def _normalise_start(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    if urlsplit(url).scheme not in ("http", "https") or not urlsplit(url).hostname:
        raise ValueError(f"not a valid http(s) URL: {url!r}")
    return normalize_url(url)


def build_page_context(
    fetch: FetchResult, site: SiteInfo, options: AuditOptions, *, rendered: bool = False
) -> PageContext:
    page = parse_html(fetch.text) if fetch.body and fetch.is_html else None
    return PageContext(
        url=fetch.url, fetch=fetch, page=page, site=site, options=options, rendered=rendered
    )


def _run_page_checks(ctx: PageContext, checks: dict[str, CheckSpec]) -> None:
    for spec in checks.values():
        if spec.scope != "page":
            continue
        try:
            result = spec.func(ctx)
        except Exception as exc:
            log.warning("check %s crashed on %s", spec.id, ctx.url, exc_info=True)
            ctx.findings.append(_error_finding(spec, exc, ctx.final_url))
            continue
        if result is None:
            continue
        ctx.ran.append(spec.id)
        for f in result:
            _stamp(f, spec, ctx.final_url)
            ctx.findings.append(f)


def _stamp(f: Finding, spec: CheckSpec, url: str) -> None:
    f.id, f.category, f.debated = spec.id, spec.category, spec.debated or f.debated
    f.url = f.url or (url if spec.scope == "page" else "")
    f.source = f.source or spec.source


def _error_finding(spec: CheckSpec, exc: Exception, url: str) -> Finding:
    return Finding(
        severity=Severity.INFO,
        id="check-error",
        category="tool",
        url=url,
        source="",
        found=f"Check '{spec.id}' failed internally ({type(exc).__name__}: {exc}).",
        why="This is a bug in the audit tool, not a problem with your site; the check was skipped.",
        fix="Please report it with the URL that triggered it.",
    )


def _gather_site(fetcher: Fetcher, start: str, options: AuditOptions) -> SiteInfo:
    site = SiteInfo.for_url(start)
    site.robots = fetch_robots(fetcher, site.origin)
    declared = site.robots.robots.sitemaps if site.robots.robots else []
    site.sitemaps = discover_sitemaps(fetcher, site.origin, declared)
    res = fetcher.get(f"{site.origin}/llms.txt", max_bytes=256 * 1024)
    # A 200 that serves HTML is almost always a soft-404 / SPA fallback, not a real llms.txt.
    site.llms_txt = LlmsTxtInfo(
        present=res.status == 200 and bool(res.body) and res.content_type != "text/html",
        status=res.status,
        size=len(res.body),
    )
    parts = urlsplit(start)
    if parts.scheme == "https":
        probe = fetcher.get(f"http://{parts.netloc}/", max_bytes=64 * 1024)
        if probe.status is not None and not probe.error:
            site.http_redirects_to_https = urlsplit(probe.final_url).scheme == "https"
    return site


def _fetch_page(
    fetcher: Fetcher, url: str, site: SiteInfo, options: AuditOptions, notes: list[str]
) -> PageContext:
    fetch = fetcher.get(url)
    if options.render and fetch.status == 200 and fetch.is_html:
        try:
            rendered = render_page(
                fetch.final_url,
                user_agent=fetcher.user_agent,
                timeout=max(options.timeout, 30.0),
                chromium_path=options.chromium_path,
            )
        except RenderUnavailable as exc:
            if not any("rendering" in n for n in notes):
                notes.append(f"JS rendering skipped: {exc}")
        else:
            fetch.body = rendered.html.encode("utf-8")
            fetch.headers = {**fetch.headers, "content-type": "text/html; charset=utf-8"}
            return build_page_context(fetch, site, options, rendered=True)
    return build_page_context(fetch, site, options)


def _check_links(
    fetcher: Fetcher, pages: list[PageContext], site: SiteInfo, notes: list[str]
) -> dict[str, int | None]:
    token = robots_token(fetcher.user_agent)
    targets: dict[str, None] = {}
    for p in pages:
        if p.page is None:
            continue
        for a in p.page.anchors:
            if is_crawlable_href(a.get("href")):
                t = normalize_url(a["href"], p.final_url)
                if urlsplit(t).scheme in ("http", "https"):
                    targets.setdefault(t, None)
    crawled = {normalize_url(p.final_url) for p in pages} | {normalize_url(p.url) for p in pages}
    todo = [t for t in targets if t not in crawled]
    if len(todo) > LINK_CHECK_LIMIT:
        notes.append(
            f"Link check limited to the first {LINK_CHECK_LIMIT} of {len(todo)} distinct links."
        )
        todo = todo[:LINK_CHECK_LIMIT]
    status: dict[str, int | None] = {normalize_url(p.final_url): p.fetch.status for p in pages}
    for t in todo:
        if (
            same_site(t, site.host)
            and site.robots is not None
            and not site.robots.can_fetch(token, t)
        ):
            continue
        res = fetcher.get(t, method="HEAD", max_bytes=4096)
        if res.status in (405, 501) or (
            res.status is not None and res.status >= 400 and not res.error and res.status != 404
        ):
            res = fetcher.get(t, max_bytes=4096)  # some servers mishandle HEAD
        status[t] = res.status
    return status


# --------------------------------------------------------------------------------- main ------


def run_audit(
    url: str,
    options: AuditOptions | None = None,
    *,
    fetcher: Fetcher | None = None,
    psi_fetcher: Fetcher | None = None,
) -> AuditResult:
    """Audit ``url`` (one page, or a small same-domain crawl when ``options.crawl``)."""
    options = options or AuditOptions()
    start = _normalise_start(url)
    started = datetime.now(UTC).isoformat(timespec="seconds")
    checks = dict(load_checks())
    owns_fetcher = fetcher is None
    ua = options.user_agent or DEFAULT_USER_AGENT
    if fetcher is None:
        fetcher = HttpxFetcher(
            user_agent=ua, timeout=options.timeout, rate_limiter=RateLimiter(options.delay)
        )
    notes: list[str] = []
    try:
        site = _gather_site(fetcher, start, options)
        _apply_crawl_delay(fetcher, site, notes)
        pages = _collect_pages(fetcher, start, site, options, notes)
        status_by_url = _check_links(fetcher, pages, site, notes) if options.check_links else {}
    finally:
        if owns_fetcher and hasattr(fetcher, "close"):
            fetcher.close()

    if options.psi:
        pf = psi_fetcher or HttpxFetcher(user_agent=ua, timeout=60.0)
        metrics, err = fetch_psi(pf, start, options.psi_key)
        site.psi = metrics
        if err:
            notes.append(f"Core Web Vitals not included: {err}.")
        if psi_fetcher is None and hasattr(pf, "close"):
            pf.close()

    for p in pages:
        _run_page_checks(p, checks)
    sc = SiteContext(site=site, pages=pages, options=options, status_by_url=status_by_url)
    site_findings: list[Finding] = []
    evaluated: dict[str, int] = {}
    for spec in checks.values():
        if spec.scope == "page":
            evaluated[spec.id] = sum(spec.id in p.ran for p in pages)
            continue
        try:
            result = spec.func(sc)
        except Exception as exc:
            log.warning("site check %s crashed", spec.id, exc_info=True)
            site_findings.append(_error_finding(spec, exc, ""))
            continue
        if result is None:
            continue
        evaluated[spec.id] = 1
        for f in result:
            _stamp(f, spec, "")
            site_findings.append(f)

    findings = [f for p in pages for f in p.findings] + site_findings
    scopes = {c.id: c.scope for c in checks.values()}
    score = compute_score(findings, scopes, evaluated, {c.id for c in checks.values() if c.debated})
    return AuditResult(
        url=start,
        options=options,
        site=site,
        pages=pages,
        findings=findings,
        checks=checks,
        evaluated=evaluated,
        score=score,
        notes=notes,
        started=started,
        finished=datetime.now(UTC).isoformat(timespec="seconds"),
        user_agent=ua,
    )


def _apply_crawl_delay(fetcher: Fetcher, site: SiteInfo, notes: list[str]) -> None:
    """Honour ``Crawl-delay`` (not used by Google, but polite for other bots) up to a sane cap."""
    robots = site.robots.robots if site.robots else None
    rate = getattr(fetcher, "rate", None)
    if robots is None or rate is None:
        return
    delay = robots.crawl_delay(robots_token(fetcher.user_agent))
    if delay and delay > rate.min_interval:
        rate.min_interval = min(delay, MAX_CRAWL_DELAY)
        notes.append(f"Honouring robots.txt Crawl-delay: {rate.min_interval:g}s between requests.")


def _collect_pages(
    fetcher: Fetcher, start: str, site: SiteInfo, options: AuditOptions, notes: list[str]
) -> list[PageContext]:
    if not options.crawl:
        return [_fetch_page(fetcher, start, site, options, notes)]
    frontier = Frontier(
        site.host, site.robots, fetcher.user_agent, options.max_pages, options.max_depth
    )
    frontier.add(start, 0, force=True)  # the URL the user asked for is always audited
    pages: list[PageContext] = []
    seeded = False
    while (item := frontier.pop()) is not None:
        url, depth = item
        ctx = _fetch_page(fetcher, url, site, options, notes)
        pages.append(ctx)
        frontier.mark_seen(ctx.final_url)
        if ctx.page is not None and ctx.fetch.status == 200:
            frontier.add_many(extract_links(ctx.page, ctx.final_url), depth + 1)
        if options.seed_sitemap and not seeded:
            seeded = True
            frontier.add_many(sorted(site.sitemap_urls), 1)
    if frontier.skipped_robots:
        notes.append(
            f"{len(frontier.skipped_robots)} URL(s) skipped because robots.txt disallows them."
        )
    if frontier.skipped_limit:
        notes.append(
            f"Crawl stopped at the --max-pages limit ({frontier.max_pages}); {frontier.skipped_limit} more URL(s) were not visited."
        )
    return pages
