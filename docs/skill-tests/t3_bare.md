# Agent test `t3_bare`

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


ARGUMENTS: https://example.com/

**Turns:** 6  ·  **Error:** False

## Tool calls

- `Skill: seo-audit-skill`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill && ls -R . | head -30`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill/scripts && python3 fe`
- `Read: <scratch>/proj/.claude/skills/seo-audit-skill/references/checks.md`

## Final answer (verbatim)

# SEO audit: https://example.com/

**Score 90/100**, with 0 critical, 3 warning and 11 info findings across 1 page plus the site-level checks. The score is a prioritisation aid (critical −15, warning −5, info 0 per distinct check). Google publishes no such score.

Counts combine the page audit (2 warning, 6 info) and the site audit (1 warning, 5 info). The score is the page audit's. The site audit prints no score.

## Warnings

**1. `h1-present`: no `<h1>` in the HTML**
- **Why it matters:** Google builds title links from "the main visual title, heading elements, and other large and prominent text". A clear main heading also helps screen-reader users.
- **Fix:** Add one `<h1>` naming the page's main topic.
- **Source:** https://developers.google.com/search/docs/appearance/title-link

**2. `meta-description-present`: no meta description**
- **Why it matters:** Google sometimes uses the meta description for the search snippet when it describes the page better than the page text. Without one, you lose control over that pitch.
- **Fix:** Add a unique 1–2 sentence `<meta name="description">`. There is no length limit.
- **Source:** https://developers.google.com/search/docs/appearance/snippet

**3. `https-redirect`: `http://example.com/` does not redirect to HTTPS**
- **Why it matters:** Two live versions of every URL split signals and leave visitors on an insecure connection.
- **Fix:** 301-redirect every `http://` URL to its `https://` equivalent.
- **Source:** https://developers.google.com/search/docs/appearance/page-experience

## Info

**Page level**
- **`canonical-present`:** There is no `rel=canonical`. Google picks a canonical itself when URL variants show the same content. Add `<link rel="canonical" href="https://example.com/">`. Source: https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
- **`jsonld-types`:** There is no structured data (JSON-LD). It isn't required. Add it only for types in Google's gallery that match visible content. Source: https://developers.google.com/search/docs/appearance/structured-data/search-gallery
- **`og-required`:** Open Graph tags `og:title`, `og:type`, `og:image` and `og:url` are missing. These affect link previews only and are not a Google ranking factor. Source: https://ogp.me/
- **`twitter-card`:** There is no `twitter:card` tag. It affects X previews only, not rankings.
- **`hsts`:** There is no `Strict-Transport-Security` header. This is security hygiene, not a ranking factor.
- **`security-headers`:** `X-Content-Type-Options: nosniff`, `Content-Security-Policy` and `Referrer-Policy` are missing. This is also not a ranking factor. Start CSP in report-only mode.

**Site level**
- **`robots-txt`:** `robots.txt` returns 404. Google treats that as "no restrictions", so it is fine. It is the standard place to declare a `Sitemap:` line.
- **`sitemap-discovered`:** No sitemap was found in `robots.txt` or at `/sitemap.xml`. This is optional for small, well-linked sites.
- **`llms-txt`:** `/llms.txt` is not present. This is a debated item and I'm reporting it only as a fact about the site. Google says its Search doesn't use `llms.txt`, and it neither helps nor harms rankings.
- **`ai-crawler-rules`:** No `robots.txt` rules exist, so all the AI crawlers the audit checks are allowed. These include GPTBot, ClaudeBot, Claude-SearchBot, Google-Extended, PerplexityBot and Applebot. Blocking them is a business choice, not an error.

## Limits
- The audit read raw server HTML only. The page is not a JavaScript shell, so the `h1-present` and `meta-description-present` findings reflect the real markup.
- It did not check field Core Web Vitals (use PageSpeed Insights) or validate structured-data properties (use Google's Rich Results Test).
- A clean report does not guarantee rankings.

One note: example.com is a reserved demo domain. I'd treat these results as a test of the tooling rather than as a real site to fix.
