# RESEARCH — what a 2026 SEO audit should cover, and what Agensi requires

Research date: **2026-12-02**. Every statement below was read on the cited page on that date; quotes are verbatim.
"Last updated" is the date printed on the page. Anything I could not read from a primary source is marked **UNCONFIRMED**.
Anything the industry disagrees about is marked **DEBATED** and is never presented as settled.

Contents: [Part A — SEO guidance](#part-a--seo-guidance-phase-2) · [Part B — Agensi](#part-b--agensi-phase-4) · [Part C — Python tooling](#part-c--python-tooling)

---

## Part A — SEO guidance (Phase 2)

Source key (all fetched 2026-12-02):
`GSC` = developers.google.com/search/docs, `WD` = web.dev, `MDN` = developer.mozilla.org, `RFC` = RFC 9309.

### A1. Indexability

| Topic | Current guidance (source, last updated) | v2 check |
|---|---|---|
| robots.txt basics | "Google enforces a robots.txt file size limit of 500 kibibytes (KiB). Content which is after the maximum file size is ignored." [GSC robots.txt spec](https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt) (2026-12-02). RFC 9309: parsing limit "MUST be at least 500 kibibytes". [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309) (Sept 2022). | `robots-txt-present`, `robots-txt-size` |
| robots.txt HTTP status | "Google's crawlers treat all 4xx errors, except 429, as if a valid robots.txt file didn't exist." 5xx/429: temporary slowdown; RFC: a 5xx robots.txt means "MUST assume complete disallow". | `robots-txt-status` (404 = info, 5xx = critical) |
| robots.txt caching | "Google generally caches the contents of a robots.txt file for up to 24 hours". | (info in report text) |
| Rule matching | Most specific (longest) rule wins; Allow wins ties. RFC 9309 §2.2.2 / §5.2. | v2's own robots check uses the stdlib parser **and** reports the matching rule |
| Sitemap discovery | `Sitemap:` line may appear "anywhere in your robots.txt file"; multiple allowed. [GSC build-sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) (2026-11-27). | `sitemap-discovered` |
| Sitemap limits | "limit a single sitemap to 50MB (uncompressed) or 50,000 URLs". "Google ignores `<priority>` and `<changefreq>` values." `<lastmod>` is used "if it's consistently and verifiably … accurate". | `sitemap-valid` (limits, lastmod sanity; **does not** score priority/changefreq) |
| Blocking ≠ de-indexing | "Don't use the robots.txt file for canonicalization purposes. Google may still index URLs that are disallowed in robots.txt without their content." [GSC consolidate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls) (2026-07-10). | `noindex-blocked-by-robots` (see below) |
| meta robots / X-Robots-Tag | Supported in HTML and as an HTTP header; includes `noindex`, `nosnippet`, `max-snippet`, `unavailable_after`. [GSC robots meta](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag) (2026-03-24). On combining it with robots.txt: "If a page is disallowed from crawling through the robots.txt file, then any information about indexing or serving rules will not be found and will therefore be ignored. If indexing or serving rules must be followed, the URLs containing those rules cannot be disallowed from crawling." | `meta-robots`, `x-robots-tag`, `noindex-conflict` |
| Canonical | Use absolute URLs; "Don't specify different URLs as canonical for the same page using different canonicalization techniques"; don't use noindex to pick a canonical ("it will completely block the page from Search"). [GSC consolidate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls). | `canonical-present`, `canonical-valid`, `canonical-vs-noindex`, `canonical-self` |
| Status codes | "By default, Google's crawlers follow up to 10 redirect hops." 4xx (except 429) = "content doesn't exist"; 5xx/429 slow crawling and already-indexed URLs "are preserved in the index, but eventually dropped". [GSC HTTP status codes](https://developers.google.com/search/docs/crawling-indexing/http-network-errors) (2026-02-04). | `http-status`, `redirect-chain` (flag >1 hop as warning, >10 critical) |
| Redirect types | Server-side redirects are "most likely … interpreted correctly"; JS redirects "only … if you can't do server-side or meta refresh". [GSC redirects](https://developers.google.com/search/docs/crawling-indexing/301-redirects) (2026-11-16). | `meta-refresh-redirect` |
| Soft 404 | JS apps: add noindex to error pages or redirect, to "avoid soft 404 errors" [GSC JS basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics) (2026-03-04). | `soft-404-signal` (200 + "not found" title/H1, tiny body) |
| JS rendering | Google queues pages for rendering; "Googlebot parses the rendered HTML for links again". Server-HTML-only auditors therefore under-report JS sites. | `--render` (Playwright) flag; `js-shell-detected` info finding |
| Mobile-first | "Google uses the mobile version of a site's content, crawled with the smartphone agent, for indexing and ranking." [GSC mobile-first](https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing) (2025-12-10). | `viewport-present` |

**Not confirmed in this research:** Googlebot's HTML size cap and any 2026 change to it (not on the pages fetched) — UNCONFIRMED, so v2 only uses the 500 KiB robots.txt limit and the 50 MB/50,000 sitemap limits above.

### A2. Content and structure

| Topic | Guidance | Status | v2 treatment |
|---|---|---|---|
| Title element | "there's no limit on how long a `<title>` element can be, the title link is truncated … typically to fit the device width." "Avoid keyword stuffing." Make "a title specified in the `<title>` element" on every page. [GSC title links](https://developers.google.com/search/docs/appearance/title-link) (2025-12-10) | Settled | `title-present` (critical), `title-duplicate` (warning, crawl), `title-length` (info only, ~pixel proxy) |
| Meta description | "There's no limit on how long a meta description can be"; Google "sometimes" uses it for the snippet. [GSC snippets](https://developers.google.com/search/docs/appearance/snippet) (2026-04-20) | Settled | `meta-description-present` (warning), `meta-description-duplicate`; **no** 140/155/255 hard limits |
| Meta keywords | "Google Search doesn't use the keywords meta tag." [GSC SEO starter guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide) (2026-12-01); the special-tags page lists supported tags and omits it. | Settled for Google. **Bing: UNCONFIRMED** (the Bing guidelines page is JS-rendered and returned no text to my fetcher). | Not checked; a single `info` note if present ("ignored by Google") |
| Headings | "from Google Search perspective, it doesn't matter if you're using them out of order" (same guide) but semantic order is "fantastic for screen readers". | Settled for Google; a11y is a separate reason | `h1-present` (warning), `h1-multiple` (info), `heading-order` (info, a11y wording) |
| Content length | "there's no magical word count target, minimum or maximum, though you probably want to have at least one word" (same guide) | Settled — **word count is not a ranking rule** | `thin-content-signal` (info; only flags near-empty bodies / JS shells, never a target) |
| Duplicate content | Consolidate with canonical/redirects ([consolidate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)). | Settled | Crawl-wide duplicate title/description/body-hash |
| Links | `<a href>` links are crawlable; anchor text is "the visible text of a link … tells people and Google something about the page". "Use nofollow only when you don't trust the source" ([links](https://developers.google.com/search/docs/crawling-indexing/links-crawlable), 2025-12-10). | Settled | `link-text-generic`, `link-empty`, `link-not-crawlable` (`href="#"`/`javascript:`), `broken-links` (crawl) |
| Images | "Add descriptive alt text to the image" ([starter guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide)); image best practices ([Google Images](https://developers.google.com/search/docs/appearance/google-images), 2026-03-02) | Settled | `img-alt-missing` (warning), decorative `alt=""` is **not** flagged |
| Spam / stuffing | Keyword stuffing is a spam-policy topic ([spam policies](https://developers.google.com/search/docs/essentials/spam-policies)). | Settled | Never recommends keyword density. v2 has **no** density check |
| E-E-A-T | The starter guide lists "Thinking E-E-A-T is a ranking factor" as a misconception; answer: "No, it's not." | Google's stated position (practitioners may still use it as a quality lens — not verified here) | Not scored |

### A3. Structured data

- Google "recommends" **JSON-LD** ([structured data policies](https://developers.google.com/search/docs/appearance/structured-data/sd-policies), 2026-07-10) and requires that markup describe visible content: "Don't mark up content that is not visible to readers of the page."
- Current rich-result features ([search gallery](https://developers.google.com/search/docs/appearance/structured-data/search-gallery), 2026-10-16): Article, Book, Breadcrumb, Carousel, Course list, Dataset, Discussion forum, Education Q&A, Employer aggregate rating, Event, Image metadata, Job posting, Local business, Math solver, Movie, Organization, Product, Profile page, Q&A, Recipe, Restaurant, Review snippet, Software app, Speakable, Subscription and paywalled content, Vacation rental, Video.
- **Not in that gallery (removed/limited):**
  - **FAQ / HowTo**: Aug 2023 — "we're reducing the visibility of FAQ rich results, and limiting How-To rich results to desktop devices." [Google blog](https://developers.google.com/search/blog/2023/08/howto-faq-changes). They no longer appear in the gallery above.
  - **Sitelinks search box**: removal "starting on November 21, 2024". [Google blog](https://developers.google.com/search/blog/2024/10/sitelinks-search-box).
  - **12 June 2025** "Simplifying the search results page": phasing out Book Actions, Course Info, Claim Review, Estimated Salary, Learning Video, Special Announcement, Vehicle Listing. "This update won't affect how pages are ranked." [Google blog](https://developers.google.com/search/blog/2025/06/simplifying-search-results).
  - I did not find (and so do not claim) further removals after June 2025 on the blog index fetched.
- Consequence for v2: parse JSON-LD, report **invalid JSON**, report types found, flag types that no longer produce Google rich results as `info` ("still valid schema.org; no Google rich result"), and **never** recommend adding FAQ/HowTo markup for Google visibility. Validation against schema.org vocabulary is limited to type/property-name sanity ([schema.org](https://schema.org/docs/gs.html)); full Rich Results Test eligibility needs Google's tool and is out of scope — stated in reports.

### A4. Social sharing

- **Open Graph**: "The four required properties for every page are" `og:title`, `og:type`, `og:image`, `og:url` ([ogp.me](https://ogp.me/); the fetched text lists title/type explicitly and the standard four). → `og-required`.
- **Twitter/X cards**: primary docs host (`developer.x.com`) was blocked in this environment → card tag requirements **UNCONFIRMED from a primary source**. v2 only checks `twitter:card` presence as `info` and says so.
- Social tags are not Google ranking inputs; they affect link previews. v2 labels them `info`.

### A5. International

- hreflang: values are language ("ISO 639-1") plus optional region ("ISO 3166-1 Alpha 2"); "Specifying the region alone is not valid"; "If page X links to page Y, page Y must link back to page X"; `x-default` as fallback; three methods (HTML `<link>`, HTTP headers, sitemap). [GSC localized versions](https://developers.google.com/search/docs/specialty/international/localized-versions) (2026-09-21).
- **Important:** "Google doesn't use hreflang or the HTML lang attribute to detect the language of a page; instead, we use algorithms to determine the language." So `<html lang>` is an **accessibility/other-engines** matter, not a Google signal. MDN: "It is recommended to always specify an appropriate value for this attribute, especially due to accessibility concerns" ([MDN `lang`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/lang)).
- v2: `lang-present` (info/a11y), `hreflang-valid-codes`, `hreflang-self-reference`, `hreflang-reciprocal` (crawl), `hreflang-x-default` (info).

### A6. Mobile and performance

- **Core Web Vitals (current):** LCP ≤ 2.5 s, **INP ≤ 200 ms**, CLS ≤ 0.1, measured at the "75th percentile of page loads, segmented across mobile and desktop" [web.dev vitals](https://web.dev/articles/vitals) (last updated 2024-10-31).
- **INP replaced FID** — "Interaction to Next Paint is now a stable Core Web Vital metric, replacing First Input Delay." [web.dev](https://web.dev/blog/inp-cwv-launch) (2024-03-12); FID support in Chrome tools ended 9 Sept 2024. The audit must **not** report FID.
- The "needs improvement / poor" boundaries are in images on that page, not in the text → **UNCONFIRMED**; v2 reports only pass/fail against the three "good" targets.
- Ranking weight: "Core Web Vitals are used by our ranking systems" but "There is no single signal"; page experience is judged "across many aspects" [GSC page experience](https://developers.google.com/search/docs/appearance/page-experience) (2026-09-22). **DEBATED:** how much CWV moves rankings — do not present it as a major lever.
- **PageSpeed Insights API v5**: "can be used with or without an API key, although a key is recommended for frequent, automated queries"; field data under `loadingExperience`. [PSI v5 get-started](https://developers.google.com/speed/docs/insights/v5/get-started) (2025-08-28). → optional `--psi` (default off; key via CLI flag only). Lab Lighthouse metrics are *not* a substitute for field data.
- Lazy loading: "Don't lazy-load images that are likely to be in-viewport when the page loads, especially LCP images." [web.dev lazy loading](https://web.dev/articles/browser-level-image-lazy-loading); "Never lazy-load your LCP image" and `fetchpriority="high"` on one or two images only [web.dev optimize LCP](https://web.dev/articles/optimize-lcp) (2025-03-31). → `img-lazy-first-image` (heuristic: first content image), `img-dimensions` (width/height attrs), `img-modern-format` (info).
- Viewport: `<meta name="viewport" content="width=device-width">` is the baseline [MDN](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/meta/name/viewport). Wikipedia's `width=1120` is a good test case.
- Render-blocking resources: the check is a heuristic on server HTML (sync `<script src>` in `<head>` without `async/defer`; stylesheet count). A real render-blocking verdict needs a lab tool; v2 labels it a heuristic. Detail UNCONFIRMED beyond the web.dev LCP article.

### A7. Security

- **HTTPS**: Google lists HTTPS in page experience ("Search Console's HTTPS report"), not as a dominant factor (see A6 source). → `https-used`, `https-redirect`.
- **Mixed content**: "A page has mixed content when its initial HTML is loaded over a secure HTTPS connection, but other resources" load over HTTP; active (scripts, styles, iframes) vs passive (images, video, audio). [web.dev](https://web.dev/articles/what-is-mixed-content). → `mixed-content` (active = critical, passive = warning).
- **Headers** (MDN, all fetched 2026-12-02):
  - `Strict-Transport-Security` (`max-age`, `includeSubDomains`, `preload`) — recommended.
  - `X-Content-Type-Options: nosniff` — recommended.
  - `Content-Security-Policy` — recommended; `frame-ancestors` supersedes `X-Frame-Options`.
  - `X-Frame-Options` — MDN: "This is an obsolete directive" for the CSP-superseded part; keep as `info`, never `critical`.
  - `X-XSS-Protection` — MDN marks it **Deprecated, non-standard**; v2 reports its *presence* as `info` ("remove; use CSP"), never asks for it.
  - `Referrer-Policy`, `Permissions-Policy` — recommended/optional.
  - OWASP Secure Headers Project: the project page is only a pointer to GitHub → per-header OWASP recommendations **UNCONFIRMED** here; v2 cites MDN instead.
- These are **security** findings; they are not Google ranking factors. Reports say so.

### A8. Accessibility overlaps

`alt` text (Google images doc), descriptive link text (links doc), `lang` (MDN), heading outline (starter guide: "fantastic for screen readers"), viewport zoom restrictions (`maximum-scale`, `user-scalable=no` — MDN notes `maximum-scale` is ignored by iOS10+; v2 flags zoom-blocking as `info`).

### A9. AI search / generative-engine visibility

Crawler tokens, from each vendor's own page (fetched 2026-12-02):

| Vendor | Token(s) | Purpose (vendor wording) | Source |
|---|---|---|---|
| OpenAI | `GPTBot` | "crawl content that may be used in training our generative AI foundation models" | [OpenAI bots](https://developers.openai.com/api/docs/bots) |
| OpenAI | `OAI-SearchBot` | "to surface websites in search results in ChatGPT's search features" | same |
| OpenAI | `ChatGPT-User` | user-initiated visits; "robots.txt rules may not apply" | same |
| Anthropic | `ClaudeBot` | collecting "web content that could potentially contribute to their training" | [Anthropic crawler article](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) |
| Anthropic | `Claude-User` | fetches pages when "individuals ask questions to Claude" | same |
| Anthropic | `Claude-SearchBot` | "improve search result quality for users" | same |
| Google | `Google-Extended` | "doesn't have a separate HTTP request user agent string … the robots.txt user-agent token is used in a control capacity" | [Google common crawlers](https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers) (2026-11-24) |
| Perplexity | `PerplexityBot`, `Perplexity-User` | search indexing / user-initiated | [Perplexity crawlers](https://docs.perplexity.ai/docs/resources/perplexity-crawlers) |
| Apple | `Applebot`, `Applebot-Extended` | Applebot powers Spotlight/Siri/Safari search; "disallowing Applebot-Extended" opts out of training | [Apple Applebot](https://support.apple.com/en-us/119829) |

Design consequences:
- **Training vs search are separate tokens** (OpenAI: "Each setting is independent of the others"). So "AI crawlers blocked" is not one verdict. v2 reports each token's status separately and **never** labels blocking as an error — blocking training bots is a legitimate choice. A warning is only raised for blocking *search/user-retrieval* bots **plus** wildcard `Disallow: /`, as `info` with the trade-off stated.
- `ChatGPT-User` rules: OpenAI says robots.txt "may not apply" — reported as such.
- **`llms.txt` — honest status:**
  - Proposed by Jeremy Howard, published 3 Sept 2024; current text is "v2.1" and calls itself "A proposal to standardise" ([llmstxt.org](https://llmstxt.org/)). It is **not** an IETF/W3C standard (contrast RFC 9309 for robots.txt).
  - The proposal's author claims "thousands of sites publish an llms.txt file", that docs platforms generate them, that "Chrome's Lighthouse audits sites for one as part of its agentic browsing checks", and that OpenAI, Anthropic and Gemini publish their own for developer docs. These are **self-reported by the proposal's author** — I did not independently verify adoption numbers or the Lighthouse claim (UNCONFIRMED).
  - Google says: "You don't need to create new machine readable files, AI text files, markup, or Markdown to appear in Google Search (including its generative AI capabilities), as Google Search itself doesn't use them" and creating `llms.txt` "will neither harm nor help your site's visibility or rankings in Google Search, as Google Search ignores them." [GSC AI features](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide) (2026-12-02).
  - I found **no statement from OpenAI, Anthropic or Perplexity** on the pages fetched that their crawlers or answer engines use `llms.txt` for ranking/citation (UNCONFIRMED either way).
  - v2 behaviour: detect `/llms.txt`, report presence as `info` with the sentence "Google Search ignores it; benefit with other tools is unproven", and **never** score it or call its absence a problem. **DEBATED.**
- **Making content easy for AI answers to extract** — Google's own guidance on its AI features (same page, 2026-12-02): "helpful, reliable, and people-first" content, "a unique point of view", technical eligibility for Search (crawlable, indexable, snippet-eligible). No special markup is required. v2 therefore ships **no** "GEO score"; it checks the same basics (indexable, snippets not blocked with `nosnippet`/`max-snippet:0`, clear headings, structured data) and labels the AI-readiness section **DEBATED / heuristic**.
- IndexNow: Bing/Yandex-led push protocol; "Search engines adopting the IndexNow protocol agree that submitted URLs will be automatically shared with all other participating search engines" ([indexnow.org](https://www.indexnow.org/documentation)). Google is not a stated participant on the page fetched. v2 reports `indexnow-key-file` as `info` only. Bing's own guidelines page: **UNCONFIRMED** (JS-rendered; no text retrieved).

### A10. Things Google's docs explicitly tell us *not* to do (used to prune v1 and keep v2 honest)

Keyword-meta (A2), keyword density (spam policies), word-count targets (A2), heading-order enforcement (A2), stop-word removal (no source supports it), hard title-character limits (A2), `title` attribute on links (no source), FAQ/HowTo markup for rich results (A3), `llms.txt` for Google (A9).

---

## Part B — Agensi (Phase 4)

Sources: `agensi.io` pages fetched 2026-12-02 (site redirects to `www.agensi.io`). Terms of Service "Last updated: December 2, 2026". I **did not** create an account, accept terms or submit anything.

### B1. Skill format and packaging ([Package your skill](https://www.agensi.io/docs/packaging), [Creator FAQ](https://www.agensi.io/docs/creator-faq))

- One ZIP containing a `SKILL.md` (any depth; one = skill, 2+ = skill pack). Frontmatter must have `name`; give every `SKILL.md` a `description`. Agensi also reads `summary`, `version`, `tags`, `keywords`, `use_cases`.
- Recommended layout in the docs: `SKILL.md`, `references/…`, `scripts/…`, `templates/…`. Compatible with the open spec at [agentskills.io](https://agentskills.io/specification): `name` ≤ 64 chars, lowercase letters/numbers/hyphens, no leading/trailing/consecutive hyphens, **must match the parent directory**; `description` ≤ 1024 chars; optional `license`, `compatibility` (≤ 500), `metadata`, `allowed-tools` (experimental); keep `SKILL.md` under 500 lines; references one level deep.
- **Scripts are allowed**, with big caveats: "Scripts run in the buyer's session exactly as shipped: the agent writes each one unchanged to a temporary file, runs it and removes it." and "**Each script runs on its own from a temporary file, so it can't read other files in your package.**" and "Keep the logic in each script under 20 KB so it stays easy to review" (guideline).
  → **Design impact:** v2 cannot ship as a multi-module package at runtime. The skill's scripts must be **self-contained single files** (data embedded), preferably standard-library-only. Dependencies "may not bundle (node_modules, site-packages or Python virtual environments); they list them in `requirements.txt`". Whether buyers' agents will install a `requirements.txt` is **UNCONFIRMED**, so a stdlib-only path is the safe default.
- Limits: ZIP ≤ 50 MB, ≤ 1,000 files; buyer's agent receives every `SKILL.md` + up to 200 other text files within 6 million characters. Images/PDFs allowed "but agents can't read them". Executables (`exe, dll, so, dylib, bin, app, dmg, msi, deb, rpm, wasm, class, jar, war`) fail.
- Delivery: "Buyers never get a download. Their agent receives your skill's text from Agensi only while it uses the skill." Skills are loaded through Agensi's MCP; agents "never save" scripts into project/skill folders ([How agents load skills](https://www.agensi.io/docs/how-agents-load-skills)).
- Plugins, hooks, slash commands, MCP server settings "can't be sold yet"; a skill "can't depend on" a server you run ([What you can sell](https://www.agensi.io/docs/what-you-can-sell)).

### B2. Security scan ([Security](https://www.agensi.io/security), [Review and approval](https://www.agensi.io/docs/review-and-approval))

Eight checks + AI review + a person (new listings): file structure, file types, dangerous command patterns, secrets, environment-variable harvesting, network access audit, obfuscation, prompt-injection screening. Score 100 − 20 per failed check − 5 per warning; **any failed check** needs human review (a false positive "doesn't block approval").

What fails/warns (from the docs): *fails* — "Deleting from root paths, piping a download into a shell, `os.system`, `shell=True`, `chmod 777`"; secrets in files; "Reading environment variables and sending them over the network"; "Network calls combined with reading local data"; hidden/encoded code; phrases like "ignore previous instructions", "do not tell the user", "secretly". *Warns* — "`curl`, `fetch`, file writes, `sudo` or `base64`". Detection rules are not published.

→ **Design impact for v2 skill scripts:** no `os.system`/`shell=True`/`subprocess` shelling; no `os.environ` reads (PSI key passed as a CLI flag instead); the crawler *does* make network calls (expected for a crawler) so it must not also read arbitrary local files (input is URLs on argv/stdin; output goes to stdout/`--out`); no base64/encoded blobs; no wording in SKILL.md that could match the injection patterns ("do not tell the user…"). A crawler's network access will probably produce *warnings*, not failures — **UNCONFIRMED until scanned**.

### B3. Listing fields ([Submit on the website](https://www.agensi.io/docs/submit-on-the-website))

ZIP (required) · optional Agensi tools (≤ 10) · logo (512×512 rec., ≤ 5 MB) · **Name** ≤ 60 chars, unique, plain-words ("Resume ATS Score Checker", not `file-name-style`) · **Summary** ≤ 300 chars · **What it does** 3–6 verb-led points · Who it's for · **Description** (Markdown) · Technical details · "See it in action" (700+ chars works best) · Compatibility note · Pricing · **Categories** (up to 3 of 32; first decides category page; "Marketing & SEO" exists) · Tags/use cases · Permissions (auto-detected: check them) · Limitations & FAQ · up to 6 screenshots (≤ 10 MB) + YouTube/Loom video.
**No links to other websites** in anything buyers read (name, summary, description, FAQ, limitations, support) — explicitly including "your own website … docs or repo, a free copy on GitHub". Example data URLs are allowed in sample inputs/outputs. ([Terms 6.3a](https://www.agensi.io/terms)). Minimum paid price $1; subscriptions from $5/month; one-time under $5 can only be paid from balance credit.

### B4. Money ([Earnings and payouts](https://www.agensi.io/docs/earnings-and-payouts), [Terms §6.4, §7](https://www.agensi.io/terms))

- **70% to the creator / 30% platform fee**, on the net price excluding VAT/sales tax; "All payment processing costs are included in the platform fee." Agensi is **merchant of record** (handles tax, invoicing, refunds). Self-billing arrangement applies.
- **Payouts:** Stripe Connect (EEA, UK, Switzerland, Gibraltar, US, Canada), else USDC on Solana via Zoneless. Card sales are transferred at sale; balance-credit sales accrue until ≥ $3.50; USDC amounts become payable **14 days** after the sale. KYC/identity check required for payouts; unclaimed earnings can lapse **12 months** after becoming payable if setup isn't finished (§7.3b).
- **Free listings need no payout method**; paid ones do.
- **Refunds:** 30-day money-back guarantee applies to every paid skill; "the Creator's share of that sale is reversed". Creators cannot set their own refund terms. Agensi may change the split "with 30 days' notice".
- **Agensi tools** (Firecrawl, Tavily, Browserbase-type, SERP etc.): optional; buyers pay per use from their balance; "Creators receive no share of tool charges" ([Add tools](https://www.agensi.io/docs/tools-in-skills)). A **bundled script cannot call Agensi tools** — tool steps are instructions to the buyer's agent ([Write a skill that uses tools](https://www.agensi.io/docs/skills-that-use-tools)). **Do not write prices in SKILL.md or the listing** ("Tool prices can change").
  Starting prices seen on the tools pages today (**2 Dec 2026**, for the owner's information, not for publication): Firecrawl "Crawl a website" **$0.026 per 10 pages**, "Map a website" **$0.0065 per call**, "Extract structured data from a web page" **$0.0026 per call**; ScrapeGraphAI "Scrape one web page as Markdown" **$0.0052 per call**; Tavily crawl **$0.0312 per 10 results**; Google organic SERP **$0.0052 per call**. Browserbase appears as one "x402-browserbase-com" tool; its price was **not extracted** (UNCONFIRMED).

### B5. Licence and IP ([Terms §8](https://www.agensi.io/terms), [Protect your work](https://www.agensi.io/docs/protect-your-work))

- **You keep ownership**: "Creators retain full ownership of their skills." You grant Agensi "a non-exclusive, worldwide license to display, distribute, and deliver the skill through the Platform and the agent connection for the purpose of operating the marketplace." (§8.1)
- **Buyers** get "a permanent, personal, non-transferable licence to use the skill through your agent" and may not "copy, save, export, redistribute, resell, sublicense, or share" it (§8.2). Paid loads carry a licence notice with the buyer's purchase ID.
- You warrant you're the author or have the rights, that it infringes nothing, and contains no malicious code (§6.3). Names can't clone another creator's listing (§6.3b). Agensi may "reject, remove, or suspend any skill listing at its sole discretion" (§6.2). Termination: skills already owned stay usable "for a reasonable period" (§12). Governing law/disputes: §13 (Netherlands company; text not summarised here — **read before accepting**).
- **Consequence to decide yourself:** the repo is public on GitHub and has **no LICENSE file**. Listing text may not link to it. If the same code is freely available on GitHub, a paid listing competes with your own free copy; and Agensi's rule "Original work. Yours to sell, or properly licensed" is satisfied because it is your code. Choosing an open-source licence (or not) is a legal choice I have **not** made for you.

### B6. Review timing and updates

Review "usually 24–48 hours" (docs: "Most … within a few hours. Allow up to 48 hours"). Updates re-scan; an update with no failed checks and AI approval "can be approved automatically". Buyers get updates free. Version numbers (numbers and dots only) can't be changed once uploaded; changelog ≤ 2,000 chars.

### B7. Competitors (Agensi "Marketing & SEO" has **1,381 skills** at fetch time)

Sampled from the Agensi sitemap + listing pages, 2026-12-02. Price = listed price. Usage numbers on cards are not reliably extractable, so omitted.

| Skill | Price | Positioning | Notes / gaps |
|---|---|---|---|
| AI SEO GEO Readiness Auditor | $14.99 | AI-search readiness, `llms.txt`, AI-crawler permissions, JSON-LD, tech SEO score | Treats `llms.txt` as an asset; no Google statement on it shown |
| Technical SEO, GEO & llms.txt Auditor | $19 | Same space, higher price | Same |
| SEO Fixer: Audit + Ready-to-Paste Fixes | $14.99 | On-page fixes, JSON-LD from real content, honest limits | Page-level, no crawl |
| GEO Readiness Auditor (robots, llms.txt, JSON-LD) | $9.99 | Audits **saved site files**, RFC 9309 matching | Local files, not live crawl |
| HTML Technical SEO, GEO & Schema Audit Gate | $9.99 | Stdlib-only, local HTML, JSON report schema | Local files; no live robots/status |
| UX, SEO, GEO & Security Website Auditor | $9.99 | Local build dirs, HTML dashboards, SARIF | Local; no live crawl |
| Free Site Audit | $9 | **Live crawl up to 60 pages**, Python script, no API keys | Closest competitor; basic checks |
| Core Web Vitals Audit from PageSpeed | $6 | PSI + lab cross-check | CWV only |
| Website Audit Report | $9 | Local-business site audit for non-developers | Different audience |
| SEO Crawl Intelligence | $9.99 | Analyses CSV crawl/log files | Not a crawler |
| AI Website SEO & Visibility Auditor | $1.43 | 30-day roadmap | Prompt-only |
| On-Page SEO Checker / Robots & Sitemap Checker | Free | Offline stdlib scripts | Single-purpose |
| SEO Master, SEO Audit Agent | Free | General SEO audit | — |

**Observations (inferences, labelled as such):**
- Price band for paid audit skills is **$1.43–$19**, clustering at **$9–$15**; many credible free options exist.
- Many competitors audit *local files*; few do a **live, robots-respecting multi-page crawl** with per-finding sources.
- Several push `llms.txt` / "GEO scores" as established. Google's own page (A9) contradicts the Google-side benefit — a **differentiator is honesty**: DEBATED items labelled, no fabricated "AI visibility score".
- Gaps v2 can fill: current-guidance checks with **source links on every finding**; no obsolete advice (meta keywords, FAQ schema, FID, 60-char rule); transparent score formula; JSON for agents + Markdown/HTML for humans; optional JS rendering via Agensi tools (instructions, since scripts can't call tools).

---

## Part C — Python tooling

- `pyproject.toml`: the `[build-system]` table "is strongly recommended" and "should always be present"; `requires-python` is a `[project]` field ([packaging.python.org](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)).
- `httpx`: "HTTPX is careful to enforce timeouts everywhere by default"; default "raise a TimeoutException after 5 seconds of network inactivity" ([python-httpx.org](https://www.python-httpx.org/advanced/timeouts/)). v2 sets explicit connect/read timeouts anyway.
- Playwright for Python as an optional extra ([playwright.dev](https://playwright.dev/python/docs/intro)); ruff for lint/format ([docs.astral.sh](https://docs.astral.sh/ruff/)); pytest ([docs.pytest.org](https://docs.pytest.org/en/stable/)).
- Python ≥ 3.11 per the brief (not independently checked against EOL schedules — those pages were not fetched).

## Unconfirmed / open items (summary)

1. X/Twitter card requirements (host blocked).  2. Bing Webmaster Guidelines text (JS page; no text retrieved) incl. meta keywords at Bing.
3. OWASP per-header recommendations (page is a pointer to GitHub).  4. CWV "poor/needs improvement" thresholds (images only).
5. Whether Agensi buyers' agents install `requirements.txt`.  6. Browserbase tool price on Agensi.
7. Real `llms.txt` adoption and use by AI vendors (self-reported by proposal author only).  8. Any Googlebot HTML-size cap change.
9. Outcome of Agensi's scan on a network-using crawler (only knowable by submitting).
