# SEO audit: https://example.com/

Score **90/100** (critical -15, warning -5, info 0 per distinct check; a prioritisation aid, not a Google metric). 0 critical, 2 warning, 6 info.

- **[WARNING] h1-present**: No <h1> in the HTML.
  - Fix: Add one <h1> naming the page's main topic (if the page is JavaScript-rendered, audit the rendered HTML).
  - Source: <https://developers.google.com/search/docs/appearance/title-link>
- **[WARNING] meta-description-present**: No meta description.
  - Fix: Add a unique 1-2 sentence <meta name="description">. There is no length limit.
  - Source: <https://developers.google.com/search/docs/appearance/snippet>
- **[INFO] canonical-present**: No rel=canonical link.
  - Fix: Add <link rel="canonical" href="https://..."> with the preferred absolute URL.
  - Source: <https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls>
- **[INFO] hsts**: No Strict-Transport-Security header.
  - Fix: Send Strict-Transport-Security: max-age=<seconds> (security hygiene, not a ranking factor).
  - Source: <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security>
- **[INFO] jsonld-types**: No JSON-LD found.
  - Fix: Optional. Add JSON-LD only for types in Google's gallery that match visible content.
  - Source: <https://developers.google.com/search/docs/appearance/structured-data/search-gallery>
- **[INFO] og-required**: Open Graph tag(s) missing: og:title, og:type, og:image, og:url.
  - Fix: Add them for link previews (not a Google ranking factor).
  - Source: <https://ogp.me/>
- **[INFO] security-headers**: Missing recommended header(s): X-Content-Type-Options: nosniff, Content-Security-Policy, Referrer-Policy.
  - Fix: Add at your server/CDN; start CSP in report-only mode.
  - Source: <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy>
- **[INFO] twitter-card**: No twitter:card meta tag.
  - Fix: Add <meta name="twitter:card" content="summary_large_image"> for X previews.
  - Source: <https://ogp.me/>
