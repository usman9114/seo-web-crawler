# AUDIT — seo-web-crawler v1 (baseline before modernisation)

Audit date: 2026-12-02. Scope: every tracked file in the repo at `master` (`9c4ffe9`).
Evidence lives in [`docs/baseline/`](docs/baseline/). SEO claims cite primary sources; the full list with
quotes and dates is in [RESEARCH.md](RESEARCH.md).

## 0. Headline findings

1. **The shipped program does not run.** `main.py` on `master` is cut off mid-statement at line 191
   (`fb_share_count = `). `python main.py` fails with `SyntaxError: invalid syntax`. The 2023 commit that
   rewrote the file (`7642714`, "added readme.md") truncated it, so there is no `main()` and no entry point.
   The last runnable version is the 2017 initial commit. The README describes features (social counts, PageSpeed)
   that the truncated file no longer contains.
2. **Two of the nine advertised features cannot work any more.** The PageSpeed call uses the `v1` API, which now
   returns HTTP 404. The social-share call is answered with an error by Facebook's endpoint and a `301` by the
   second service. Both failures are swallowed by `except: pass`, so the tool prints "0 shares, 0 tweets", which is
   false data, not "no data".
3. **Most of the SEO rules encode folklore, not Google's guidance** (title ≤ 60 chars as a hard rule, stop-word removal,
   meta keywords, 140–255-char descriptions, `title` attribute on every link). Google's own docs contradict them; see §3.
4. **Almost everything a 2026 audit needs is absent**: robots.txt, canonical, noindex/X-Robots-Tag, status codes and
   redirects, sitemap, structured data, Open Graph, hreflang, viewport, HTTPS/security headers, Core Web Vitals, AI crawlers.
