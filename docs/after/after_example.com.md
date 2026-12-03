# SEO audit: https://example.com/

- **Score:** 85/100 (needs work)
- **Findings:** 0 critical, 3 warning, 11 info
- **Pages audited:** 1 (raw HTML, no JavaScript executed)
- **Run:** 2026-12-02T22:58:51+00:00 UTC

## How the score works

Score = 100 minus deductions. Critical findings deduct 15 points, warnings 5, info 0. A site-wide problem deducts the full amount; a per-page problem deducts the amount multiplied by the share of audited pages affected. Each check is counted once, at its worst severity. Debated checks never deduct. Floor 0. This is a prioritisation aid, not a Google metric.

| Check | Severity | Scope | Pages affected | Points lost |
|---|---|---|---|---|
| `meta-description-present` | warning | page | 1/1 | -5.0 |
| `h1-present` | warning | page | 1/1 | -5.0 |
| `https-redirect` | warning | site | 1/1 | -5.0 |

## 🟠 Warning (3 checks)

### H1 heading (`h1-present`)

- **Found:** No <h1> in the HTML.
- **Why it matters:** Google uses 'the main visual title, heading elements, and other large and prominent text' when building title links; a clear main heading helps users and screen readers too.
- **Fix:** Add one <h1> that names the page's main topic. (If this is a JavaScript-rendered page, re-run with --render.)
- **Source:** <https://developers.google.com/search/docs/appearance/title-link>

### HTTP redirects to HTTPS (`https-redirect`)

- **Found:** http://example.com/ does not redirect to HTTPS.
- **Why it matters:** Two live versions of every URL split signals and leave visitors on an insecure connection.
- **Fix:** 301-redirect all http:// URLs to their https:// equivalents.
- **Source:** <https://developers.google.com/search/docs/appearance/page-experience>

### Meta description (`meta-description-present`)

- **Found:** No meta description.
- **Why it matters:** Google 'sometimes' uses the meta description for the snippet when it describes the page better than the page text, so a good one gives you control over the pitch.
- **Fix:** Add a unique 1-2 sentence <meta name="description"> summarising the page. There is no length limit.
- **Source:** <https://developers.google.com/search/docs/appearance/snippet>

## 🔵 Info (11 checks)

### AI crawler rules in robots.txt (`ai-crawler-rules`)

- **Found:** AI crawler status from robots.txt - GPTBot: allowed (no robots.txt); OAI-SearchBot: allowed (no robots.txt); ChatGPT-User: allowed (no robots.txt); ClaudeBot: allowed (no robots.txt); Claude-SearchBot: allowed (no robots.txt); Claude-User: allowed (no robots.txt); Google-Extended: allowed (no robots.txt); PerplexityBot: allowed (no robots.txt); Perplexity-User: allowed (no robots.txt); Applebot: allowed (no robots.txt); Applebot-Extended: allowed (no robots.txt).
- **Why it matters:** Training bots (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended), search bots (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Applebot) and user-initiated fetchers are separate tokens: each vendor says the settings are independent. Blocking is a business decision, not an error; blocking search bots can reduce visibility in those products.
- **Fix:** Decide per token. Example: allow OAI-SearchBot and Claude-SearchBot but disallow GPTBot and ClaudeBot to opt out of training only.
- **Source:** <https://developers.openai.com/api/docs/bots>

### Canonical link present (`canonical-present`)

- **Found:** No rel=canonical link found.
- **Why it matters:** Without a canonical, Google chooses one itself when URL variants (tracking parameters, http/https, www) show the same content.
- **Fix:** Add <link rel="canonical" href="https://…"> pointing to the preferred absolute URL.
- **Source:** <https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls>

### Strict-Transport-Security (`hsts`)

- **Found:** No Strict-Transport-Security header.
- **Why it matters:** HSTS tells browsers to use HTTPS only, preventing downgrade attacks and extra http→https redirects.
- **Fix:** Send Strict-Transport-Security: max-age=<seconds>; includeSubDomains once all subdomains support HTTPS.
- **Source:** <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security>

### Structured data types vs Google rich results (`jsonld-types`)

