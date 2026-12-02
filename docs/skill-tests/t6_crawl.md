# Agent test `t6_crawl`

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
4. Group repeated findings across pages: name the check once and list the affected URLs.
5. Finish with limits: raw HTML only unless rendered HTML was supplied, no field Core Web Vitals,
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


**Turns:** 6  ·  **Error:** False

## Tool calls

- `Skill: seo-audit-skill`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill && ls -R . | head -30`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill/scripts && python3 au`
- `Bash: for u in https://www.python.org/ https://www.python.org/psf-landing/ https://www.python.org/jobs/ https://www.python.org/community/; do echo "=== $u"; python3 f`

## Final answer (verbatim)

I crawled python.org's first 4 pages: `/`, `/psf/` (which redirects to `/psf-landing/`), `/jobs/` and `/community/`. I found no critical issues across them. The scores were 95, 100, 100 and 100, with one warning in total. Those scores are a prioritisation aid, not a Google metric.

## Most common problems

**On all 4 pages**
- **No `rel=canonical` tag.** Python.org can't tell Google which URL is the preferred one when duplicate or parameterised URLs exist. Add `<link rel="canonical" href="https://www.python.org/...">` to each page. ([source](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls))
- **Links that use `javascript:` URLs.** Each page has 3, which crawlers can't follow. Use real `<a href>` URLs instead. ([source](https://developers.google.com/search/docs/crawling-indexing/links-crawlable))
- **Missing security headers.** `X-Content-Type-Options`, `Content-Security-Policy` and `Referrer-Policy` are absent, and `X-Frame-Options` is used without CSP `frame-ancestors`. These are not Google ranking factors. ([source](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy))
- **No `twitter:card` meta tag.** This only affects how links preview on X, not ranking.
- **`SearchAction` structured data.** This is harmless, but Google removed the sitelinks search box in Nov 2024, so it no longer produces a rich result.

**On some pages**
- **Generic link text ("read more", "click here").** This is the only warning. It appears on the home page (5 links) and on `/community/` (1 link). The home page's score of 95 comes from it. Descriptive link text would fix it.
- **5 `<h1>` elements** on the home page and `/psf-landing/`. Google allows this, so it is low priority.
- **18 images without `width`/`height`** on `/jobs/`. This risks layout shift (CLS).
- **Heading level jump from h2 to h4** on `/community/`. This is an accessibility issue, not a ranking one.

**Site-level**
- **No sitemap** was found in `robots.txt` or at `/sitemap.xml`. That's optional for a small site but useful for a large one like this.
- **No `llms.txt`.** Google says its Search doesn't use it, so this isn't an SEO issue.
- **AI crawlers** (GPTBot, ClaudeBot and others) are only partially restricted by the generic `*` rule. That's a business choice, not an error.

## Priorities
1. Add canonical tags.
2. Replace the `javascript:` links with real URLs.
3. Improve the generic link text.
4. Publish a sitemap.

## Limits
- I audited raw server HTML only, with no JavaScript rendering. No page was flagged as a JS shell.
- I measured no field Core Web Vitals.
- Four pages are a small sample, and the crawl stopped at that limit. More pages exist.
- A clean report doesn't guarantee rankings.
