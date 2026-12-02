# Before / after on the same three pages

*Run on 2026-12-02. "Before" = the original 2017 code, unmodified (`docs/baseline/run_original.py`
loads it from git); "after" = v2 (`docs/after/`). "Ground truth" = an independent script
(`docs/baseline/ground_truth.txt`).*

## Headline

| | v1 (2017) | v2 |
|---|---|---|
| Runs end to end | **No.** `main.py` on the default branch is truncated (SyntaxError); even the intact part crashed in the PageSpeed step on all three pages (`JSONDecodeError`, the v1 API is gone) | Yes, all three pages, exit code 0 |
| Social share counts | Always `0` (the Facebook and Twitter endpoints it calls were retired) | Removed |
| Google PageSpeed | Crashed (HTTP 404 from the v1 endpoint) | Optional `--psi`, v5 API, field data (LCP/INP/CLS) |
| Evidence for each finding | None | Source link + "why it matters" on each |
| Treats debatable advice as fact | Yes (meta keywords, stop words, 60-char titles, 140-char descriptions) | No: not checked, or `info`/**DEBATED** |
| JavaScript pages | Sees an empty shell, says "Missing H1" | Detects the shell; `--render` audits the real DOM |
| Overall result | A wall of text | Score 0-100 + deduction table + JSON/Markdown/HTML |

## Page by page

### https://example.com/

| v1 said | Verdict | v2 says |
|---|---|---|
| "Keyword not Found in Title" (keyword supplied: `example`) | Title is "Example Domain": a literal substring check, no longer a recommendation Google makes | `keyword-usage` is optional and info-only |
| "Found 1 stop words in your title: ['example']" | Wrong: "example" is not a stop word, and Google does not penalise stop words | Not checked |
| "Warning: Metadata keywords tag does not exist" | Meta keywords are ignored by Google (Search Central) | Not checked |
| "Metadata description tag does not exist" | **Correct** (ground truth: none) | warning `meta-description-present` |
| "Missing H1 tags" | **Correct** (ground truth: h1 = 0) | warning `h1-present` |
| Facebook/Twitter counts 0 | Meaningless | Removed |
| PageSpeed crashed | | n/a |
| (not checked) | | warning: `http://example.com/` does not redirect to HTTPS (true: it returns 200 over HTTP) |
| (not checked) | | info: no canonical, no Open Graph, no structured data, no `robots.txt` (HTTP 404, which Google treats as "no restrictions") |

Score **85/100**: [`docs/after/after_example.com.md`](after/after_example.com.md).

### https://en.wikipedia.org/wiki/Search_engine_optimization

| v1 said | Verdict | v2 says |
|---|---|---|
| "3 images found with missing alt tags" | Inaccurate: v1 only looked at the 8 images inside links (the page has 16); ground truth has 2 `<img>` with no `alt` attribute and 6 with a deliberate empty `alt=""` | warning: 2 of 15 images have no `alt` |
| "Total 339 links found with missing title tags" | Not an SEO issue: the `title` attribute on links is not a ranking signal | Not checked |
| "Anchor text contains generic text: article" | Plausible, partial | warning: 3 links use generic text such as "article" |
| "Missing meta description" | **Correct** (ground truth: none) | warning |
| "Found H1 and H2" | Correct | passes |
| (not checked) | | warning: 2 links without any text/aria-label/alt |
| (not checked) | | warning: viewport is `width=1120` (fixed width, as served to a desktop user agent) |
| (not checked) | | info: JSON-LD types found (Article, ImageObject, Organization); `og:image`/`og:url` missing; `javascript:` link; AI-crawler status table; sitemap declared in robots.txt returns HTTP 403 to this user agent |

Score **75/100**: [`docs/after/after_wikipedia_seo.md`](after/after_wikipedia_seo.md).

### https://todomvc.com/examples/react/dist/ (JavaScript-rendered app)

| v1 said | Verdict | v2 says |
|---|---|---|
| "Description is too short (less than 140 characters)" | There is no minimum length (Google: snippets are generated, no length limit) | Not checked |
| "Missing H1 tags" | True of the **raw HTML** but false for what a browser/Googlebot sees after rendering | Raw: only an `info` ("empty JavaScript app shell, may exist once rendered") plus info `js-shell-detected`; **rendered** (`--render`): the `<h1>` is found, no note |
| "1 links found with missing title tags" | Not an SEO issue | Not checked |

Both runs score **100/100**, but the raw-HTML report says plainly that it describes an empty shell
(14 visible words); the rendered run sees 116 words and the real DOM:
[`raw`](after/after_todomvc_react_raw.md), [`rendered`](after/after_todomvc_react_rendered.md).
(An earlier iteration reported the missing H1 on the raw shell as a warning (95/100); testing the agent
skill showed that was a probable false positive, so it was downgraded. See `TESTING.md`.)

## What v2 does *not* claim

* It does not say pages with a "good" score will rank; Google publishes no such score.
* 3 pages is a smoke test, not a benchmark. The wider test matrix for the agent-skill build is in
  [`TESTING.md`](../TESTING.md).
