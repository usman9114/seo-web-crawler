# Check reference: why each finding matters

Every finding printed by `audit_page.py` and `audit_site.py` has an `id`. Use this file to explain *why it matters* when you report a finding; the `fix` and `source` come with the finding itself.
Severity: **critical** = prevents crawling/indexing or breaks the page; **warning** = a real, fixable problem; **info** = advice, hygiene or a fact. Anything that is not a Google ranking factor is `info`.
Some checks emit several messages (listed below). Items marked DEBATED never change the score.

## Contents

- [Crawling & indexing](#crawling--indexing)
- [Content](#content)
- [Links & images](#links--images)
- [Structured data](#structured-data)
- [Social, language, mobile](#social-language-mobile)
- [Security (hygiene, not ranking factors)](#security-hygiene-not-ranking-factors)
- [AI search (debated or optional)](#ai-search-debated-or-optional)

## Crawling & indexing

### `http-status`
- A page that cannot be fetched cannot be crawled or indexed.
- Redirect problems stop crawlers from reaching content.
- 5xx and 429 make Google's crawlers slow down; already-indexed URLs are 'preserved in the index, but eventually dropped'.
- Rate limiting makes crawlers back off.
- All 4xx (except 429) tell Google the content doesn't exist, so the URL will not be indexed.
- A redirect without a target cannot be followed.

### `redirect-chain`
- Google's crawlers follow up to 10 hops; beyond that the URL is not reached.
- Permanent redirects show the new target in search results; temporary ones may keep the old URL.
- Each hop adds latency and risks signal loss; Google follows at most 10.

### `redirect-temporary`
- Permanent redirects show the new target in search results; temporary ones may keep the old URL.

### `soft-404-signal`
- Error pages served as 200 are 'soft 404s': they waste crawl budget and can pollute the index.

### `js-shell-detected`
- Googlebot renders JavaScript, but many other crawlers (and this audit) see only the server HTML, so the results below describe the empty shell, not the rendered page.

### `meta-robots`
- noindex removes the page from Google Search results.
- Linked pages may not be discovered or receive link signals from here.
- This prevents text snippets in Search results, including generative AI features that use snippets.

### `meta-robots-nofollow`
- Linked pages may not be discovered or receive link signals from this page.

### `meta-robots-snippet`
- nosnippet / max-snippet:0 prevent text snippets in Search results, including generative AI features that use snippets.

### `robots-txt`
- If robots.txt is unreachable, crawlers following RFC 9309 'MUST assume complete disallow'.
- A 5xx/429 robots.txt makes crawlers assume the whole site is disallowed (RFC 9309) and slows Google's crawling.
- That's allowed: Google treats 4xx as 'no crawl restrictions'. A robots.txt is the standard place to declare your Sitemap: line.
- Google enforces a 500 KiB limit: 'Content which is after the maximum file size is ignored.'
- Nothing on the site can be crawled by compliant bots, including search engines.

### `robots-blocks-googlebot`
- Disallowed URLs are not crawled; Google 'may still index URLs that are disallowed in robots.txt without their content'.

### `sitemap-discovered`
- Optional for small, well-linked sites (Google can usually discover linked pages itself), but a sitemap helps discovery on large, new or poorly linked sites.

### `sitemap-valid`
- Google cannot use malformed sitemaps.
- Over-limit sitemaps are not fully processed.
- Google uses lastmod only if it's 'consistently and verifiably' accurate.
- 'Google ignores <priority> and <changefreq> values.' They are harmless but add no value.

### `canonical-present`
- Without a canonical, Google chooses one itself when URL variants (tracking parameters, http/https, www) show the same content.

### `canonical-valid`
- Conflicting canonicals are ignored or resolved unpredictably.
- An empty canonical is ignored.
- Google recommends absolute URLs: 'Use absolute paths rather than relative paths with the rel="canonical" link element'.

### `canonical-target`
- This page is treated as a duplicate of that URL and may not be indexed itself.
- This page asks Google to index another site's URL instead. Fine for syndicated content, harmful if accidental.
- This points Google at the insecure version.

## Content

### `title-present`
- The title is the main source of the title link shown in search results; without one Google writes its own.
- An empty title gives search engines and users nothing to show.
- Only one title is valid; the others may be ignored or confuse title selection.
- Google advises to 'avoid vague descriptors like "Home" for your home page'.

### `title-length`
- There is no length limit, but 'the title link is truncated in Google Search results as needed, typically to fit the device width'. Very long titles may lose their end.

### `meta-description-present`
- Google 'sometimes' uses the meta description for the snippet when it describes the page better than the page text, so a good one gives you control over the pitch.
- An empty description can never be used for the snippet.

### `h1-present`
- Google uses 'the main visual title, heading elements, and other large and prominent text' when building title links; a clear main heading helps users and screen readers too.
- An empty heading gives no information.

### `h1-multiple`
- Not an error for Google ('There's also no magical, ideal amount of headings'), but 'make it clear which text is the main title'.

### `heading-order`
- Google says order 'doesn't matter' for Search, but a logical outline is 'fantastic for screen readers'.

### `thin-content-signal`
- Not a ranking rule ('there's no magical word count target, minimum or maximum'), but a page with almost no text gives search engines little to understand.

### `keyword-usage`
- Writing naturally with the words people search for helps users and search engines; Google also warns against stuffing.

## Links & images

### `link-text-generic`
- Anchor text 'tells people and Google something about the page you're linking to'; generic text wastes that.

### `link-empty`
- Links without anchor text give crawlers and screen-reader users nothing to understand the target.

### `link-not-crawlable`
- Google can only follow '<a href>' links with resolvable URLs.

### `nofollow-internal`
- Google says to use nofollow 'only when you don't trust the source'; on your own pages it just blocks signal flow.

### `img-alt-missing`
- Google: 'Add descriptive alt text to the image'. Without the attribute, screen readers may read the file name and search engines lose context.

### `img-dimensions`
- web.dev: 'we recommend adding width and height attributes to all <img> tags' to reserve space and avoid layout shift (CLS).

### `img-lazy-first`
- web.dev: 'Never lazy-load your LCP image, as that will always lead to unnecessary resource load delay.' (Heuristic: the first image is often the hero/LCP element.)

## Structured data

### `jsonld-valid`
- Invalid JSON-LD is ignored entirely, so the page loses any rich-result eligibility it was meant to have.

### `jsonld-context-type`
- Without @context (https://schema.org) and @type the data cannot be interpreted.

### `jsonld-types`
- For information: confirm each type matches visible page content (Google: 'Don't mark up content that is not visible to readers').
- Not required. Structured data makes a page eligible for rich results for supported types, but Google does not guarantee they show.
- Google 'recommends' JSON-LD but supports microdata and RDFa too.

## Social, language, mobile

### `og-required`
- The Open Graph protocol lists title, type, image and url as the four required properties; link previews on social/chat apps use them. This does not affect Google rankings.

### `twitter-card`
- X/Twitter uses twitter:card to pick the preview format (full requirements UNCONFIRMED: the official docs host was not reachable when this tool was researched). Not a ranking factor.

### `lang-present`
- MDN: 'It is recommended to always specify an appropriate value for this attribute, especially due to accessibility concerns.' Google does NOT use it to detect page language ('we use algorithms to determine the language').
- Assistive technology and browsers rely on valid BCP 47 tags.

### `hreflang-valid`
- Codes outside ISO 639-1 / ISO 3166-1 alpha-2 (e.g. es-419) 'aren't supported'; specifying the region alone is not valid.
- The hreflang link must be a 'fully-qualified URL'.

### `hreflang-self-reference`
- Each page in a language set should list all variants including itself.

### `hreflang-x-default`
- Google suggests 'a fallback page for unmatched languages, especially on language/country selectors'.

### `viewport-present`
- Google 'uses the mobile version of a site's content … for indexing and ranking'; without a viewport tag mobile browsers render a zoomed-out desktop layout.

### `viewport-config`
- A fixed layout width is not responsive: phones scale the page down instead of using the available width.
- Blocking zoom harms low-vision users (accessibility); many browsers ignore it.

### `render-blocking-scripts`
- Synchronous scripts in the head block HTML parsing and delay rendering. (Heuristic from the HTML only; confirm with a lab tool.)

## Security (hygiene, not ranking factors)

### `https-used`
- Browsers label HTTP pages 'Not secure', and Google's page-experience guidance points to serving HTTPS pages.

### `https-redirect`
- Two live versions of every URL split signals and leave visitors on an insecure connection.

### `mixed-content`
- Active mixed content (scripts, stylesheets, iframes) 'interacts with the page as a whole' and is blocked by most browsers, breaking the page.
- Passive mixed content is upgraded or blocked depending on the browser and weakens the secure-page indicator.

### `hsts`
- HSTS tells browsers to use HTTPS only, preventing downgrade attacks and extra http→https redirects.
- max-age is required for the header to have an effect.

### `security-headers`
- These harden the site against MIME sniffing, XSS/injection and referrer leakage. Security best practice - not a Google ranking factor.

### `legacy-security-headers`
- MDN lists it as deprecated and non-standard; modern browsers rely on a strong Content-Security-Policy instead.
- MDN: X-Frame-Options is superseded by CSP's frame-ancestors directive.

## AI search (debated or optional)

### `ai-crawler-rules`
- Training bots (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended), search bots (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Applebot) and user-initiated fetchers are separate tokens: each vendor says the settings are independent. Blocking is a business decision, not an error; blocking search bots can reduce visibility in those products.

### `llms-txt`
**DEBATED.**
- DEBATED. llms.txt is a proposal (llmstxt.org), not a standard. Google states its Search 'doesn't use' such files and that creating one 'will neither harm nor help your site's visibility or rankings in Google Search'. Whether other AI products read it is not confirmed by their documentation reviewed for this tool.

## Things deliberately NOT checked

These were common in older SEO tools but Google's documentation says they are not ranking factors or are obsolete, so this skill does not flag them: meta keywords; keyword density; stop-word removal; fixed title or description length limits (a very long title is only an `info`); word-count targets; heading-order as a ranking signal; `title` attributes on links; `priority`/`changefreq` in sitemaps (reported as info if present); FAQ/HowTo rich-result markup (reported as info when found); FID (replaced by INP in March 2024).
