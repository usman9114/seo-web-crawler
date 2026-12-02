# Agent test `r2_spa`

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


ARGUMENTS: https://todomvc.com/examples/react/dist/ (React SPA)

**Turns:** 5  ·  **Error:** False

## Tool calls

- `Skill: seo-audit-skill`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill && ls -R . | head -30`
- `Bash: cd scripts && python3 fetch.py https://todomvc.com/examples/react/dist/ | python3 audit_page.py --format md; echo ======; python3 audit_site.py https://todomvc.`

## Final answer (verbatim)

# SEO audit: https://todomvc.com/examples/react/dist/

**Score: 100/100.** There are 0 critical findings, 0 warnings and 8 info items on 1 page. The score is a prioritisation aid (critical −15, warning −5, info 0 per distinct check), not a Google metric.

**Treat the 100 with caution.** The audit flagged `js-shell-detected`. The server HTML has only 14 words of text and an empty `#root` container, so the other findings describe that empty shell, not the page a browser renders. I did not audit the rendered HTML. Doing that needs a browser-rendering tool, which I haven't run.

## Critical
None.

## Warnings
None.

## Info
Page-level findings:

- **JavaScript shell (`js-shell-detected`)**: Content only appears after JavaScript runs. Google can render JavaScript, but important pages are safer with server-side rendering or prerendering. [Source](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)
- **No `<h1>` in the raw HTML (`h1-present`)**: One may exist once the page is rendered. Check this in the rendered HTML. [Source](https://developers.google.com/search/docs/appearance/title-link)
- **No `rel=canonical` (`canonical-present`)**: Add `<link rel="canonical" href="https://…">` with the preferred absolute URL. [Source](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)
- **No JSON-LD (`jsonld-types`)**: Optional. Add it only for types that match visible content. [Source](https://developers.google.com/search/docs/appearance/structured-data/search-gallery)
- **Open Graph and Twitter card tags missing**: `og:title`, `og:type`, `og:image`, `og:url` and `twitter:card` are absent. These only affect link previews and are not Google ranking factors. [Source](https://ogp.me/)
- **Security headers (`hsts`, `security-headers`)**: There is no HSTS header. `X-Content-Type-Options`, `Content-Security-Policy` and `Referrer-Policy` are also missing. These are security hygiene, not ranking factors. [Source](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security)

Site-level findings for todomvc.com (all info):

- **`robots.txt`**: It returns 404. Google treats that as no restrictions. Optional: add one with a `Sitemap:` line.
- **Sitemap**: None was found in `robots.txt` or at `/sitemap.xml`. This is optional for a small, well-linked site.
- **AI crawlers**: GPTBot, ClaudeBot, Google-Extended, PerplexityBot, Applebot and the other crawlers checked are all allowed, because no rules exist. Blocking them is a business choice, not an error.
- **`llms.txt`**: It is absent. This is debated. Google says its Search doesn't use it, so don't treat it as an SEO win.

## Limits
- I audited raw server HTML only, so the page as rendered in a browser is not covered.
- Field Core Web Vitals are not covered. Use PageSpeed Insights for those.
- I audited only this one page, not a crawl of the site.
- A clean report doesn't guarantee rankings.
- This URL is a demo build of TodoMVC, a framework comparison project. Little of this matters for a demo, but the points would apply to a real React app.

Want me to render the page in a browser and re-audit the real content?
