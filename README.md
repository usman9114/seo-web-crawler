# seo-web-crawler (v2)

A small, honest on-page SEO auditor. Point it at a URL (or a small same-domain crawl) and it returns
a prioritised list of findings, each with **what was found, why it matters, how to fix it and a link
to the primary source** (Google Search Central, web.dev, MDN, RFCs, schema.org...).

v2 is a ground-up rewrite of a 2017 script. The old checks (keyword density, meta keywords,
stop-word stripping, 60-character title limits, Facebook share counts...) either rest on myths
or call APIs that no longer exist; [`AUDIT.md`](AUDIT.md) documents what was wrong and
[`RESEARCH.md`](RESEARCH.md) documents what the current guidance actually says, with quotes and dates.

## Install

```bash
pip install .                 # Python 3.11+, one runtime dependency (httpx)
pip install ".[render]"       # optional: JavaScript rendering with Playwright
playwright install chromium   # only if you use --render
```

## Use

```bash
seo-audit https://example.com/                              # Markdown report on stdout
seo-audit https://example.com/ --format all --out reports/  # JSON + Markdown + HTML files
seo-audit https://example.com/ --crawl --max-pages 25 --depth 2
seo-audit https://example.com/ --render                     # audit the JavaScript-rendered DOM
seo-audit https://example.com/ --psi                        # add Core Web Vitals field data
seo-audit https://example.com/ --fail-on warning            # exit 1 in CI if any warning exists
```

| Option | Meaning |
|---|---|
| `--crawl`, `--max-pages N`, `--depth N` | breadth-first same-domain crawl (defaults 25 pages / depth 2, hard cap 500) |
| `--use-sitemap` | also seed the crawl with URLs from the sitemap |
| `--check-links` | HEAD-check the links found (max 200 distinct) and report broken ones |
| `--delay S`, `--timeout S` | seconds between requests per host (default 1.0), per-request timeout (15) |
| `--render`, `--chromium-path P` | render with Playwright (optionally using an existing Chrome/Chromium) |
| `--psi`, `--psi-key KEY` | Core Web Vitals (LCP/INP/CLS) from PageSpeed Insights v5; the key is optional |
| `--keyword K` | optionally report whether K appears in the title, H1 and description |
| `--format`, `--out` | `markdown` (default), `json`, `html` or `all` (needs `--out DIR`) |
| `--fail-on LEVEL` | `never` (default), `critical`, `warning`, `info` |

Exit codes: `0` ok, `1` a finding at/above `--fail-on`, `2` usage error or the start page was unreachable.

## Example output (abridged)

```
# SEO audit: https://example.com/
- Score: 85/100 (needs work)
- Findings: 0 critical, 3 warning, 11 info
### Meta description (`meta-description-present`)
- Found: No meta description.
- Why it matters: Google 'sometimes' uses the meta description for the snippet when it describes the page better than the page text...
- Fix: Add a unique 1-2 sentence <meta name="description"> summarising the page. There is no length limit.
- Source: <https://developers.google.com/search/docs/appearance/snippet>
```

More: [`docs/after/`](docs/after) holds full reports for three real pages;
[`docs/COMPARISON.md`](docs/COMPARISON.md) compares them with what v1 printed.

## What it checks

56 checks in 11 categories: indexability (status, redirects, robots.txt, meta robots / X-Robots-Tag,
canonical, sitemap), content, links, images, structured data (JSON-LD), social, international
(lang, hreflang), mobile/performance, security, and AI-search (AI-crawler rules, llms.txt).
The full list with a source for each is in [`docs/CHECKS.md`](docs/CHECKS.md).

Principles:

* **Severity is earned.** *critical* = prevents crawling/indexing or breaks the page; *warning* = a
  real, fixable problem; *info* = advice, hygiene or a fact worth knowing. Anything that is not a
  Google ranking factor (HSTS, CSP, Open Graph...) is `info` and costs no score.
* **Debated items say so.** For example Google states its Search does not use `llms.txt`; the check
  reports status only and is flagged **DEBATED**.
* **No folklore.** No title/description length limits, keyword density, meta keywords, word-count
  targets or heading-order-as-ranking checks. A very long title is an `info`, not an error.

## Score

`100 - deductions`. Critical = 15 points, warning = 5, info = 0. A site-wide problem deducts the full
amount; a per-page problem deducts it multiplied by the share of audited pages affected. Each check
counts once, at its worst severity; debated checks never deduct. Every report prints the table of
deductions. Google publishes no such score: treat it as a way to prioritise, not as a ranking.

## Agent skill

[`seo-audit-skill/`](seo-audit-skill) packages the same checks as a self-contained
[Agent Skill](https://agentskills.io/specification) (`SKILL.md` + three standard-library scripts + a
reference), for use by AI coding agents with no installation. How it was tested: [`TESTING.md`](TESTING.md).

## Crawling politely

* Identifies itself: `seo-audit/2.0.0 (open-source SEO audit tool; honours robots.txt)`.
* Reads `/robots.txt` first and follows RFC 9309 (longest-match; 4xx = no restrictions; 5xx/unreachable
  = assume disallow). `Crawl-delay` is honoured up to 30 s. The URL you type is always audited
  (like opening it in a browser); every URL discovered by the crawler obeys robots.txt.
* Rate-limited per host, response size capped (5 MB), retries with backoff on 429/502/503/504,
  redirects followed manually (max 10, chain recorded), same-domain only.

Only audit sites you own or have permission to crawl.

## Limits

It reads HTML and HTTP headers (plus rendered HTML with `--render`). It does not replace Google
Search Console, the Rich Results Test or Lighthouse; structured data is checked for syntax and for
types Google still supports, not property by property; a clean report does not guarantee ranking.
Some sites serve different content or block unknown bots (e.g. Wikipedia returns 403 for its sitemap
to this user agent); reports say when something could not be fetched.

## Develop

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy src
pytest                                  # unit tests use saved HTML fixtures (tests/fixtures)
SEO_AUDIT_INTEGRATION=1 pytest -m integration   # live-network tests
python tools/gen_checks_doc.py          # regenerate docs/CHECKS.md
```

Add a check by writing a function decorated with `@page_check(...)` or `@site_check(...)` in
`src/seo_audit/checks/`; see `checks/__init__.py` for the contract (return `None` = not applicable,
`[]` = passed, or a list of `finding(severity, found, why, fix, source)`). Third-party packages can
register checks through the `seo_audit.checks` entry-point group.

Layout: `fetcher.py` (HTTP) -> `parser.py` (HTML) -> `checks/` (rules) -> `score.py` -> `reporters/`.

## Licence

No licence has been chosen yet; until the repository owner adds one, all rights are reserved.
