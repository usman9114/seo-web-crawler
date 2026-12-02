# SEO audit: https://en.wikipedia.org/wiki/Search_engine_optimization

- **Score:** 75/100 (needs work)
- **Findings:** 0 critical, 5 warning, 10 info
- **Pages audited:** 1 (raw HTML, no JavaScript executed)
- **Run:** 2026-12-02T22:58:55+00:00 UTC

## How the score works

Score = 100 minus deductions. Critical findings deduct 15 points, warnings 5, info 0. A site-wide problem deducts the full amount; a per-page problem deducts the amount multiplied by the share of audited pages affected. Each check is counted once, at its worst severity. Debated checks never deduct. Floor 0. This is a prioritisation aid, not a Google metric.

| Check | Severity | Scope | Pages affected | Points lost |
|---|---|---|---|---|
| `meta-description-present` | warning | page | 1/1 | -5.0 |
| `link-text-generic` | warning | page | 1/1 | -5.0 |
| `link-empty` | warning | page | 1/1 | -5.0 |
| `img-alt-missing` | warning | page | 1/1 | -5.0 |
| `viewport-config` | warning | page | 1/1 | -5.0 |

## 🟠 Warning (5 checks)

### Image alt attributes (`img-alt-missing`)

- **Found:** 2 of 15 image(s) have no alt attribute.
- **Why it matters:** Google: 'Add descriptive alt text to the image'. Without the attribute, screen readers may read the file name and search engines lose context.
- **Fix:** Add a short descriptive alt to meaningful images; use alt="" for purely decorative ones.
- **Source:** <https://developers.google.com/search/docs/appearance/google-images>

### Links without text (`link-empty`)

- **Found:** 2 link(s) have no text, aria-label or image alt.
- **Why it matters:** Links without anchor text give crawlers and screen-reader users nothing to understand the target.
- **Fix:** Add visible text, an aria-label, or alt text on the linked image.
- **Source:** <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>

### Descriptive link text (`link-text-generic`)

- **Found:** 3 link(s) use generic text such as 'article'.
- **Why it matters:** Anchor text 'tells people and Google something about the page you're linking to'; generic text wastes that.
- **Fix:** Replace with text that describes the destination, e.g. 'pricing plans' instead of 'click here'.
- **Source:** <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>

### Meta description (`meta-description-present`)

- **Found:** No meta description.
- **Why it matters:** Google 'sometimes' uses the meta description for the snippet when it describes the page better than the page text, so a good one gives you control over the pitch.
- **Fix:** Add a unique 1-2 sentence <meta name="description"> summarising the page. There is no length limit.
- **Source:** <https://developers.google.com/search/docs/appearance/snippet>

### Viewport configuration (`viewport-config`)

- **Found:** Viewport uses a fixed width (1120px) instead of device-width.
- **Why it matters:** A fixed layout width is not responsive: phones scale the page down instead of using the available width.
- **Fix:** Use content="width=device-width, initial-scale=1" and responsive CSS.
- **Source:** <https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/meta/name/viewport>

## 🔵 Info (10 checks)

### AI crawler rules in robots.txt (`ai-crawler-rules`)

- **Found:** AI crawler status from robots.txt - GPTBot: partially restricted (via User-agent: *); OAI-SearchBot: partially restricted (via User-agent: *); ChatGPT-User: partially restricted (via User-agent: *); ClaudeBot: partially restricted (via User-agent: *); Claude-SearchBot: partially restricted (via User-agent: *); Claude-User: partially restricted (via User-agent: *); Google-Extended: partially restricted (via User-agent: *); PerplexityBot: partially restricted (via User-agent: *); Perplexity-User: partially restricted (via User-agent: *); Applebot: partially restricted (via User-agent: *); Applebot-Extended: partially restricted (via User-agent: *).
- **Why it matters:** Training bots (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended), search bots (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Applebot) and user-initiated fetchers are separate tokens: each vendor says the settings are independent. Blocking is a business decision, not an error; blocking search bots can reduce visibility in those products.
- **Fix:** Decide per token. Example: allow OAI-SearchBot and Claude-SearchBot but disallow GPTBot and ClaudeBot to opt out of training only.
- **Source:** <https://developers.openai.com/api/docs/bots>

### Structured data types vs Google rich results (`jsonld-types`)

