"""sitemap.xml discovery and validation.

Limits from Google's sitemap guide (RESEARCH.md A1): 50 MB uncompressed / 50,000 URLs per file;
``<priority>`` and ``<changefreq>`` are ignored by Google; ``<lastmod>`` only helps if accurate.
"""

from __future__ import annotations

import gzip
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime

from seo_audit.fetcher import Fetcher

MAX_URLS = 50_000
MAX_BYTES = 50 * 1024 * 1024
MAX_CHILDREN = 10
_NS = re.compile(r"^\{[^}]+\}")
_W3C_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2}(T[\d:.]+(Z|[+-]\d{2}:\d{2})?)?)?)?$")


@dataclass
class SitemapInfo:
    url: str
    status: int | None = None
    error: str | None = None
    kind: str = "missing"  # urlset | index | invalid | missing
    urls: list[str] = field(default_factory=list)
    children: list[str] = field(default_factory=list)
    bad_lastmod: int = 0
    ignored_tags: set[str] = field(default_factory=set)
    over_limit: bool = False
    size: int = 0
    child_infos: list[SitemapInfo] = field(default_factory=list)

    @property
    def all_urls(self) -> list[str]:
        out = list(self.urls)
        for c in self.child_infos:
            out += c.all_urls
        return out


def _local(tag: str) -> str:
    return _NS.sub("", tag)


def parse_sitemap(url: str, data: bytes, status: int | None = 200) -> SitemapInfo:
    info = SitemapInfo(url=url, status=status, size=len(data))
    if data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)[: MAX_BYTES + 1]
        except (OSError, EOFError) as exc:
            info.kind, info.error = "invalid", f"bad gzip: {exc}"
            return info
    info.size = len(data)
    if len(data) > MAX_BYTES:
        info.over_limit = True
    head = data[:4096].lower()
    if b"<!doctype" in head or b"<!entity" in data[:65536].lower():
        info.kind, info.error = "invalid", "DOCTYPE/ENTITY declarations are not allowed in sitemaps"
        return info
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        info.kind, info.error = "invalid", f"XML parse error: {exc}"
        return info
    name = _local(root.tag)
    if name == "sitemapindex":
        info.kind = "index"
        for sm in root:
            for el in sm:
                if _local(el.tag) == "loc" and el.text:
                    info.children.append(el.text.strip())
        return info
    if name != "urlset":
        info.kind, info.error = "invalid", f"unexpected root element <{name}>"
        return info
    info.kind = "urlset"
    for u in root:
        for el in u:
            tag = _local(el.tag)
            if tag == "loc" and el.text:
                info.urls.append(el.text.strip())
            elif tag == "lastmod" and (not el.text or not _W3C_DATE.match(el.text.strip())):
                info.bad_lastmod += 1
            elif tag in ("priority", "changefreq"):
                info.ignored_tags.add(tag)
    if len(info.urls) > MAX_URLS:
        info.over_limit = True
    return info


def fetch_sitemap(fetcher: Fetcher, url: str, *, depth: int = 0) -> SitemapInfo:
    res = fetcher.get(url, max_bytes=MAX_BYTES + 1)
    if res.error or res.status is None:
        return SitemapInfo(url=url, error=res.error or "no response", kind="missing")
    if res.status != 200:
        return SitemapInfo(url=url, status=res.status, kind="missing")
    info = parse_sitemap(url, res.body, res.status)
    if res.truncated:
        info.over_limit = True
    if info.kind == "index" and depth == 0:
        for child in info.children[:MAX_CHILDREN]:
            info.child_infos.append(fetch_sitemap(fetcher, child, depth=1))
    return info


def discover_sitemaps(fetcher: Fetcher, origin: str, declared: list[str]) -> list[SitemapInfo]:
    """Fetch sitemaps declared in robots.txt, else try the conventional ``/sitemap.xml``."""
    candidates = declared or [f"{origin}/sitemap.xml"]
    return [fetch_sitemap(fetcher, u) for u in candidates[:MAX_CHILDREN]]


def parse_w3c_date(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
