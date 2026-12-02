"""robots.txt parsing and matching per RFC 9309 (not ``urllib.robotparser``, which uses
first-match semantics instead of the RFC's longest-match rule).

Sources: RFC 9309 and Google's robots.txt spec (see RESEARCH.md A1).
"""

from __future__ import annotations

import contextlib
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from seo_audit.fetcher import Fetcher
from seo_audit.models import FetchResult

PARSE_LIMIT = 500 * 1024  # RFC 9309: parser limit MUST be at least 500 KiB; Google enforces 500 KiB


@dataclass
class Rule:
    allow: bool
    pattern: str

    def matches(self, path: str) -> bool:
        return _compile(self.pattern).match(path) is not None

    @property
    def specificity(self) -> int:
        return len(self.pattern)


@dataclass
class Group:
    agents: list[str] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    crawl_delay: float | None = None


_cache: dict[str, re.Pattern[str]] = {}


def _compile(pattern: str) -> re.Pattern[str]:
    if pattern not in _cache:
        body = re.escape(pattern).replace(r"\*", ".*")
        if body.endswith(r"\$"):
            body = body[:-2] + "$"
        _cache[pattern] = re.compile(body, re.S)
    return _cache[pattern]


@dataclass
class RobotsTxt:
    groups: list[Group] = field(default_factory=list)
    sitemaps: list[str] = field(default_factory=list)
    size: int = 0
    oversize: bool = False

    @classmethod
    def parse(cls, text: str, size: int | None = None) -> RobotsTxt:
        raw = text.encode("utf-8", errors="replace")
        oversize = len(raw) > PARSE_LIMIT
        if oversize:
            text = raw[:PARSE_LIMIT].decode("utf-8", errors="ignore")
        robots = cls(size=size if size is not None else len(raw), oversize=oversize)
        current: Group | None = None
        last_was_agent = False
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip().lstrip("﻿")
            if ":" not in line:
                continue
            key, value = (s.strip() for s in line.split(":", 1))
            key = key.lower()
            if key == "user-agent":
                if current is None or not last_was_agent:
                    current = Group()
                    robots.groups.append(current)
                current.agents.append(value.lower())
                last_was_agent = True
                continue
            last_was_agent = False
            if key == "sitemap":
                if value:
                    robots.sitemaps.append(value)
            elif current is None:
                continue
            elif key in ("allow", "disallow"):
                # an empty Disallow/Allow means "allow everything": no rule needed
                if value:
                    current.rules.append(Rule(key == "allow", value))
            elif key == "crawl-delay":
                with contextlib.suppress(ValueError):
                    current.crawl_delay = float(value)
        return robots

    def group_for(self, token: str) -> Group | None:
        """Merged rules of every group naming ``token`` exactly, else of ``*``, else None."""
        token = token.lower()
        for wanted in (token, "*"):
            matching = [g for g in self.groups if wanted in g.agents]
            if matching:
                merged = Group(agents=[wanted])
                for g in matching:
                    merged.rules += g.rules
                    merged.crawl_delay = merged.crawl_delay or g.crawl_delay
                return merged
        return None

    def explicit_group(self, token: str) -> bool:
        return any(token.lower() in g.agents for g in self.groups)

    def matching_rule(self, token: str, path: str) -> Rule | None:
        group = self.group_for(token)
        if group is None:
            return None
        best: Rule | None = None
        for rule in group.rules:
            if rule.matches(path) and (
                best is None
                or rule.specificity > best.specificity
                or (rule.specificity == best.specificity and rule.allow and not best.allow)
            ):
                best = rule
        return best

    def allowed(self, token: str, url_or_path: str) -> bool:
        path = url_or_path
        if "://" in url_or_path:
            parts = urlsplit(url_or_path)
            path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        if path in ("/robots.txt",):
            return True
        rule = self.matching_rule(token, path)
        return True if rule is None else rule.allow

    def crawl_delay(self, token: str) -> float | None:
        group = self.group_for(token)
        return group.crawl_delay if group else None


@dataclass
class RobotsInfo:
    """robots.txt as fetched for one origin, plus the crawl-permission policy derived from it."""

    url: str
    status: int | None
    error: str | None
    robots: RobotsTxt | None

    @property
    def exists(self) -> bool:
        return self.robots is not None and self.status == 200

    @property
    def server_error(self) -> bool:
        """5xx / 429 / unreachable: RFC 9309 says crawlers MUST assume complete disallow."""
        return self.error is not None or (
            self.status is not None and (self.status >= 500 or self.status == 429)
        )

    def can_fetch(self, token: str, url: str) -> bool:
        if self.server_error:
            return False
        if self.robots is None:  # 4xx (except 429): treated as "no robots.txt" -> no restrictions
            return True
        return self.robots.allowed(token, url)


def fetch_robots(fetcher: Fetcher, origin: str) -> RobotsInfo:
    url = f"{origin}/robots.txt"
    res: FetchResult = fetcher.get(url, max_bytes=PARSE_LIMIT + 1)
    if res.error or res.status is None:
        return RobotsInfo(url, res.status, res.error or "no response", None)
    if res.status == 200:
        text = res.text
        return RobotsInfo(url, 200, None, RobotsTxt.parse(text, size=len(res.body)))
    return RobotsInfo(url, res.status, None, None)