- **Found:** Structured data types found: Article, ImageObject, Organization.
- **Why it matters:** For information: confirm each type matches visible page content (Google: 'Don't mark up content that is not visible to readers').
- **Fix:** Validate eligibility in Google's Rich Results Test; this audit checks syntax only.
- **Source:** <https://developers.google.com/search/docs/appearance/structured-data/sd-policies>

### Target keyword placement (optional) (`keyword-usage`)

- **Found:** Keyword 'seo' not found in: title, h1, meta description.
- **Why it matters:** Writing naturally with the words people search for helps users and search engines; Google also warns against stuffing.
- **Fix:** Use the phrase where it reads naturally. Never repeat it to hit a count.
- **Source:** <https://developers.google.com/search/docs/fundamentals/seo-starter-guide>

### Crawlable links (`link-not-crawlable`)

- **Found:** 1 link(s) use javascript: URLs instead of real hrefs.
- **Why it matters:** Google can only follow '<a href>' links with resolvable URLs.
- **Fix:** Use <a href="/real/url"> and enhance with JavaScript on top.
- **Source:** <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>

### llms.txt (status reported, not scored) (`llms-txt`) · **DEBATED**

- **Found:** /llms.txt is not present.
- **Why it matters:** DEBATED. llms.txt is a proposal (llmstxt.org), not a standard. Google states its Search 'doesn't use' such files and that creating one 'will neither harm nor help your site's visibility or rankings in Google Search'. Whether other AI products read it is not confirmed by their documentation reviewed for this tool.
- **Fix:** Optional. Publish one only if you want to help agent/developer tooling that reads it (e.g. documentation sites); don't expect SEO gains.
- **Source:** <https://developers.google.com/search/docs/fundamentals/ai-optimization-guide>

### nofollow on internal links (`nofollow-internal`)

- **Found:** 1 internal link(s) are rel=nofollow.
- **Why it matters:** Google says to use nofollow 'only when you don't trust the source'; on your own pages it just blocks signal flow.
- **Fix:** Remove nofollow from internal links unless there is a reason.
- **Source:** <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>

### Open Graph required properties (`og-required`)

- **Found:** Open Graph tag(s) missing: og:image, og:url.
- **Why it matters:** The Open Graph protocol lists title, type, image and url as the four required properties; link previews on social/chat apps use them. This does not affect Google rankings.
- **Fix:** Add the missing <meta property="og:…"> tags.
- **Source:** <https://ogp.me/>

### Basic security headers (`security-headers`)

- **Found:** Missing recommended header(s): Referrer-Policy.
- **Why it matters:** These harden the site against MIME sniffing, XSS/injection and referrer leakage. Security best practice - not a Google ranking factor.
- **Fix:** Add the headers at your web server/CDN. Start CSP in report-only mode.
- **Source:** <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy>

### Sitemap discovery (`sitemap-discovered`)

- **Found:** No sitemap found (declared in robots.txt but not fetchable by this tool: https://en.wikipedia.org/w/rest.php/site/v1/sitemap/0 -> HTTP 403). Some servers answer differently to unknown bots, so check it in a browser.
- **Why it matters:** Optional for small, well-linked sites (Google can usually discover linked pages itself), but a sitemap helps discovery on large, new or poorly linked sites.
- **Fix:** Publish an XML sitemap and add 'Sitemap: https://…/sitemap.xml' to robots.txt.
- **Source:** <https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap>

### Twitter/X card tag (`twitter-card`)

- **Found:** No twitter:card meta tag.
- **Why it matters:** X/Twitter uses twitter:card to pick the preview format (full requirements UNCONFIRMED: the official docs host was not reachable when this tool was researched). Not a ranking factor.
- **Fix:** Add <meta name="twitter:card" content="summary_large_image"> if you care about X previews.
- **Source:** <https://ogp.me/>

## ✅ Passed

`canonical-present`, `canonical-target`, `canonical-valid`, `h1-multiple`, `h1-present`, `heading-order`, `hsts`, `http-status`, `https-redirect`, `https-used`, `img-dimensions`, `img-fetchpriority`, `img-lazy-first`, `img-modern-format`, `internal-links`, `js-shell-detected`, `jsonld-context-type`, `jsonld-valid`, `lang-present`, `legacy-security-headers`, `meta-robots`, `mixed-content`, `noindex-conflict`, `redirect-chain`, `render-blocking-scripts`, `robots-blocks-googlebot`, `robots-txt`, `soft-404-signal`, `thin-content-signal`, `title-length`, `title-present`, `viewport-present`

## Limitations

This report reflects the HTML and HTTP headers fetched at audit time (plus JavaScript-rendered HTML only when --render was used). It does not replace Google Search Console, the Rich Results Test or Lighthouse, and a clean report does not guarantee ranking or indexing. Items marked DEBATED are not confirmed by the search engines' own documentation.
