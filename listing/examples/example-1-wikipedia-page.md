# SEO audit: https://en.wikipedia.org/wiki/Search_engine_optimization

Score **75/100** (critical -15, warning -5, info 0 per distinct check; a prioritisation aid, not a Google metric). 0 critical, 5 warning, 6 info.

- **[WARNING] img-alt-missing**: 2 of 15 image(s) have no alt attribute, e.g. //thumb.wikimedia.org/wikipedia/commons/thumb/f/fb/PageRanks-Example.svg/250px-P.
  - Fix: Add alt text; use alt="" only for purely decorative images.
  - Source: <https://developers.google.com/search/docs/appearance/google-images>
- **[WARNING] link-empty**: 2 link(s) have no text, aria-label or image alt.
  - Fix: Add descriptive text or an aria-label.
  - Source: <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>
- **[WARNING] link-text-generic**: 3 link(s) use generic text such as 'click here'/'read more'.
  - Fix: Describe the destination in the link text.
  - Source: <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>
- **[WARNING] meta-description-present**: No meta description.
  - Fix: Add a unique 1-2 sentence <meta name="description">. There is no length limit.
  - Source: <https://developers.google.com/search/docs/appearance/snippet>
- **[WARNING] viewport-config**: Viewport uses a fixed width (1120px).
  - Fix: Use width=device-width, initial-scale=1 and responsive CSS.
  - Source: <https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/meta/name/viewport>
- **[INFO] jsonld-types**: Structured data types: Article, ImageObject, Organization.
  - Fix: Make sure each type matches visible content; validate in the Rich Results Test.
  - Source: <https://developers.google.com/search/docs/appearance/structured-data/sd-policies>
- **[INFO] link-not-crawlable**: 1 link(s) use javascript: URLs.
  - Fix: Use real <a href> URLs so crawlers can follow them.
  - Source: <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>
- **[INFO] nofollow-internal**: 1 internal link(s) are rel=nofollow.
  - Fix: Use nofollow only for links you don't trust; remove it on your own pages.
  - Source: <https://developers.google.com/search/docs/crawling-indexing/links-crawlable>
- **[INFO] og-required**: Open Graph tag(s) missing: og:image, og:url.
  - Fix: Add them for link previews (not a Google ranking factor).
  - Source: <https://ogp.me/>
- **[INFO] security-headers**: Missing recommended header(s): Referrer-Policy.
  - Fix: Add at your server/CDN; start CSP in report-only mode.
  - Source: <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy>
- **[INFO] twitter-card**: No twitter:card meta tag.
  - Fix: Add <meta name="twitter:card" content="summary_large_image"> for X previews.
  - Source: <https://ogp.me/>
