# SEO audit: https://example.com/this-page-does-not-exist

Score **85/100** (critical -15, warning -5, info 0 per distinct check; a prioritisation aid, not a Google metric). 1 critical, 0 warning, 2 info.

- **[CRITICAL] http-status**: Client error: HTTP 404.
  - Fix: Restore the page, or 301-redirect to the closest equivalent; remove internal links to it.
  - Source: <https://developers.google.com/search/docs/crawling-indexing/http-network-errors>
- **[INFO] hsts**: No Strict-Transport-Security header.
  - Fix: Send Strict-Transport-Security: max-age=<seconds> (security hygiene, not a ranking factor).
  - Source: <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security>
- **[INFO] security-headers**: Missing recommended header(s): X-Content-Type-Options: nosniff, Content-Security-Policy, Referrer-Policy.
  - Fix: Add at your server/CDN; start CSP in report-only mode.
  - Source: <https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy>
