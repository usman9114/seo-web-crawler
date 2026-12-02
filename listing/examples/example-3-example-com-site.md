# Site checks: https://example.com

- **[WARNING] https-redirect**: http://example.com/ does not redirect to HTTPS.
  - Fix: 301-redirect every http:// URL to its https:// equivalent.
  - Source: <https://developers.google.com/search/docs/appearance/page-experience>
- **[INFO] ai-crawler-rules**: AI crawler status from robots.txt: GPTBot: allowed (no rule); OAI-SearchBot: allowed (no rule); ChatGPT-User: allowed (no rule); ClaudeBot: allowed (no rule); Claude-SearchBot: allowed (no rule); Claude-User: allowed (no rule); Google-Extended: allowed (no rule); PerplexityBot: allowed (no rule); Perplexity-User: allowed (no rule); Applebot: allowed (no rule); Applebot-Extended: allowed (no rule).
  - Fix: Training bots (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended), search bots (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Applebot) and user fetchers are separate tokens; blocking is a business choice, not an error.
  - Source: <https://developers.openai.com/api/docs/bots>
- **[INFO] llms-txt**: /llms.txt is not present.
  - Fix: DEBATED: Google says its Search does not use llms.txt and it neither helps nor harms rankings. Publish one only for agent/developer tooling.
  - Source: <https://developers.google.com/search/docs/fundamentals/ai-optimization-guide>
- **[INFO] robots-txt**: No robots.txt (HTTP 404).
  - Fix: Optional: add one with a Sitemap: line. Google treats 4xx as 'no restrictions'.
  - Source: <https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt>
- **[INFO] sitemap-discovered**: No sitemap found in robots.txt or at /sitemap.xml.
  - Fix: Optional for small, well-linked sites; helpful for large/new ones. Publish one and add a Sitemap: line to robots.txt.
  - Source: <https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap>

