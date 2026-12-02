"""Shared data types: findings, severities, fetch results and parsed pages."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class Severity(StrEnum):
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"

    @property
    def rank(self) -> int:
        return {"critical": 0, "warning": 1, "info": 2}[self.value]


@dataclass
class Finding:
    """One result from one check.

    ``id``, ``category`` and ``url`` are filled in by the runner from the check's registration,
    so a check only has to say *what it found, why it matters, how to fix it and the source*.
    """

    severity: Severity
    found: str
    why: str
    fix: str
    source: str
    id: str = ""
    category: str = ""
    url: str = ""
    debated: bool = False
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d


@dataclass
class FetchResult:
    """The outcome of fetching one URL (never raises; failures are in ``error``)."""

    url: str
    final_url: str
    status: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""
    redirects: list[tuple[str, int]] = field(default_factory=list)
    elapsed: float = 0.0
    error: str | None = None
    truncated: bool = False

    @property
    def content_type(self) -> str:
        return self.headers.get("content-type", "").split(";")[0].strip().lower()

    @property
    def ok(self) -> bool:
        return self.error is None and self.status is not None and 200 <= self.status < 300

    @property
    def is_html(self) -> bool:
        return self.content_type in ("text/html", "application/xhtml+xml", "")

    @property
    def text(self) -> str:
        from seo_audit.parser import decode_body

        return decode_body(self.body, self.headers.get("content-type", ""))


@dataclass
class PageData:
    """Everything the checks need from one HTML document (produced by ``parser.parse_html``)."""

    html_lang: str | None = None
    title_texts: list[str] = field(default_factory=list)
    metas: list[dict[str, str]] = field(default_factory=list)
    links: list[dict[str, str]] = field(default_factory=list)
    headings: list[tuple[int, str]] = field(default_factory=list)
    images: list[dict[str, Any]] = field(default_factory=list)
    anchors: list[dict[str, Any]] = field(default_factory=list)
    scripts: list[dict[str, Any]] = field(default_factory=list)
    jsonld_blocks: list[str] = field(default_factory=list)
    http_resources: list[tuple[str, str, str]] = field(default_factory=list)
    root_ids: list[str] = field(default_factory=list)
    base_href: str | None = None
    text: str = ""
    word_count: int = 0
    itemscope_count: int = 0
    nosnippet_attr_count: int = 0
    noscript_chars: int = 0
    body_seen: bool = False

    def meta(self, name: str) -> str | None:
        """Content of the first ``<meta name=…>`` (case-insensitive), or None."""
        name = name.lower()
        for m in self.metas:
            if m.get("name", "").lower() == name:
                return m.get("content", "")
        return None

    def meta_property(self, prop: str) -> str | None:
        prop = prop.lower()
        for m in self.metas:
            if m.get("property", "").lower() == prop:
                return m.get("content", "")
        return None

    def link_rels(self, rel: str) -> list[dict[str, str]]:
        rel = rel.lower()
        return [lk for lk in self.links if rel in lk.get("rel", "").lower().split()]
