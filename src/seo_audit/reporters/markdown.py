from __future__ import annotations

from seo_audit.audit import AuditResult
from seo_audit.reporters import LIMITATIONS, group_findings, passed_checks
from seo_audit.score import grade

_ICON = {"critical": "🔴", "warning": "🟠", "info": "🔵"}
MAX_URLS = 10


def _md(text: str) -> str:
    return text.replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def render_markdown(result: AuditResult) -> str:
    c = result.counts()
    s = result.score
    lines = [
        f"# SEO audit: {result.url}",
        "",
        f"- **Score:** {s.value}/100 ({grade(s.value)})",
        f"- **Findings:** {c['critical']} critical, {c['warning']} warning, {c['info']} info",
        f"- **Pages audited:** {len(result.pages)}"
        + (
            " (JavaScript-rendered)"
            if any(p.rendered for p in result.pages)
            else " (raw HTML, no JavaScript executed)"
        ),
        f"- **Run:** {result.started} UTC",
        "",
    ]
    for n in result.notes:
        lines.append(f"> ⚠️ {n}")
    if result.notes:
        lines.append("")
    lines += ["## How the score works", "", s.method, ""]
    if s.deductions:
        lines += [
            "| Check | Severity | Scope | Pages affected | Points lost |",
            "|---|---|---|---|---|",
        ]
        for d in s.deductions:
            lines.append(
                f"| `{d.check_id}` | {d.severity.value} | {d.scope} | {d.affected}/{d.evaluated} | -{d.points:.1f} |"
            )
        lines.append("")
    else:
        lines += ["No deductions.", ""]

    groups = group_findings(result)
    for sev in ("critical", "warning", "info"):
        block = [g for g in groups if g[0] == sev]
        if not block:
            continue
        lines += [
            f"## {_ICON[sev]} {sev.capitalize()} ({len(block)} check{'s' if len(block) != 1 else ''})",
            "",
        ]
        for _, cid, fs in block:
            first = fs[0]
            spec = result.checks.get(cid)
            title = spec.title if spec else cid
            tag = " · **DEBATED**" if first.debated else ""
            lines += [f"### {title} (`{cid}`){tag}", ""]
            lines.append(f"- **Found:** {_md(first.found)}")
            lines.append(f"- **Why it matters:** {_md(first.why)}")
            lines.append(f"- **Fix:** {_md(first.fix)}")
            if first.source:
                lines.append(f"- **Source:** <{first.source}>")
            urls = [f for f in fs if f.url]
            if len(urls) > 1 or (urls and len(result.pages) > 1):
                lines.append(f"- **Affects {len(urls)} page(s):**")
                varied = len({f.found for f in urls}) > 1
                for f in urls[:MAX_URLS]:
                    lines.append(f"  - {f.url}" + (f": {_md(f.found)}" if varied else ""))
                if len(urls) > MAX_URLS:
                    lines.append(f"  - … and {len(urls) - MAX_URLS} more (see JSON report)")
            lines.append("")
    ok = passed_checks(result)
    if ok:
        lines += ["## ✅ Passed", "", ", ".join(f"`{i}`" for i in ok), ""]
    lines += ["## Limitations", "", LIMITATIONS, ""]
    return "\n".join(lines)
