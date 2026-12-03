"""Polite same-domain crawl frontier (breadth-first, depth- and page-limited).

The crawler only decides *which URLs to visit next*; fetching and parsing are done by the audit
runner, so the frontier can be unit-tested with no network.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from seo_audit.models import PageData
from seo_audit.robots import RobotsInfo
from seo_audit.urls import is_crawlable_href, normalize_url, same_site

HARD_MAX_PAGES = 500
_SKIP_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".avif", ".bmp", ".pdf", ".zip", ".gz",
    ".mp3", ".mp4", ".webm", ".mov", ".avi", ".css", ".js", ".json", ".xml", ".rss", ".woff", ".woff2",
    ".ttf", ".eot", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".exe", ".dmg", ".txt",
)  # fmt: skip


def robots_token(user_agent: str) -> str:
    """Product token used to look up robots.txt rules (``seo-audit/2.0 (…)`` -> ``seo-audit``)."""
    return user_agent.split("/")[0].split()[0].strip() or "*"


def extract_links(page: PageData, base_url: str) -> list[str]:
    """Normalised http(s) links from a parsed page, in document order, de-duplicated."""
    base: str = page.base_href or base_url
    seen: dict[str, None] = {}
    for a in page.anchors:
        href = a.get("href")
        if not href or not is_crawlable_href(href):
            continue
        try:
            url = normalize_url(href, normalize_url(base, base_url))
        except ValueError:
            continue
        if urlsplit(url).scheme in ("http", "https"):
            seen.setdefault(url, None)
    return list(seen)


@dataclass
class Frontier:
    """Breadth-first queue with same-site, depth, page-count and robots.txt rules built in."""

    host: str
    robots: RobotsInfo | None
    user_agent: str
    max_pages: int = 25
    max_depth: int = 2
    _queue: deque[tuple[str, int]] = field(default_factory=deque)
    _seen: set[str] = field(default_factory=set)
    scheduled: int = 0
    skipped_robots: list[str] = field(default_factory=list)
    skipped_limit: int = 0

    def __post_init__(self) -> None:
        self.max_pages = max(1, min(self.max_pages, HARD_MAX_PAGES))

    def add(self, url: str, depth: int, *, force: bool = False) -> bool:
        """Queue ``url`` if allowed. ``force`` bypasses robots (the user-supplied start URL only)."""
        url = normalize_url(url)
        if url in self._seen:
            return False
        if depth > self.max_depth or not same_site(url, self.host):
            return False
        if urlsplit(url).path.lower().endswith(_SKIP_EXTENSIONS):
            return False
        if (
            not force
            and self.robots is not None
            and not self.robots.can_fetch(robots_token(self.user_agent), url)
        ):
            self._seen.add(url)
            self.skipped_robots.append(url)
            return False
        if self.scheduled >= self.max_pages:
            self._seen.add(url)
            self.skipped_limit += 1
            return False
        self._seen.add(url)
        self._queue.append((url, depth))
        self.scheduled += 1
        return True

    def add_many(self, urls: list[str], depth: int) -> int:
        return sum(self.add(u, depth) for u in urls)

    def pop(self) -> tuple[str, int] | None:
        return self._queue.popleft() if self._queue else None

    def mark_seen(self, url: str) -> None:
        self._seen.add(normalize_url(url))

    def __len__(self) -> int:
        return len(self._queue)
