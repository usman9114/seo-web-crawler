# Agent test `r10_robots`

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


**Turns:** 6  ·  **Error:** False

## Tool calls

- `Skill: seo-audit-skill`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill && ls -R . | head -30`
- `Bash: cd <scratch>/proj/.claude/skills/seo-audit-skill/scripts && python3 au`
- `Bash: for u in Main_Page Wikipedia:Contents Portal:Current_events Wikipedia:About Wikipedia:Contact_us; do echo "=== $u"; python3 fetch.py "https://en.wikipedia.org/w`

## Final answer (verbatim)

# SEO audit: 5 Wikipedia pages

## What robots.txt did to the crawl

- **19 URLs were skipped** because robots.txt disallows them. The crawler obeyed those rules and never requested them.
- **The 5-page cap stopped the crawl.** The crawl used `--max-pages 5` and `--depth 1`. The tool reported that more allowed URLs existed.
- **All 5 pages returned HTTP 200.** The pages were `Main_Page`, `Wikipedia:Contents`, `Portal:Current_events`, `Wikipedia:About` and `Wikipedia:Contact_us`. robots.txt did not block any of them.
- **The sitemap was not reachable.** robots.txt declares a sitemap at `https://en.wikipedia.org/w/rest.php/site/v1/sitemap/0`. The tool got HTTP 403 when it fetched it, so no sitemap URLs were found. I can't tell from the output whether this is a block aimed at this client or a general restriction.
- **AI crawlers are "partially restricted".** The `*` rules cover GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, Claude-SearchBot, Claude-User, Google-Extended, PerplexityBot, Perplexity-User, Applebot and Applebot-Extended. None has its own rule. The tool says blocking is a business choice, not an error.
- **There is no `/llms.txt`.** This is a fact about the site only. Google says Search doesn't use it.

## Page scores

The score is a prioritisation aid, not a Google metric. Each page had 0 critical findings.

| Page | Score | Warnings |
|---|---|---|
| Main_Page | 90 | 2 |
| Wikipedia:Contents | 90 | 2 |
| Wikipedia:About | 90 | 2 |
| Wikipedia:Contact_us | 80 | 4 |
| Portal:Current_events | 75 | 5 |

## Warnings

- **`meta-description-present` (all 5 pages):** there is no meta description. Add a unique 1–2 sentence `<meta name="description">`. Source: <https://developers.google.com/search/docs/appearance/snippet>
- **`viewport-config` (all 5 pages):** the viewport is a fixed 1120px. Use `width=device-width, initial-scale=1` with responsive CSS. Source: <https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/meta/name/viewport>
- **`img-alt-missing` (Current_events, Contact_us):** one image on each page has no `alt` attribute. Current_events has 1 of 26 images affected and Contact_us has 1 of 7. Add alt text, or `alt=""` for decorative images. Source: <https://developers.google.com/search/docs/appearance/google-images>
- **`link-empty` (Current_events, Contact_us):** one link on each page has no text, `aria-label` or image alt. Add descriptive text. Source: <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>
- **`link-text-generic` (Current_events only, as a warning):** 3 links use generic text. On the other four pages the same check is info. Describe the destination in the link text.

## Info findings

- **All 5 pages:**
  - Some `javascript:` links are not crawlable (1 per page).
  - 1 internal link per page is `nofollow`.
  - `og:url` is missing. `og:image` is also missing on 4 of the 5 pages; Main_Page has it.
  - The `Referrer-Policy` header is missing.
  - There is no `twitter:card` tag.
- **Generic link text on 4 pages:** Main_Page, Contents, About and Contact_us each have 2 generic links.
- **Main_Page only:** it has 2 `<h1>` elements, which Google allows. It also has JSON-LD of types Article, ImageObject and Organization. The other four pages have no JSON-LD, which is optional.

## Limits

- The audit covers raw server HTML only, not rendered pages.
- It has no field Core Web Vitals data.
- It covers only the first 5 allowed URLs, so it isn't representative of the whole site.
- A clean report does not guarantee rankings.
