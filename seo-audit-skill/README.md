# SEO Audit (agent skill)

Ask your coding agent to audit a page or a small site and get a prioritised list of fixes, each with
**what was found, why it matters, how to fix it and a link to the primary source** (Google Search
Central, web.dev, MDN, RFCs). Built to stay correct in 2026: it checks what Google's documentation says
matters, and leaves out advice that is obsolete or a myth.

## What you can ask

- "Audit the SEO of https://example.com/pricing"
- "Why isn't this page being indexed?" (noindex, robots.txt, canonical, redirects, 404s)
- "Check my robots.txt and sitemap. Are GPTBot and ClaudeBot blocked?"
- "Crawl the first 10 pages of my site and tell me the biggest problems"
- "Is my structured data valid, and does Google still show it?"

## What it checks (50 findings across 7 areas)

Crawling and indexing (status codes, redirect chains, soft 404s, robots.txt, meta robots and
X-Robots-Tag, canonicals, sitemaps) - content (title, meta description, headings) - links and images -
structured data (JSON-LD, with Google's 2023-2025 rich-result removals) - social, language, hreflang,
viewport - security hygiene (HTTPS, mixed content, headers) - AI crawlers and `llms.txt`.
The full list with explanations is in `references/checks.md`.

## What makes it different

- **Every finding cites a primary source.** No "SEO rules of thumb".
- **Honest about what is debated.** Google states its Search does not use `llms.txt`; the skill reports
  it as a fact about your site and never as a ranking win.
- **No obsolete advice.** No meta keywords, keyword density, 60-character title rule, FAQ-schema push or
  FID. A long title is an `info`, not an error.
- **Severity you can trust.** Critical = blocks crawling/indexing or breaks the page. Security headers,
  Open Graph and `lang` are never more than `info` because they are not ranking factors.
- **Transparent score.** 100 minus 15 per critical check and 5 per warning check; the formula is printed.
- **Polite.** Identifies itself, waits between requests, obeys robots.txt, caps crawls (default 10 pages,
  hard cap 100).
- **No API keys, no installs.** Python 3.9+ standard library only. The only network traffic goes to the
  site you ask it to audit.

## Example output

```
# SEO audit: https://en.wikipedia.org/wiki/Search_engine_optimization

Score 75/100 (critical -15, warning -5, info 0 per distinct check; a prioritisation aid, not a Google metric).
0 critical, 5 warning, 6 info.

- [WARNING] img-alt-missing: 2 of 15 image(s) have no alt attribute.
  - Fix: Add alt text; use alt="" only for purely decorative images.
  - Source: <https://developers.google.com/search/docs/appearance/google-images>
- [WARNING] meta-description-present: No meta description.
  - Fix: Add a unique 1-2 sentence <meta name="description">. There is no length limit.
  - Source: <https://developers.google.com/search/docs/appearance/snippet>
- [WARNING] viewport-config: Viewport uses a fixed width (1120px).
  - Fix: Use width=device-width, initial-scale=1 and responsive CSS.
- [INFO] jsonld-types: Structured data types: Article, ImageObject, Organization.
```

Your agent turns this into a written report, adding the "why it matters" explanation for each finding.

## JavaScript-heavy sites

The scripts read the HTML the server sends. If a page is built in the browser, the skill detects the
empty shell (`js-shell-detected`) and tells you the results describe the shell. Your agent can then
fetch the rendered HTML with a browser or scraping tool if you have one connected, and audit that
instead. Paid tools are used only after the agent has told you what they cost.

## Limits

- Raw HTML and HTTP headers only (plus rendered HTML you supply).
- No field Core Web Vitals, backlinks, keyword research or rank tracking.
- Structured data is checked for syntax and for types Google still supports, not property by property.
- A clean report does not guarantee rankings or indexing. Some servers answer differently to unknown
  bots; the report says when something could not be fetched.
- Audit only sites you own or have permission to test.
