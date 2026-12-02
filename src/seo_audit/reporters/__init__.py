"""Report writers. Each takes an :class:`~seo_audit.audit.AuditResult` and returns a string."""

from __future__ import annotations

from collections import defaultdict

from seo_audit.audit import AuditResult
from seo_audit.models import Finding

FORMATS = ("json", "markdown", "html")
EXTENSIONS = {"json": "json", "markdown": "md", "html": "html"}

LIMITATIONS = (
    "This report reflects the HTML and HTTP headers fetched at audit time"
    " (plus JavaScript-rendered HTML only when --render was used). It does not replace Google Search"
    " Console, the Rich Results Test or Lighthouse, and a clean report does not guarantee ranking or"
    " indexing. Items marked DEBATED are not confirmed by the search engines' own documentation."
)


def group_findings(result: AuditResult) -> list[tuple[str, str, list[Finding]]]:
    """Group findings by (severity, check id) -> [(severity, id, findings)], most severe first."""
    groups: dict[tuple[int, str], list[Finding]] = defaultdict(list)
    for f in result.findings:
        groups[(f.severity.rank, f.id)].append(f)
    out = [(fs[0].severity.value, cid, fs) for (_, cid), fs in groups.items()]
    out.sort(key=lambda g: (g[2][0].severity.rank, -len(g[2]), g[1]))
    return out


def passed_checks(result: AuditResult) -> list[str]:
    """Check ids that applied and produced no finding (including info-level ones)."""
    flagged = {f.id for f in result.findings}
    return sorted(cid for cid, n in result.evaluated.items() if n and cid not in flagged)


def render(result: AuditResult, fmt: str) -> str:
    if fmt == "json":
        from seo_audit.reporters.json_ import render_json

        return render_json(result)
    if fmt == "markdown":
        from seo_audit.reporters.markdown import render_markdown

        return render_markdown(result)
    if fmt == "html":
        from seo_audit.reporters.html import render_html

        return render_html(result)
    raise ValueError(f"unknown format {fmt!r}; choose from {', '.join(FORMATS)}")