- **Found:** No structured data found.
- **Why it matters:** Not required. Structured data makes a page eligible for rich results for supported types, but Google does not guarantee they show.
- **Fix:** Add JSON-LD only for types in Google's gallery that match visible content (e.g. Article, Product, Organization, BreadcrumbList).
- **Source:** <https://developers.google.com/search/docs/appearance/structured-data/search-gallery>

### Target keyword placement (optional) (`keyword-usage`)

- **Found:** Keyword 'example' not found in: h1, meta description.
- **Why it matters:** Writing naturally with the words people search for helps users and search engines; Google also warns against stuffing.
- **Fix:** Use the phrase where it reads naturally. Never repeat it to hit a count.
- **Source:** <https://developers.google.com/search/docs/fundamentals/seo-starter-guide>

### llms.txt (status reported, not scored) (`llms-txt`) · **DEBATED**

- **Found:** /llms.txt is not present.
- **Why it matters:** DEBATED. llms.txt is a proposal (llmstxt.org), not a standard. Google states its Search 'doesn't use' such files and that creating one 'will neither harm nor help your site's visibility or rankings in Google Search'. Whether other AI products read it is not confirmed by their documentation reviewed for this tool.
- **Fix:** Optional. Publish one only if you want to help agent/developer tooling that reads it (e.g. documentation sites); don't expect SEO gains.
- **Source:** <https://developers.google.com/search/docs/fundamentals/ai-optimization-guide>

### Open Graph required properties (`og-required`)

- **Found:** Open Graph tag(s) missing: og:title, og:type, og:image, og:url.
- **Why it matters:** The Open Graph protocol lists title, type, image and url as the four required properties; link previews on social/chat apps use them. This does not affect Google rankings.
- **Fix:** Add the missing <meta property="og:…"> tags.
- **Source:** <https://ogp.me/>

### robots.txt (`robots-txt`)

- **Found:** No robots.txt (HTTP 404).
- **Why it matters:** That's allowed: Google treats 4xx as 'no crawl restrictions'. A robots.txt is the standard place to declare your Sitemap: line.
- **Fix:** Optional: add /robots.txt with a Sitemap: line.
- **Source:** <https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt>

### Basic security headers (`security-headers`)

- **Found:** Missing recommended header(s): X-Content-Type-Options: nosniff, Content-Security-Policy, Referrer-Policy.
- **Why it matters:** These harden the site against MIME sniffing, XSS/injection and referrer leakage. Security best practice - not a Google ranking factor.
- **Fix:** Add the headers at your web server/CDN. Start CSP in report-only mode.
- **Source:** <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options>

### Sitemap discovery (`sitemap-discovered`)

- **Found:** No sitemap found in robots.txt or at /sitemap.xml.
- **Why it matters:** Optional for small, well-linked sites (Google can usually discover linked pages itself), but a sitemap helps discovery on large, new or poorly linked sites.
- **Fix:** Publish an XML sitemap and add 'Sitemap: https://…/sitemap.xml' to robots.txt.
- **Source:** <https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap>

### Twitter/X card tag (`twitter-card`)

- **Found:** No twitter:card meta tag.
- **Why it matters:** X/Twitter uses twitter:card to pick the preview format (full requirements UNCONFIRMED: the official docs host was not reachable when this tool was researched). Not a ranking factor.
- **Fix:** Add <meta name="twitter:card" content="summary_large_image"> if you care about X previews.
- **Source:** <https://ogp.me/>

## ✅ Passed

`h1-multiple`, `http-status`, `https-used`, `img-alt-missing`, `img-dimensions`, `img-fetchpriority`, `img-modern-format`, `js-shell-detected`, `lang-present`, `legacy-security-headers`, `link-empty`, `link-not-crawlable`, `link-text-generic`, `meta-robots`, `mixed-content`, `nofollow-internal`, `noindex-conflict`, `redirect-chain`, `render-blocking-scripts`, `soft-404-signal`, `thin-content-signal`, `title-length`, `title-present`, `viewport-config`, `viewport-present`

## Limitations

This report reflects the HTML and HTTP headers fetched at audit time (plus JavaScript-rendered HTML only when --render was used). It does not replace Google Search Console, the Rich Results Test or Lighthouse, and a clean report does not guarantee ranking or indexing. Items marked DEBATED are not confirmed by the search engines' own documentation.
