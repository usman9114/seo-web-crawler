"""Objects passed to checks."""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlsplit

from seo_audit.models import FetchResult, Finding, PageData
from seo_audit.robots import RobotsInfo
from seo_audit.sitemap import SitemapInfo


@dataclass
class AuditOptions:
    keyword: str | None = None
    crawl: bool = False
    max_pages: int = 25
    max_depth: int = 2
    delay: float = 1.0
    timeout: float = 15.0
    render: bool = False
    psi: bool = False
    psi_key: str | None = None
    check_links: bool = False
    seed_sitemap: bool = False
    chromium_path: str | None = None
    user_agent: str | None = None


@dataclass
class LlmsTxtInfo:
    present: bool = False
    status: int | None = None
    size: int = 0


@dataclass
class SiteInfo:
    """Facts about the whole origin, gathered once."""

    origin: str
    host: str
    robots: RobotsInfo | None = None
    sitemaps: list[SitemapInfo] = field(default_factory=list)
    llms_txt: LlmsTxtInfo = field(default_factory=LlmsTxtInfo)
    http_redirects_to_https: bool | None = None
    psi: dict[str, dict[str, object]] | None = None

    @property
    def sitemap_urls(self) -> set[str]:
        out: set[str] = set()
        for s in self.sitemaps:
            out.update(s.all_urls)
        return out

    @classmethod
    def for_url(cls, url: str) -> SiteInfo:
        parts = urlsplit(url)
        return cls(origin=f"{parts.scheme}://{parts.netloc}", host=parts.netloc.lower())


@dataclass
class PageContext:
    """One fetched, parsed page."""

    url: str
    fetch: FetchResult
    page: PageData | None
    site: SiteInfo
    options: AuditOptions
    rendered: bool = False
    findings: list[Finding] = field(default_factory=list)
    ran: list[str] = field(default_factory=list)

    @property
    def final_url(self) -> str:
        return self.fetch.final_url

    @property
    def is_https(self) -> bool:
        return urlsplit(self.final_url).scheme == "https"

    @property
    def header(self) -> dict[str, str]:
        return self.fetch.headers


@dataclass
class SiteContext:
    """All pages of a crawl, for checks that compare pages with each other."""

    site: SiteInfo
    pages: list[PageContext]
    options: AuditOptions
    status_by_url: dict[str, int | None] = field(default_factory=dict)