5. **Repo hygiene**: no tests, no packaging, no licence, no CI, no `.gitignore`, IDE files committed
   (they include a local machine path containing a person's name — removed from tracking in v2).
6. The default branch is `master`, not `main`. All v2 work is on `v2-modernisation`; `master` is untouched.

## 1. Code quality

| Area | Finding | Severity |
|---|---|---|
| Runs at all | `SyntaxError` on `master`; no entry point (see §0.1) | Critical |
| Python version | IDE metadata pins Python 3.5.4 (2017); code now uses f-strings (3.6+). No `requires-python`. | High |
| Dependencies | `beautifulsoup4`, `requests`, `validators` — no `requirements.txt`/`pyproject.toml`, no pins, installed from a README line. `json`/`re` fine; `requests` is imported but `urllib` does the page fetch (two HTTP stacks). | High |
| Known CVEs | Nothing is pinned, so a fresh install gets current versions. For the versions current when the code was written (`requests==2.18.4`, `beautifulsoup4==4.6.0`, `validators==0.12.1`) `pip-audit` reports **10 advisories, all in `requests`** (PYSEC-2018-28, PYSEC-2023-74, PYSEC-2026-1872/1873/2275; fixes in 2.20.0–2.33.0). `--no-deps` was used, so transitive packages (e.g. `urllib3`) were not covered. | Medium |
| Structure | One file, no package; functions mix computing, printing and returning; numbering printed twice ("7.0", "7.0"). Dead code: the `try/except KeyError` around `.get()` can never fire; `title` list in `analyze_a_tags` is built and never used. | Medium |
| Error handling | `exit()` inside `is_valid_url` (kills the host process if used as a library); only `HTTPError` is caught — `URLError`, `TimeoutError`, SSL errors, `UnicodeError` crash; `fetch_page` returns `None` and every `analyze_*` then dies with `AttributeError`. | High |
| Timeouts | `urlopen()` has **no timeout** (can hang forever); `requests.get` calls (v1 social/PSI) also have none. | High |
| Fragile I/O | `open('stopwords.txt')` is relative to the current directory, so the tool fails when run from anywhere else. Each stop word is interpolated into a regex without `re.escape`. | Medium |
| Tests | None. | High |
| Typing / lint | No type hints, no linter config. | Low |
| Logging | `print()` only; no verbosity control; results are not returned as data so nothing can consume them (no JSON). | Medium |
| Packaging | None (no `pyproject.toml`, no entry point, no licence file). | High |
| Secrets/privacy | `.idea/` is committed; `misc.xml`/`workspace.xml` contain a local Windows path with a real name. | Medium |

## 2. Crawling behaviour

| Question | v1 behaviour |
|---|---|
| Respects robots.txt? | **No.** It never fetches it. (The README's "Responsible crawling" note, added later, is not implemented.) |
| Rate limiting | A single `sleep(1)` after the one fetch. Meaningless for a single page, nothing for a crawl. |
| User-Agent | Spoofs `Mozilla/5.0` — a bare browser string that hides who is crawling. Not identifiable, not polite. |
| Redirects | `urllib` follows them silently; the final URL, hop count and chain are never reported. |
| Encodings | Passes raw bytes to BeautifulSoup, which sniffs the encoding. Acceptable, but the declared `Content-Type` charset is ignored and non-HTML responses (PDF, JSON, images) are parsed as HTML. |
| Non-200 responses | Only `HTTPError` (4xx/5xx) is caught, printed, and then crashes the analysis. A `200` soft-404, `3xx` chains, `429`, and `5xx` are not analysed — and status codes are an SEO finding in their own right. |
| JavaScript pages | **Not handled.** The tool sees only the HTML sent by the server. On the JS-rendered TodoMVC page this produces confident but wrong output (see §4). |
| Size/time limits | None. A multi-hundred-MB response is read fully into memory. |
| Site crawl | Single URL only; no link following, no depth/page limits, no same-domain guard. |

## 3. SEO logic, check by check

Verdicts: **Keep**, **Fix**, **Remove**. Sources are in RESEARCH.md; quotes below are from Google Search Central pages
fetched on 2026-12-02.

| # | v1 check | Verdict | Why |
|---|---|---|---|
| 1 | **Title length < 60 chars** as pass/fail | **Fix** → advisory | Google: "there's no limit on how long a `<title>` element can be, the title link is truncated … as needed, typically to fit the device width." A character count is a rough proxy for pixel width, not a rule. Missing/empty/duplicate titles are real issues. |
| 1b | Keyword in title | **Fix** | Logic bug: `keyword in title_text` is case-sensitive while the keyword is casefolded, so `"todo"` is "not found" in `"TodoMVC: React"` (see §4). Keyword is also not a thing Google documents as a pass/fail test. Keep as an optional info check, case-insensitive. |
| 2 | **Stop words in title** | **Remove** | No Google guidance says to strip stop words; titles should be "descriptive and concise". The list is also wrong for the job — it contains content words (`example`, `first`, `new`, `best`, `better`), so a page titled "Example Domain" is flagged. |
| 3 | Image alt text | **Fix** | Bug: only images *inside `<a>` tags* are examined (first `<img>` per anchor). On Wikipedia 8 of 16 images were never looked at. `alt=""` (valid for decorative images) is reported the same as a missing attribute. Google: "Add descriptive alt text to the image". |
| 3b | Keyword in alt text | **Remove** | Encourages stuffing; Google's alt guidance is "descriptive", not keyword placement. |
| 4 | Meta description 140–255 chars | **Fix** → advisory | Google: "There's no limit on how long a meta description can be" and it is only sometimes used for the snippet. Fixed bounds are folklore. Bug: the keyword check only runs if length is in range (if/elif chain). Match on `name="description"` is case-sensitive, so `name="Description"` is missed. |
| 5 | **Meta keywords** | **Remove** | Google: "Google Search doesn't use the keywords meta tag." Telling users to add or fix it is wrong advice. |
| 6 | H1 and H2 presence | **Fix** | Requiring an H2 is arbitrary; empty H1s and multiple H1s are not examined. Google: heading order "doesn't matter … from Google Search perspective" (it does matter for screen readers). Keep an H1 presence check (title-link source) and an accessibility-flavoured outline check as info. |
| 7 | Missing `title` attribute on links | **Remove** | The `title` attribute is not documented as an SEO signal. It flagged **339 links** on one Wikipedia page — pure noise. |
| 7b | Generic anchor text ("click here", "page", "article") | **Keep/Fix** | Anchor text guidance is real ("Write good link text"). Three words is too few, comparison is whitespace/case fragile, and in the 2017 file `.strip` was never *called* so it never fired. |
| 8 | Facebook share count / Twitter tweet count | **Remove** | Dead/unauthenticated endpoints (see §0.2); share counts are not a ranking signal Google documents. |
| 9 | PageSpeed Insights via `pagespeedonline/v1` | **Remove, then re-add as v5** | v1 returns 404. v5 still exists and returns CrUX field data (LCP, **INP**, CLS) — FID was retired as a Core Web Vital in March 2024. |

**Missing entirely** (all checked in v2): HTTP status & redirect chain; `robots.txt` fetch + whether the URL is allowed;
meta robots / `X-Robots-Tag` / noindex conflicts; `rel=canonical`; sitemap discovery; `<html lang>`; hreflang;
viewport; Open Graph / Twitter cards; JSON-LD parse + type review; HTTPS and mixed content; security headers;
image dimensions/lazy-loading; thin-content signals; internal link graph and broken links; AI-crawler directives and
`llms.txt` reporting.

## 4. v1 run on three public pages

The original code was run unmodified through `docs/baseline/run_original.py` (it loads lines 1–186 of `master:main.py`
and the two truncated network features from the 2017 commit). Raw outputs: `docs/baseline/before_*.txt`.
Independent ground truth: `docs/baseline/ground_truth.txt`.

| Page | What v1 said | What is actually true / what it missed |
|---|---|---|
| `https://example.com/` | "Keyword not found in title" for keyword *example* in "Example Domain" (case bug); "stop word found: example"; "Missing H1"; PSI **crashed** (`JSONDecodeError`); "0 FB shares, 0 tweets". | Title *does* contain the keyword. The stop-word hit is a false positive from the content-word list. No meta description (reported correctly). Missed: `robots.txt` is a 404, no canonical, no Open Graph, no sitemap. Page has a viewport and `lang="en"` — v1 cannot tell. |
| `https://en.wikipedia.org/wiki/Search_engine_optimization` | "3 images with missing alt tags"; "339 links missing `title` attributes"; "generic anchor text: article"; "0 FB shares/0 tweets"; PSI crashed. | Only the 8 images inside links were examined (page has 16). Real alt problems: **2 images with no `alt` attribute**; 6 have `alt=""` (decorative — fine). 339 title-attribute "warnings" are noise. Missed: canonical present, `Article` JSON-LD present, only `og:title`/`og:type` (no `og:image`/`og:description`), no Twitter card, viewport fixed at `width=1120` (not responsive), 12 lazy-loaded images, HSTS present, CSP present, no `meta description`. |
| `https://todomvc.com/examples/react/dist/` | "Missing H1"; "description too short (less than 140)" for a 27-char description; "keyword *todo* not found in title" for "TodoMVC: React" (case bug); PSI crashed. | **JavaScript-rendered page**: the server HTML contains ~86 characters of text; v1 inspects only that shell, so its H1/body verdicts describe the empty shell, not what users or Googlebot see after rendering. 140-char "too short" has no basis in Google's guidance. Missed: no canonical, no robots.txt (404), no OG. |

Summary of v1 accuracy on these pages: **false positives** — stop word "example", title-keyword case bug (×2),
339 `title`-attribute warnings, "description too short"; **false data** — "0 shares/0 tweets" (×3);
**crashes** — the PageSpeed step crashed with `JSONDecodeError` on all three pages
(`docs/baseline/before_*.txt`, last line of each); **real misses** — everything listed in §3 "Missing entirely".

## 5. Prioritised outcome list

### Keep (rewritten, not copied)
- Title presence/emptiness, meta description presence, H1 presence, image alt presence, generic anchor text — as *advisory* checks with sources.
- The idea of a readable console report and a keyword option (keyword checks become opt-in `info`).

### Fix
- Image alt: all `<img>` elements; treat `alt=""` as decorative-OK; flag missing attribute.
- Length checks → advisory only, with the Google quote explaining why; never a pass/fail "rule".
- Case-insensitive matching, case-insensitive `name=` lookups, `re.escape`.
- Fetcher: timeouts, retries/backoff, identifiable User-Agent, redirect chain recording, content-type and size limits.
- Errors become findings (e.g. "page returned 503"), never crashes.

### Remove
- Stop-word check and `stopwords.txt`.
- Meta-keywords check.
- `title`-attribute-on-links check.
- Keyword-in-alt check.
- Facebook/Twitter share counters.
- PageSpeed `v1` call.
- `exit()` calls; `print()`-as-API; `.idea/`.

### Add
- Indexability: robots.txt, meta robots, X-Robots-Tag, canonical, noindex conflicts, status codes, redirect chains, sitemap discovery.
- Content/structure: title, description, headings, thin-content signal (word count as a *signal*, not a rule), duplicate titles/descriptions across a crawl, internal links, broken links.
- Structured data: JSON-LD extraction/validation, types compared against Google's *current* gallery (FAQ/HowTo removed from rich results; see RESEARCH.md).
- Social: Open Graph, Twitter/X cards.  International: `lang`, hreflang reciprocity.
- Mobile/performance: viewport, image dimensions/lazy-load/`fetchpriority`, optional PageSpeed Insights **v5** (INP, not FID).
- Security: HTTPS, mixed content, headers (HSTS, CSP, `X-Content-Type-Options`, Referrer-Policy; legacy `X-XSS-Protection`/`X-Frame-Options` called out as obsolete).
- AI search: AI-crawler user-agent rules in robots.txt; `llms.txt` **reported honestly** (Google states its Search ignores it).
- Engineering: package layout, `pyproject.toml`, `httpx`, typed checks returning `Finding` objects, JSON/Markdown/HTML reporters, tests with HTML fixtures, CI.
