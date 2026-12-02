"""Self-contained HTML report (no external assets). Every interpolated value is escaped."""

from __future__ import annotations

from html import escape as e

from seo_audit.audit import AuditResult
from seo_audit.reporters import LIMITATIONS, group_findings, passed_checks
from seo_audit.score import grade

MAX_URLS = 10
_CSS = """
body{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1b1f23}
h1{font-size:1.5rem;word-break:break-all}.score{font-size:2.5rem;font-weight:700}
.badge{display:inline-block;padding:.1rem .6rem;border-radius:1rem;font-size:.8rem;font-weight:600;color:#fff}
.critical{background:#b3261e}.warning{background:#a85d00}.info{background:#1a5fb4}
details{border:1px solid #d0d7de;border-radius:6px;margin:.6rem 0;padding:.4rem .8rem}
summary{cursor:pointer;font-weight:600}table{border-collapse:collapse}td,th{border:1px solid #d0d7de;padding:.2rem .6rem}
.note{background:#fff8c5;padding:.4rem .8rem;border-radius:6px}code{background:#f0f2f4;padding:0 .25rem}
"""


def render_html(result: AuditResult) -> str:
    c, s = result.counts(), result.score
    out = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>SEO audit: {e(result.url)}</title><style>{_CSS}</style></head><body>",
        f"<h1>SEO audit: {e(result.url)}</h1>",
        f'<p class="score">{s.value}/100 <small>({e(grade(s.value))})</small></p>',
        f"<p>{c['critical']} critical · {c['warning']} warning · {c['info']} info · "
        f"{len(result.pages)} page(s) audited · {e(result.started)} UTC</p>",
    ]
    out += [f'<p class="note">{e(n)}</p>' for n in result.notes]
    out.append(f"<details><summary>How the score works</summary><p>{e(s.method)}</p>")
    if s.deductions:
        out.append(
            "<table><tr><th>Check</th><th>Severity</th><th>Affected</th><th>Points lost</th></tr>"
        )
        out += [
            f"<tr><td><code>{e(d.check_id)}</code></td><td>{e(d.severity.value)}</td>"
            f"<td>{d.affected}/{d.evaluated}</td><td>-{d.points:.1f}</td></tr>"
            for d in s.deductions
        ]
        out.append("</table>")
    out.append("</details>")
    for sev, cid, fs in group_findings(result):
        first = fs[0]
        spec = result.checks.get(cid)
        title = spec.title if spec else cid
        out.append(
            f'<details{" open" if sev == "critical" else ""}><summary><span class="badge {e(sev)}">{e(sev)}</span> '
            f"{e(title)} <code>{e(cid)}</code>{' · DEBATED' if first.debated else ''}</summary>"
            f"<p><b>Found:</b> {e(first.found)}</p><p><b>Why it matters:</b> {e(first.why)}</p>"
            f"<p><b>Fix:</b> {e(first.fix)}</p>"
        )
        if first.source.startswith(("http://", "https://")):
            out.append(
                f'<p><b>Source:</b> <a href="{e(first.source)}" rel="noopener noreferrer">{e(first.source)}</a></p>'
            )
        urls = [f for f in fs if f.url]
        if len(urls) > 1 or (urls and len(result.pages) > 1):
            varied = len({f.found for f in urls}) > 1
            out.append(f"<p><b>Affects {len(urls)} page(s):</b></p><ul>")
            out += [
                f"<li>{e(f.url)}{': ' + e(f.found) if varied else ''}</li>" for f in urls[:MAX_URLS]
            ]
            if len(urls) > MAX_URLS:
                out.append(f"<li>… and {len(urls) - MAX_URLS} more (see JSON report)</li>")
            out.append("</ul>")
        out.append("</details>")
    ok = passed_checks(result)
    if ok:
        out.append("<h2>Passed</h2><p>" + ", ".join(f"<code>{e(i)}</code>" for i in ok) + "</p>")
    out.append(f"<h2>Limitations</h2><p>{e(LIMITATIONS)}</p></body></html>\n")
    return "\n".join(out)
