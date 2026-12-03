# Agensi listing copy: SEO Audit

Paste each block into the matching field of the Agensi upload form. Field limits are from Agensi's
creator docs as read on 2026-12-02 (see RESEARCH.md B3); anything not confirmed there is marked
UNCONFIRMED. Nothing below links to another website (Agensi's rule), and no tool prices appear in it.

## Name (limit 60; this is 26)

SEO Audit with Cited Fixes

## Summary / tagline (limit 300; this is 278)

Audit a web page or a small site for on-page and technical SEO. Every finding says what was found, why it matters and how to fix it, with a link to Google's own documentation. Checks current 2026 guidance only: no meta keywords, no keyword density, no myths. No API keys needed.

## What it does (3-6 verb-led points)

1. Audits one URL or a small same-domain crawl and ranks findings as critical, warning or info.
2. Checks indexing and crawling: status codes, redirect chains, soft 404s, robots.txt, noindex, canonicals, sitemaps.
3. Reviews titles, meta descriptions, headings, links, images, JSON-LD structured data, hreflang and the mobile viewport.
4. Reports whether AI crawlers such as GPTBot and ClaudeBot are allowed by robots.txt.
5. Links every finding to a primary source: Google Search Central, web.dev, MDN or an RFC.
6. Flags JavaScript-only pages honestly and can audit rendered HTML you supply.

## Who it's for

Site owners, freelancers and developers who want a quick, trustworthy first-pass SEO audit from their
coding agent, and who are tired of tools that mix real requirements with outdated advice.

## Description (Markdown)

**New in 2026: an SEO audit that checks what Google's documentation says today, and shows its source.**

Ask your agent to audit a page or a small site and you get a prioritised list. Each finding has the
same four parts: what was found, why it matters, how to fix it, and a link to the primary source.

**Why it is different**

- **Current, not folklore.** Meta keywords, keyword density, fixed 60-character title limits and
  word-count targets are not checked, because Google's documentation says they do not matter. A long
  title is an *info*, never an error.
- **Honest about debates.** Google states that its Search does not use `llms.txt`. The skill reports
  whether the file exists, labels it DEBATED and never scores it. There is no invented "AI visibility
  score".
- **Severity you can trust.** Critical means a page cannot be crawled, indexed or loaded. Security
  headers, Open Graph and `lang` are never more than info, because they are not ranking factors.
- **A score you can verify.** 100 minus 15 per critical check and 5 per warning check; the formula is
  printed in the report. It is a prioritisation aid, not a Google metric.
- **Polite and safe.** It identifies itself, waits between requests, obeys robots.txt, and caps crawls
  (default 10 pages, hard limit 100). Standard-library Python only, no packages to install, no API keys.

**What it covers (50 findings)**

Crawling and indexing - content and headings - links and images - structured data (including the rich
results Google has retired) - social tags, language, hreflang, viewport - HTTPS, mixed content and
security headers - AI crawler access and `llms.txt`.

**Tested in a real agent** on a simple blog, a JavaScript single-page app, a bare page with no meta or
schema, a 404, a slow and large page, a small crawl, a redirect, rendered HTML, an unreachable host and
a restrictive robots.txt. Bugs found in that testing were fixed before release.

## See it in action

You: *"Audit the SEO of the Wikipedia article on search engine optimization"*

The agent fetches the page, runs the checks and replies with a report that starts like this:

```
Score 75/100 (critical -15, warning -5, info 0 per distinct check; a prioritisation aid, not a Google metric).
0 critical, 5 warning, 6 info.

- [WARNING] img-alt-missing: 2 of 15 image(s) have no alt attribute.
  - Fix: Add alt text; use alt="" only for purely decorative images.
  - Source: Google Search Central, Google Images best practices
- [WARNING] meta-description-present: No meta description.
  - Fix: Add a unique 1-2 sentence <meta name="description">. There is no length limit.
- [WARNING] viewport-config: Viewport uses a fixed width (1120px).
  - Fix: Use width=device-width, initial-scale=1 and responsive CSS.
- [INFO] jsonld-types: Structured data types: Article, ImageObject, Organization.
```

You: *"Check robots.txt, sitemap and AI crawler access for example.com"* returns the site-level
findings: HTTP does not redirect to HTTPS (warning), AI-crawler status for 11 named bots, and
`llms.txt` status labelled DEBATED.

You: *"Why isn't this URL showing up in search?"* on a missing page returns a critical
`http-status` finding (HTTP 404) with the fix: restore the page or 301-redirect it.

## Technical details

- Three standalone Python 3.9+ scripts using only the standard library: `fetch.py` (one URL to a JSON
  bundle), `audit_page.py` (reads the bundle from stdin and runs the page checks; no network, no files),
  `audit_site.py` (robots.txt, sitemap, `llms.txt`, AI-crawler rules, HTTP to HTTPS, optional crawl).
- Network traffic goes only to the site you ask it to audit.
- `references/checks.md` explains every finding for the agent.

## Compatibility

Works in any agent that can run Python 3.9 or newer and reach the site over HTTPS. Tested in Claude Code.
Other agents: UNCONFIRMED (not tested).

## Limits and FAQ (paste into "Limitations & FAQ")

- **Does it make my site rank?** No. Nobody can promise that. It finds problems Google's documentation
  says matter, and tells you how to fix them.
- **Does it run JavaScript?** The scripts read the HTML the server sends. For single-page apps it detects
  the empty shell and says the result describes the shell. If your agent has a browser or scraping tool
  connected it can supply the rendered HTML, and the skill audits that. Paid tools are used only after
  the agent has told you the cost.
- **Core Web Vitals, backlinks, keyword research, rank tracking?** Not included.
- **Structured data?** Checked for syntax and for types Google still supports, not property by property.
- **Can it crawl a big site?** No. Crawls are small by design: default 10 pages, hard limit 100.
- **Some sites block it.** Servers sometimes answer unknown bots differently. The report says when
  something could not be fetched instead of guessing.
- Audit only sites you own or have permission to test.

## Categories (up to 3; the first decides the category page)

1. Marketing & SEO
2. Web Development
3. Research & Analysis

(The exact category names on the form are UNCONFIRMED apart from "Marketing & SEO"; pick the closest.)

## Tags / use cases

seo, seo audit, technical seo, on-page seo, robots.txt, sitemap, canonical, noindex, structured data,
json-ld, hreflang, ai crawlers, llms.txt, site audit

## Permissions

Agensi detects these automatically when the ZIP is uploaded; check they match: network access (to the
audited site only); no file reads or writes; no shell commands; no environment variables.

## Screenshots (up to 6; ours are 3)

`listing/screenshots/01-audit-a-page.png`, `02-site-checks.png`, `03-broken-page.png`: real, unedited
output of the scripts shown as text.

## Recommended price

**$9 (one-time).** Reasoning:

- Paid audit skills I found on Agensi (2 Dec 2026) range from $1.43 to $19 and cluster at $9-$15. Many
  credible free ones exist.
- The closest competitor, a live-crawl audit skill, is $9. Skills at $14.99-$19 lean on "GEO readiness"
  claims that this one deliberately does not make, so I would not price above the mid-band.
- What justifies $9 rather than free: a live, robots-respecting crawl, source links on every finding, a
  transparent score and a tested, honest treatment of debated items. What argues against going higher:
  a free GitHub copy of the same code exists (you decide whether to keep it public), and there are no
  rankings or traffic claims to back a premium.
- At $9, the creator share is up to $6.30 per sale (70% of the price excluding VAT, per the Terms; the
  net of VAT will be somewhat lower for buyers charged tax). Payment processing is included in the 30%.
- **Alternative:** list it free first. That needs no payout setup, and you can still move to paid later.
  Whether a price change after publication is allowed is UNCONFIRMED.

Final choice is yours.
