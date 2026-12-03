# Agent test `r9_unreachable`

**Prompt:** Base directory for this skill: <scratch>/proj/.claude/skills/seo-audit-skill

# SEO audit

Audit one page, or a small same-domain crawl, and report what to fix first. Every finding is tied to a
primary source (Google Search Central, web.dev, MDN, RFCs). Nothing here is based on SEO folklore:
meta keywords, keyword density, fixed title or description length limits and word-count targets are
deliberately not checked.

Only audit sites the user owns or has permission to test. The scripts identify themselves honestly, wait
between requests, and obey robots.txt when crawling.

## Files

| File | Purpose |
|---|---|
| `scripts/fetch.py` | Fetches ONE URL (redirect chain, headers, HTML) and prints a JSON bundle. Network only. |
| `scripts/audit_page.py` | Reads that bundle on stdin and runs the page checks. No network, no files. |
| `scripts/audit_site.py` | Site-level checks (robots.txt, sitemap, llms.txt, AI-crawler rules, HTTP to HTTPS) and an optional small crawl that lists URLs. Network only. |
| `references/checks.md` | The "why it matters" text for every finding id. Read it when writing the report. |
| `README.md` | Human-facing overview with example output. |

Each script is a single self-contained file that uses only the Python standard library. Write the script
text exactly as provided to a temporary file, run it with `python3`, and delete it afterwards. Scripts do
not import each other; they pass JSON through stdin and stdout.

## Workflow

### 1. Audit one page

```bash
python3 fetch.py https://example.com/page | python3 audit_page.py --format md
```

Always pipe `fetch.py` into `audit_page.py`. The bundle contains the whole HTML, so do not print it.
Add `--keyword "target phrase"` only if the user names a target keyword. Use `--format json` when you
want to post-process the findings.

### 2. Check the site, and optionally crawl a few pages

```bash
python3 audit_site.py https://example.com/ --format md
python3 audit_site.py https://example.com/ --crawl --max-pages 10 --depth 2 --format json
```

The crawl only discovers URLs (same domain, breadth-first, robots.txt respected, 1 second between
requests, hard cap 100). To audit them, run step 1 for each discovered URL one after another, keeping at
least one second between runs. Default to 10 pages unless the user asks for more, and say when the
limit stopped the crawl.

### 3. JavaScript-rendered pages

If `audit_page.py` reports `js-shell-detected`, the server HTML is an empty shell and the other findings
describe that shell, not what a browser shows. Say so. If a browser-rendering or scraping tool is
available in this session (for example an Agensi tool), offer to use it, and check the tool's price in
Agensi with the user before calling it. Then pass the rendered HTML in on stdin:

```bash
python3 audit_page.py --html --url https://example.com/page --format md < rendered.html
```

The scripts cannot call tools themselves; tool calls are steps for you to make.

### 4. Write the report

1. Open with the score, the counts per severity and the number of pages audited.
2. List **critical** findings, then **warning**, then a short **info** section.
3. For each finding give: what was found, why it matters (from `references/checks.md`), the fix, and the
   source link printed in the finding.
4. `audit_page.py` scores one page; `audit_site.py` prints no score. Report the page score per page and the
   site-level findings separately; do not invent a combined number.
5. Group repeated findings across pages: name the check once and list the affected URLs.
6. Finish with limits: raw HTML only unless rendered HTML was supplied, no field Core Web Vitals,
   a clean report does not guarantee rankings.

Rules for the report:

- Use only what the scripts print. Do not invent findings, numbers or ranking claims.
- Keep severities as printed. Items that are not Google ranking factors (security headers, Open Graph,
  `lang`) stay `info`.
- Findings marked `debated` (such as `llms-txt`) are reported as facts about the site only. Google states
  its Search does not use `llms.txt`; do not present it as an SEO win.
- The score is a prioritisation aid (critical -15, warning -5, info 0 per distinct check). Google
  publishes no such score; say so if the user treats it as a ranking.
- If a page could not be fetched, report that finding first and stop; the rest would be meaningless.

## Exit behaviour

Scripts print results on stdout and errors on stderr. A fetch failure is a finding
(`http-status`), not a crash. `fetch.py` retries 429/502/503/504 twice with backoff and follows up to
10 redirects, recording the chain.

## Not covered

Field Core Web Vitals (use PageSpeed Insights), backlinks, keyword research, rank tracking, log-file
analysis, full structured-data property validation (use Google's Rich Results Test), and pages behind a
login.


ARGUMENTS: https://this-domain-does-not-exist-xyz123.test/

**Turns:** 4  ·  **Error:** False

## Tool calls

- `Skill: seo-audit-skill`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill && ls scripts && pyth`

## Final answer (verbatim)

The audit stopped at the first step because the page couldn't be fetched, so I have no SEO findings for it.

**Result:** the script reported one critical finding, `http-status`.
- **Error:** `URLError: Tunnel connection failed: 403 Forbidden (agent proxy: no rule or network setting allows this host)`.
- **Score:** the tool printed 85/100. That figure only reflects the single failed fetch, so it says nothing about the site.

**Why it failed:** the 403 came from this sandbox's outbound proxy, which doesn't allow the host. The server never responded. Separately, `.test` is a reserved TLD (RFC 2606) that never resolves on the public internet, so the domain wouldn't load from anywhere.

Per the skill's rules, I stopped here and didn't run the site-level checks (robots.txt, sitemap, AI-crawler rules). Those would also only describe the fetch failure.

**To get a real audit:**
- Give me a live URL you own or have permission to test. It also needs to be reachable from this environment's proxy allowlist.
- If this is a staging or internal site, I can audit saved HTML. Pass it in with `audit_page.py --html --url <url>`. That covers on-page checks only, not redirects, headers or robots.txt.
