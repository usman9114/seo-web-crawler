"""URL helpers and the primary-source links cited by findings (see RESEARCH.md)."""

from __future__ import annotations

from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit

_G = "https://developers.google.com/search/docs"

SRC = {
    "robots_txt": f"{_G}/crawling-indexing/robots/robots_txt",
    "robots_meta": f"{_G}/crawling-indexing/robots-meta-tag",
    "canonical": f"{_G}/crawling-indexing/consolidate-duplicate-urls",
    "status": f"{_G}/crawling-indexing/http-network-errors",
    "redirects": f"{_G}/crawling-indexing/301-redirects",
    "sitemap": f"{_G}/crawling-indexing/sitemaps/build-sitemap",
    "js": f"{_G}/crawling-indexing/javascript/javascript-seo-basics",
    "title": f"{_G}/appearance/title-link",
    "snippet": f"{_G}/appearance/snippet",
    "starter": f"{_G}/fundamentals/seo-starter-guide",
    "links": f"{_G}/crawling-indexing/links-crawlable",
    "images": f"{_G}/appearance/google-images",
    "spam": f"{_G}/essentials/spam-policies",
    "page_exp": f"{_G}/appearance/page-experience",
    "mobile_first": f"{_G}/crawling-indexing/mobile/mobile-sites-mobile-first-indexing",
    "sd_policies": f"{_G}/appearance/structured-data/sd-policies",
    "sd_gallery": f"{_G}/appearance/structured-data/search-gallery",
    "faq_howto": "https://developers.google.com/search/blog/2023/08/howto-faq-changes",
    "sd_2025": "https://developers.google.com/search/blog/2025/06/simplifying-search-results",
    "sitelinks_box": "https://developers.google.com/search/blog/2024/10/sitelinks-search-box",
    "hreflang": f"{_G}/specialty/international/localized-versions",
    "ai_features": f"{_G}/fundamentals/ai-optimization-guide",
    "crawlers": "https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers",
    "vitals": "https://web.dev/articles/vitals",
    "inp": "https://web.dev/blog/inp-cwv-launch",
    "lcp": "https://web.dev/articles/optimize-lcp",
    "lazy": "https://web.dev/articles/browser-level-image-lazy-loading",
    "mixed": "https://web.dev/articles/what-is-mixed-content",
    "psi": "https://developers.google.com/speed/docs/insights/v5/get-started",
    "og": "https://ogp.me/",
    "lang": "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/lang",
    "viewport": "https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/meta/name/viewport",
    "hsts": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security",
    "nosniff": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options",
    "csp": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy",
    "xfo": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options",
    "xxss": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-XSS-Protection",
    "referrer": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy",
    "rfc9309": "https://www.rfc-editor.org/rfc/rfc9309",
    "llms": "https://llmstxt.org/",
    "openai_bots": "https://developers.openai.com/api/docs/bots",
    "anthropic_bots": "https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler",
    "perplexity_bots": "https://docs.perplexity.ai/docs/resources/perplexity-crawlers",
    "apple_bots": "https://support.apple.com/en-us/119829",
    "schemaorg": "https://schema.org/docs/gs.html",
}  # fmt: skip


def normalize_url(url: str, base: str | None = None) -> str:
    """Absolute, fragment-free, lower-cased scheme/host, default port removed, '/' path."""
    if base:
        url = urljoin(base, url)
    url, _ = urldefrag(url.strip())
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    port = p.port
    netloc = host if port in (None, 80, 443) else f"{host}:{port}"
    return urlunsplit((p.scheme.lower(), netloc, p.path or "/", p.query, ""))


def same_site(url: str, host: str) -> bool:
    """Same host, ignoring a leading ``www.`` (the crawl is same-domain only)."""
    h = (urlsplit(url).hostname or "").lower()
    base = host.split(":")[0].lower()
    return h.removeprefix("www.") == base.removeprefix("www.")


def is_crawlable_href(href: str | None) -> bool:
    if not href:
        return False
    h = href.strip().lower()
    return not h.startswith(("#", "javascript:", "mailto:", "tel:", "data:", "sms:", "ftp:"))
