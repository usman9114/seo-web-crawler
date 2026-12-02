# Agent test `t1_blog`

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


ARGUMENTS: https://www.python.org/blogs/

**Turns:** 6  ·  **Error:** False

## Tool calls

- `Skill: seo-audit-skill`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill && ls -R . | head -30`
- `Bash: cd scripts && python3 fetch.py https://www.python.org/blogs/ | python3 audit_page.py --format md; echo ----; python3 audit_site.py https://www.python.org/ --for`
- `Read: <scratch>/proj/.claude/skills/seo-audit-skill/references/checks.md`

## Final answer (verbatim)

# SEO audit: https://www.python.org/blogs/

**Score: 100/100.** There are 0 critical findings, 0 warnings and 8 info items on the page. The site-level checks add 3 more info items. I audited 1 page, with no crawl. Google publishes no score like this, so treat it only as a way to prioritise.

The page is in good shape. Nothing blocks crawling or indexing, and the title, description, headings, viewport and HTTPS checks raised nothing. So "what to fix first" means small improvements, in this order.

## Fix first

1. **Add a canonical link (`canonical-present`).**
   - **Found:** the page has no `rel=canonical`.
   - **Why it matters:** when URL variants show the same content (tracking parameters, http/https, www), Google picks the canonical itself.
   - **Fix:** add `<link rel="canonical" href="https://www.python.org/blogs/">`.
   - **Source:** <https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls>

2. **Replace `javascript:` links with real `<a href>` URLs (`link-not-crawlable`).**
   - **Found:** 3 links use `javascript:` URLs.
   - **Why it matters:** Google can only follow `<a href>` links that resolve to a URL.
   - **Fix:** point them at real URLs, or confirm they are only UI controls that don't need crawling.
   - **Source:** <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>

3. **Fix generic link text (`link-text-generic`).**
   - **Found:** 1 link uses text like "read more" or "click here".
   - **Fix:** make the link text describe the destination.
   - **Source:** same link as above.

## Optional

- **Sitemap (`sitemap-discovered`):** none was found in robots.txt or at `/sitemap.xml`. This is optional for a well-linked site, but a sitemap with a `Sitemap:` line in robots.txt helps discovery. Source: <https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap>
- **Security headers (`security-headers`, `legacy-security-headers`):** these are hygiene items, not ranking factors.
  - `X-Content-Type-Options: nosniff`, `Content-Security-Policy` and `Referrer-Policy` are missing.
  - `X-Frame-Options` is set without CSP `frame-ancestors`, which MDN lists as the preferred approach.
- **Twitter card (`twitter-card`):** there is no `twitter:card` meta tag. This only affects link previews on X.

## Facts only, no action needed

- **Structured data:** the page has `WebSite` and `SearchAction` markup. Google removed the sitelinks search box in Nov 2024, so it's harmless to keep but won't produce rich results.
- **AI crawlers:** GPTBot, ClaudeBot, Google-Extended, PerplexityBot, Applebot and the other crawlers checked are all "partially restricted" through the `*` rules in robots.txt. Blocking them is a business choice, not an error.
- **`llms.txt`:** it isn't present. This check is debated. Google says its Search doesn't use `llms.txt`, so adding one is not an SEO win.

## Limits

- The audit used the raw server HTML only. It found no sign of a JavaScript-only shell.
- It is a single page, so it can't show site-wide patterns.
- It has no field Core Web Vitals data. Use PageSpeed Insights for that.
- A clean report doesn't guarantee rankings.

I can crawl up to 10 more pages, such as individual blog posts, to check whether the canonical and link issues repeat across the site.
