# Changelog

All notable changes to this project. Format follows [Keep a Changelog](https://keepachangelog.com/).

## [2.0.0] - 2026-12-02

A ground-up rewrite. The 2017 script (`main.py`) did not run any more: the file was truncated
(SyntaxError), and its social-share and Google-checker calls pointed at endpoints that now return
404/400/301. See `AUDIT.md` for the evidence and `RESEARCH.md` for the primary sources behind every
check.

### Added
- Python 3.11+ package `seo_audit` (`src/` layout, `pyproject.toml`, type hints, ruff, mypy, pytest).
- Separate layers: `fetcher` (httpx; timeouts, retries with backoff, per-host rate limiting,
  redirect-chain capture, response-size cap), `parser` (stdlib HTML parser), `checks/` (pluggable
  registry, 56 checks), `score`, `reporters/` (JSON, Markdown, HTML).
- Every finding carries id, severity (critical / warning / info), what was found, why it matters,
  how to fix it, and a primary-source link. Contested items are marked **DEBATED** and never
  affect the score.
- Polite crawler: honest User-Agent, robots.txt compliance (RFC 9309 longest-match, 4xx = no
  restrictions, 5xx = assume disallow), Crawl-delay, rate limit, depth and page limits (hard cap 500).
- Optional extras: JS rendering with Playwright (`--render`), Core Web Vitals field data from
  PageSpeed Insights v5 (`--psi`), broken-link check (`--check-links`), sitemap seeding (`--use-sitemap`).
- Checks for: status/redirects/soft-404, robots.txt, meta robots + X-Robots-Tag, canonicals,
  sitemaps, titles, descriptions, headings, links, images, JSON-LD (incl. Google's 2023-2025
  rich-result removals), Open Graph, `lang`/hreflang, viewport, HTTPS/mixed content/HSTS/headers,
  AI-crawler rules and `llms.txt`.
- Transparent 0-100 score with a per-check deduction table in every report.
- GitHub Actions CI: lint + format + mypy, tests on Python 3.11-3.13, optional live integration job.

- `seo-audit-skill/`: the checks repackaged as an Agent Skill (three standalone stdlib scripts that pass
  JSON through stdin/stdout, `SKILL.md`, `references/checks.md`), tested in a real agent on 9 site
  situations (see `TESTING.md`).
- A missing `<h1>` on an empty JavaScript app shell is `info`, not `warning`; `img-lazy-first` is `info`
  (it is a heuristic for the LCP element).

- `--out` pointing at an existing directory with a single `--format` now writes `seo-audit.<ext>` there instead of crashing.

### Removed (and why - see `AUDIT.md`)
- Meta keywords, keyword-density and stop-word analysis, fixed title/description length limits,
  word-count targets and heading-order-as-ranking checks: Google's documentation says none of these
  are ranking factors.
- Facebook/Twitter share counters and the PageSpeed v1 call: the APIs are gone.
- Dependency on `requests==2.18.4`, `BeautifulSoup`, `validators`, PyCharm `.idea/` files.

### Changed
- Checks that are only security or social hygiene (HSTS, CSP, Open Graph, `X-Frame-Options`) are
  reported as **info** and do not cost score: they are not Google ranking factors.
