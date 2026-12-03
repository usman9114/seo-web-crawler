"""Check registry.

A check is a function decorated with ``@page_check`` (runs per page) or ``@site_check`` (runs once
per audit, over all pages). It returns ``None`` when it does not apply, or a list of
``Finding`` objects (an empty list means "applies, and passed"). The decorator supplies the
check's id and category; the runner fills in ``Finding.url``.

Third-party checks can be added through the ``seo_audit.checks`` entry-point group: the entry
point should import a module that uses these decorators.
"""

from __future__ import annotations

import importlib
import logging
from collections.abc import Callable
from dataclasses import dataclass
from importlib import metadata
from typing import Any

from seo_audit.models import Finding, Severity

log = logging.getLogger("seo_audit.checks")


@dataclass(frozen=True)
class CheckSpec:
    id: str
    category: str
    title: str
    scope: str  # "page" | "site"
    source: str
    func: Callable[[Any], list[Finding] | None]
    debated: bool = False


REGISTRY: dict[str, CheckSpec] = {}

_BUILTIN_MODULES = (
    "indexability", "content", "links", "images", "structured_data", "social",
    "international", "mobile", "security", "ai",
)  # fmt: skip


def _register(
    scope: str, id: str, category: str, title: str, source: str, debated: bool
) -> Callable[..., Any]:
    def deco(func: Callable[[Any], list[Finding] | None]) -> Callable[[Any], list[Finding] | None]:
        if id in REGISTRY:
            raise ValueError(f"duplicate check id {id!r}")
        REGISTRY[id] = CheckSpec(id, category, title, scope, source, func, debated)
        return func

    return deco


def page_check(
    id: str, *, category: str, title: str, source: str, debated: bool = False
) -> Callable[..., Any]:
    return _register("page", id, category, title, source, debated)


def site_check(
    id: str, *, category: str, title: str, source: str, debated: bool = False
) -> Callable[..., Any]:
    return _register("site", id, category, title, source, debated)


def finding(
    severity: Severity,
    found: str,
    why: str,
    fix: str,
    source: str,
    **details: Any,
) -> Finding:
    """Convenience constructor used by checks."""
    return Finding(severity=severity, found=found, why=why, fix=fix, source=source, details=details)


def load_checks() -> dict[str, CheckSpec]:
    """Import built-in check modules and any plugins (idempotent)."""
    for name in _BUILTIN_MODULES:
        importlib.import_module(f"seo_audit.checks.{name}")
    for ep in metadata.entry_points(group="seo_audit.checks"):
        try:
            ep.load()
        except Exception:
            log.warning("could not load check plugin %s", ep.name, exc_info=True)
    return REGISTRY
