#!/usr/bin/env python3
"""Audit ONE page against current, source-cited on-page SEO checks. No network, no files.

Usage:
  python fetch.py URL | python audit_page.py [--keyword WORD] [--format json|md]
  python audit_page.py --html --url URL [...] < rendered.html     (e.g. HTML from a browser/scraper tool)

Input is fetch.py's JSON bundle (or raw HTML with --html). Every finding has: id, severity
(critical|warning|info), found, fix, source (primary-source URL). The matching "why it matters" text
for each id is in references/checks.md. Severities are conservative: only things that stop crawling,
indexing or rendering are critical; anything that is not a Google ranking factor is info.
"""

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlsplit

G = "https://developers.google.com/search/docs/"
M = "https://developer.mozilla.org/en-US/docs/Web/"
SRC = {
    "status": G + "crawling-indexing/http-network-errors",
    "redir": G + "crawling-indexing/301-redirects",
    "js": G + "crawling-indexing/javascript/javascript-seo-basics",
    "rmeta": G + "crawling-indexing/robots-meta-tag",
    "canon": G + "crawling-indexing/consolidate-duplicate-urls",
    "title": G + "appearance/title-link",
    "snip": G + "appearance/snippet",
    "start": G + "fundamentals/seo-starter-guide",
    "links": G + "crawling-indexing/links-crawlable",
    "sd": G + "appearance/structured-data/sd-policies",
    "gallery": G + "appearance/structured-data/search-gallery",
    "faq": "https://developers.google.com/search/blog/2023/08/howto-faq-changes",
    "sd25": "https://developers.google.com/search/blog/2025/06/simplifying-search-results",
    "hreflang": G + "specialty/international/localized-versions",
    "pageexp": G + "appearance/page-experience",
    "mobile": G + "crawling-indexing/mobile/mobile-sites-mobile-first-indexing",
    "lazy": "https://web.dev/articles/browser-level-image-lazy-loading",
    "lcp": "https://web.dev/articles/optimize-lcp",
    "mixed": "https://web.dev/articles/what-is-mixed-content",
    "og": "https://ogp.me/",
    "lang": M + "HTML/Reference/Global_attributes/lang",
    "vp": M + "HTML/Reference/Elements/meta/name/viewport",
    "hsts": M + "HTTP/Reference/Headers/Strict-Transport-Security",
    "hdr": M + "HTTP/Reference/Headers/Content-Security-Policy",
    "xxss": M + "HTTP/Reference/Headers/X-XSS-Protection",
    "xfo": M + "HTTP/Reference/Headers/X-Frame-Options",
}
RANK = {"critical": 0, "warning": 1, "info": 2}
POINTS = {"critical": 15, "warning": 5, "info": 0}
GENERIC_LINKS = {
    "click here",
    "here",
    "read more",
    "more",
    "learn more",
    "link",
    "this",
    "this link",
    "this page",
    "page",
    "article",
    "details",
    "continue",
    "click",
    "go",
    "read",
    "more info",
    "more information",
}
GENERIC_TITLES = {
    "home",
    "index",
    "untitled",
    "untitled document",
    "new page",
    "welcome",
    "default",
    "page",
    "profile",
}
NOT_FOUND = re.compile(r"\b(404|page not found|not found|no longer available|does(?:n't| not) exist)\b", re.I)
RICH_GONE = {
    "FAQPage": (
        "faq",
        "FAQ rich results were reduced in Aug 2023 and are not in Google's current gallery",
    ),
    "HowTo": (
        "faq",
        "How-To rich results were cut back in Aug 2023 and are not in the current gallery",
    ),
    "ClaimReview": ("sd25", "phased out of Google Search in June 2025"),
    "EstimatedSalary": ("sd25", "phased out of Google Search in June 2025"),
    "SpecialAnnouncement": ("sd25", "phased out of Google Search in June 2025"),
    "SearchAction": ("sd25", "sitelinks search box removed Nov 2024"),
}


class Parser(HTMLParser):
    VOID = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
    SKIP = {"script", "style", "noscript", "template", "svg", "head"}
    MIXED = {
        "img": "src",
        "script": "src",
        "iframe": "src",
        "source": "src",
        "video": "src",
        "audio": "src",
        "embed": "src",
        "object": "data",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        (
            self.titles,
            self.metas,
            self.links,
            self.heads,
            self.imgs,
            self.anchors,
            self.scripts,
            self.jsonld,
            self.http,
        ) = [], [], [], [], [], [], [], [], []
        self.roots, self.text, self.itemscope = [], [], 0
        self._title = self._head = self._a = self._s = None
        self._in_head = False
        self._skip = self._svg = self._ns = 0
        self._pic = False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if a.get("id") in ("root", "app", "__next", "__nuxt", "___gatsby", "svelte"):
            self.roots.append(a["id"])
        self.itemscope += "itemscope" in a
        if tag == "html":
            self.lang = a.get("lang", a.get("xml:lang"))
        elif tag == "head":
            self._in_head = True
        elif tag == "body":
            self._in_head = False
        elif tag == "svg":
            self._svg += 1
        elif tag == "title" and not self._svg:
            self._title = []
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
            if a.get("href", "").lower().startswith("http://") and {
                "stylesheet",
                "icon",
                "preload",
            } & set(a.get("rel", "").lower().split()):
                self.http.append((tag, a["href"]))
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._head = (int(tag[1]), [])
        elif tag == "a":
            self._a = {
                "href": a.get("href"),
                "rel": a.get("rel", "").lower().split(),
                "aria": a.get("aria-label", ""),
                "text": [],
                "alts": [],
            }
        elif tag == "img":
            self.imgs.append(
                {
                    "src": a.get("src") or a.get("data-src") or "",
                    "alt": a.get("alt"),
                    "w": a.get("width"),
                    "h": a.get("height"),
                    "lazy": a.get("loading", "").lower() == "lazy",
                    "prio": a.get("fetchpriority", "").lower(),
                    "ns": self._ns > 0,
                }
            )
            if self._a is not None:
                self._a["alts"].append((a.get("alt") or "").strip())
        elif tag == "script":
            self._s = {
                "src": a.get("src"),
                "type": a.get("type", "").lower(),
                "async": "async" in a,
                "defer": "defer" in a,
                "head": self._in_head,
                "buf": [],
            }
        elif tag == "noscript":
            self._ns += 1
        elif tag == "picture":
            self._pic = True
        if tag in self.SKIP and tag != "head":
            self._skip += 1
        attr = self.MIXED.get(tag)
        if attr and a.get(attr, "").lower().startswith("http://"):
            self.http.append((tag, a[attr]))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "head":
            self._in_head = False
        elif tag == "svg":
            self._svg = max(0, self._svg - 1)
        elif tag == "title" and self._title is not None:
            self.titles.append(" ".join("".join(self._title).split()))
            self._title = None
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._head:
            self.heads.append((self._head[0], " ".join("".join(self._head[1]).split())))
            self._head = None
        elif tag == "a" and self._a is not None:
            self._a["text"] = " ".join("".join(self._a["text"]).split())
            self.anchors.append(self._a)
            self._a = None
        elif tag == "script" and self._s is not None:
            raw = "".join(self._s.pop("buf"))
            if self._s["type"].split(";")[0].strip() == "application/ld+json":
                self.jsonld.append(raw)
            self.scripts.append(self._s)
            self._s = None
        elif tag == "noscript":
            self._ns = max(0, self._ns - 1)
        if tag in self.SKIP and tag != "head":
            self._skip = max(0, self._skip - 1)

    def handle_data(self, d):
        if self._title is not None:
            self._title.append(d)
        if self._s is not None:
            self._s["buf"].append(d)
            return
        if self._head:
            self._head[1].append(d)
        if self._a is not None:
            self._a["text"].append(d)
        if not self._skip and self._title is None and not self._svg:
            self.text.append(d)

    def meta(self, name, key="name"):
        for m in self.metas:
            if m.get(key, "").lower() == name:
                return m.get("content", "")
        return None

    def rel(self, name):
        return [lk for lk in self.links if name in lk.get("rel", "").lower().split()]


class Audit:
    def __init__(self, bundle, keyword=None):
        self.b, self.keyword, self.found = bundle, (keyword or "").strip().casefold(), []
        self.url, self.final = bundle["url"], bundle.get("final_url") or bundle["url"]
        self.status, self.hdr = (
            bundle.get("status"),
            {k.lower(): v for k, v in (bundle.get("headers") or {}).items()},
        )
        self.https = urlsplit(self.final).scheme == "https"
        html = bundle.get("body") or ""
        ctype = self.hdr.get("content-type", "").split(";")[0].strip().lower()
        self.p = None
        if html and ctype in ("text/html", "application/xhtml+xml", ""):
            self.p = Parser()
            try:
                self.p.feed(html)
                self.p.close()
            except Exception:
                pass
        self.words = len(re.findall(r"\w+", " ".join(" ".join(self.p.text).split()))) if self.p else 0
        self.ok = self.p is not None and self.status == 200

    def add(self, cid, sev, found, fix, src):
        self.found.append({"id": cid, "severity": sev, "found": found, "fix": fix, "source": SRC.get(src, src)})

    def run(self):
        for name in dir(self):
            if name.startswith("c_"):
                getattr(self, name)()
        if any(f["id"] == "js-shell-detected" for f in self.found):
            for f in self.found:  # the heading probably exists once the page is rendered
                if f["id"] == "h1-present" and f["severity"] == "warning":
                    f["severity"] = "info"
                    f["found"] += " (empty JavaScript app shell: it may exist once rendered)"
        self.found.sort(key=lambda f: (RANK[f["severity"]], f["id"]))
        return self.found

    # ---- indexability -----------------------------------------------------------------------
    def c_status(self):
        b, s = self.b, self.status
        if b.get("error") and s is None:
            self.add(
                "http-status",
                "critical",
                f"Could not fetch the page: {b['error']}.",
                "Check DNS, TLS, firewall/WAF rules and server availability.",
                "status",
            )
        elif b.get("error"):
            self.add(
                "http-status",
                "critical",
                f"Fetch ended with an error after status {s}: {b['error']}.",
                "Fix the redirect loop/chain so the URL resolves to one 200 page.",
                "redir",
            )
        elif s and s >= 500:
            self.add(
                "http-status",
                "critical",
                f"Server error: HTTP {s}.",
                "Fix the server error so the URL returns 200.",
                "status",
            )
        elif s == 429:
            self.add(
                "http-status",
                "warning",
                "HTTP 429 (too many requests).",
                "Raise rate limits for known crawlers or retry later.",
                "status",
            )
        elif s and s >= 400:
            self.add(
                "http-status",
                "critical",
                f"Client error: HTTP {s}.",
                "Restore the page, or 301-redirect to the closest equivalent; remove internal links to it.",
                "status",
            )
        chain = b.get("redirects") or []
        if len(chain) >= 10:
            self.add(
                "redirect-chain",
                "critical",
                f"{len(chain)} redirect hops before the final URL.",
                "Point links and redirects straight at the final URL.",
                "status",
            )
        elif len(chain) >= 2:
            self.add(
                "redirect-chain",
                "warning",
                f"Redirect chain of {len(chain)} hops: " + " -> ".join(u for u, _ in chain) + f" -> {self.final}.",
                "Redirect the first URL straight to the final destination in one hop.",
                "status",
            )
        temp = [c for c in chain if c[1] in (302, 303, 307)]
        if temp:
            self.add(
                "redirect-temporary",
                "info",
                f"Temporary redirect ({temp[0][1]}) from {temp[0][0]}.",
                "Use 301/308 if the move is permanent.",
                "redir",
            )

    def c_soft404(self):
        if self.ok:
            h1 = next((t for lv, t in self.p.heads if lv == 1), "")
            t = self.p.titles[0] if self.p.titles else ""
            if NOT_FOUND.search(t) or NOT_FOUND.search(h1):
                self.add(
                    "soft-404-signal",
                    "warning",
                    f"Returns 200 but the title/H1 reads like an error page ('{(t or h1)[:80]}').",
                    "Return a real 404/410; in single-page apps add noindex to error routes.",
                    "js",
                )

    def c_jsshell(self):
        if self.ok and ((self.p.roots and self.words < 40) or (any(s["src"] for s in self.p.scripts) and self.words < 15)):
            self.add(
                "js-shell-detected",
                "info",
                f"Server HTML has only {self.words} words of text and loads scripts"
                + (f" (empty #{self.p.roots[0]} container)" if self.p.roots else "")
                + ": the findings below describe the shell, not the rendered page.",
                "Audit rendered HTML (pass it with --html) and consider server-side rendering for important pages.",
                "js",
            )

    def c_robots_meta(self):
        if self.status is None:
            return
        dirs = set()
        for m in self.p.metas if self.p else []:
            if m.get("name", "").lower() in ("robots", "googlebot"):
                dirs |= {t for t in re.split(r"[,\s]+", m.get("content", "").lower()) if t}
        target = None
        for raw in self.hdr.get("x-robots-tag", "").split(","):
            tok = raw.strip().lower()
            if ":" in tok and tok.split(":")[0].strip() not in (
                "noindex",
                "nofollow",
                "none",
                "noarchive",
                "nosnippet",
                "max-snippet",
                "max-image-preview",
                "max-video-preview",
                "unavailable_after",
                "notranslate",
                "noimageindex",
                "indexifembedded",
                "all",
            ):
                target, tok = tok.split(":")[0].strip(), tok.split(":", 1)[1].strip()
            if tok and target in (None, "googlebot", "robots"):
                dirs.add(tok)
        if {"noindex", "none"} & dirs:
            self.add(
                "meta-robots",
                "warning",
                "Page is set to noindex (meta robots and/or X-Robots-Tag).",
                "Remove noindex if the page should appear in Google; keep it for private/utility pages. Make sure robots.txt does not block the URL, or the noindex is never seen.",
                "rmeta",
            )
        if {"nofollow", "none"} & dirs:
            self.add(
                "meta-robots-nofollow",
                "info",
                "Page-level nofollow: links on this page are not followed.",
                "Remove nofollow unless intended.",
                "rmeta",
            )
        if "nosnippet" in dirs or "max-snippet:0" in dirs:
            self.add(
                "meta-robots-snippet",
                "info",
                "Snippet restriction present (nosnippet / max-snippet:0).",
                "Remove it if you want text excerpts shown in Search.",
                "rmeta",
            )

    def c_canonical(self):
        if not self.ok:
            return
        c = self.p.rel("canonical")
        if not c:
            return self.add(
                "canonical-present",
                "info",
                "No rel=canonical link.",
                'Add <link rel="canonical" href="https://..."> with the preferred absolute URL.',
                "canon",
            )
        hrefs = [x.get("href", "").strip() for x in c]
        norm = lambda u: urldefrag(urljoin(self.final, u))[0].rstrip("/")
        if len({norm(h) for h in hrefs if h}) > 1:
            self.add(
                "canonical-valid",
                "warning",
                f"Multiple different canonical URLs: {', '.join(hrefs[:3])}.",
                "Keep exactly one rel=canonical.",
                "canon",
            )
        if not hrefs[0]:
            self.add(
                "canonical-valid",
                "warning",
                "rel=canonical has an empty href.",
                "Set an absolute canonical URL.",
                "canon",
            )
        elif not re.match(r"^https?://", hrefs[0], re.I):
            self.add(
                "canonical-valid",
                "warning",
                f"Canonical is not absolute: '{hrefs[0]}'.",
                "Use the full https:// URL.",
                "canon",
            )
        if hrefs[0]:
            t, h = norm(hrefs[0]), norm(self.final)
            if t != h:
                if urlsplit(t).netloc != urlsplit(h).netloc:
                    self.add(
                        "canonical-target",
                        "info",
                        f"Canonical points to a different host: {t}.",
                        "Fine for syndicated content, harmful if accidental; confirm.",
                        "canon",
                    )
                elif self.final.startswith("https://") and t.startswith("http://"):
                    self.add(
                        "canonical-target",
                        "warning",
                        f"HTTPS page canonicalises to an HTTP URL: {t}.",
                        "Use the https:// URL.",
                        "canon",
                    )
                else:
                    self.add(
                        "canonical-target",
                        "info",
                        f"Canonical points to a different URL: {t}.",
                        "Confirm this is intentional; otherwise use a self-referencing canonical.",
                        "canon",
                    )

    # ---- content ----------------------------------------------------------------------------
    def c_title(self):
        if not self.ok:
            return
        t = self.p.titles
        if not t:
            return self.add(
                "title-present",
                "critical",
                "No <title> element.",
                "Add a descriptive, unique <title> (no length limit, but lead with what matters).",
                "title",
            )
        if not t[0]:
            self.add(
                "title-present",
                "critical",
                "The <title> is empty.",
                "Write a descriptive title.",
                "title",
            )
        elif t[0].lower() in GENERIC_TITLES:
            self.add(
                "title-present",
                "warning",
                f"Title is a vague descriptor: '{t[0]}'.",
                "Name the page's specific topic.",
                "title",
            )
        if len(t) > 1:
            self.add(
                "title-present",
                "warning",
                f"{len(t)} <title> elements.",
                "Keep exactly one.",
                "title",
            )
        if t[0] and len(t[0]) > 70:
            self.add(
                "title-length",
                "info",
                f"Title is {len(t[0])} characters.",
                "Google has no length limit but may shorten long titles in results; put key words first.",
                "title",
            )

    def c_description(self):
        if self.ok:
            d = self.p.meta("description")
            if d is None or not d.strip():
                self.add(
                    "meta-description-present",
                    "warning",
                    "No meta description." if d is None else "Meta description is empty.",
                    'Add a unique 1-2 sentence <meta name="description">. There is no length limit.',
                    "snip",
                )

    def c_headings(self):
        if not self.ok:
            return
        h = self.p.heads
        h1 = [t for lv, t in h if lv == 1]
        if not h1:
            self.add(
                "h1-present",
                "warning",
                "No <h1> in the HTML.",
                "Add one <h1> naming the page's main topic (if the page is JavaScript-rendered, audit the rendered HTML).",
                "title",
            )
        elif not any(h1):
            self.add(
                "h1-present",
                "warning",
                "The <h1> is empty.",
                "Put the main heading text in it.",
                "title",
            )
        if len(h1) > 1:
            self.add(
                "h1-multiple",
                "info",
                f"{len(h1)} <h1> elements.",
                "Allowed by Google; one clear main heading is simpler for users and screen readers.",
                "start",
            )
        prev = 0
        for lv, t in h:
            if prev and lv > prev + 1:
                self.add(
                    "heading-order",
                    "info",
                    f"Heading level jumps from h{prev} to h{lv} ('{t[:40]}').",
                    "Accessibility hygiene; Google says heading order is not a ranking factor.",
                    "start",
                )
                break
            prev = lv

    def c_thin(self):
        if self.ok and not (self.p.roots and self.words < 40) and self.words < 20:
            self.add(
                "thin-content-signal",
                "info",
                f"Only {self.words} words of visible text.",
                "Ensure the page answers its purpose; there is no word-count target.",
                "start",
            )

    def c_keyword(self):
        if self.ok and self.keyword:
            h1 = next((t for lv, t in self.p.heads if lv == 1), "")
            where = {
                "title": self.p.titles[0] if self.p.titles else "",
                "h1": h1,
                "meta description": self.p.meta("description") or "",
            }
            miss = [k for k, v in where.items() if self.keyword not in v.casefold()]
            if miss:
                self.add(
                    "keyword-usage",
                    "info",
                    f"Keyword '{self.keyword}' not found in: {', '.join(miss)}.",
                    "Optional: use the words people search for, naturally. No density target exists.",
                    "start",
                )

    # ---- links and images -------------------------------------------------------------------
    def crawlable(self, h):
        return bool(h) and not h.strip().lower().startswith(("#", "javascript:", "mailto:", "tel:", "data:", "sms:"))

    def c_links(self):
        if not self.ok:
            return
        name = lambda a: a["text"] or a["aria"].strip() or " ".join(x for x in a["alts"] if x)
        gen = [a["href"] for a in self.p.anchors if self.crawlable(a["href"]) and re.sub(r"[^\w\s]+", "", name(a)).strip().lower() in GENERIC_LINKS]
        if gen:
            self.add(
                "link-text-generic",
                "warning" if len(gen) >= 3 else "info",
                f"{len(gen)} link(s) use generic text such as 'click here'/'read more'.",
                "Describe the destination in the link text.",
                "links",
            )
        empty = [a["href"] for a in self.p.anchors if self.crawlable(a["href"]) and not name(a)]
        if empty:
            self.add(
                "link-empty",
                "warning",
                f"{len(empty)} link(s) have no text, aria-label or image alt.",
                "Add descriptive text or an aria-label.",
                "links",
            )
        js = [a for a in self.p.anchors if (a["href"] or "").strip().lower().startswith("javascript:")]
        if js:
            self.add(
                "link-not-crawlable",
                "info",
                f"{len(js)} link(s) use javascript: URLs.",
                "Use real <a href> URLs so crawlers can follow them.",
                "links",
            )
        host = urlsplit(self.final).hostname or ""
        nf = [
            a["href"]
            for a in self.p.anchors
            if "nofollow" in a["rel"]
            and self.crawlable(a["href"])
            and (urlsplit(urljoin(self.final, a["href"])).hostname or "").removeprefix("www.") == host.removeprefix("www.")
        ]
        if nf:
            self.add(
                "nofollow-internal",
                "info",
                f"{len(nf)} internal link(s) are rel=nofollow.",
                "Use nofollow only for links you don't trust; remove it on your own pages.",
                "links",
            )

    def c_images(self):
        if not self.ok:
            return
        imgs = [i for i in self.p.imgs if not i["ns"] and not i["src"].startswith("data:")]
        bad = [i["src"] or "(no src)" for i in imgs if i["alt"] is None]
        if bad:
            self.add(
                "img-alt-missing",
                "warning",
                f"{len(bad)} of {len(imgs)} image(s) have no alt attribute, e.g. {bad[0][:80]}.",
                'Add alt text; use alt="" only for purely decorative images.',
                "https://developers.google.com/search/docs/appearance/google-images",
            )
        nodim = [i for i in imgs if not (i["w"] and i["h"])]
        if len(nodim) >= 3:
            self.add(
                "img-dimensions",
                "info",
                f"{len(nodim)} images lack width/height attributes.",
                "Set width and height to reduce layout shift (CLS).",
                "lcp",
            )
        if imgs and imgs[0]["lazy"] and imgs[0]["prio"] != "low":
            self.add(
                "img-lazy-first",
                "info",
                "The first image on the page is lazy-loaded (heuristic: it is often, but not always, the LCP element).",
                "If it is the main above-the-fold image, remove loading=lazy and add fetchpriority=high.",
                "lazy",
            )

    # ---- structured data --------------------------------------------------------------------
    def c_jsonld(self):
        if not self.ok:
            return
        docs, errs = [], []
        for i, raw in enumerate(self.p.jsonld, 1):
            try:
                docs.append(json.loads(raw))
            except (ValueError, RecursionError) as e:
                errs.append(f"block {i}: {str(e)[:60]}")
        if errs:
            self.add(
                "jsonld-valid",
                "warning",
                f"{len(errs)} JSON-LD block(s) are not valid JSON ({errs[0]}).",
                "Fix the syntax (often a trailing comma) and re-test in Google's Rich Results Test.",
                "sd",
            )
        nodes = []

        def walk(x):
            if isinstance(x, list):
                for y in x:
                    walk(y)
            elif isinstance(x, dict):
                if "@type" in x:
                    nodes.append(x)
                for y in x.values():
                    if isinstance(y, (dict, list)):
                        walk(y)

        for d in docs:
            walk(d)
            top = d if isinstance(d, dict) else (d[0] if isinstance(d, list) and d and isinstance(d[0], dict) else {})
            if "@context" not in top or ("@type" not in top and "@graph" not in top and not isinstance(d, list)):
                self.add(
                    "jsonld-context-type",
                    "warning",
                    "A JSON-LD block lacks @context or @type.",
                    'Add "@context": "https://schema.org" and an "@type".',
                    "https://schema.org/docs/gs.html",
                )
        types = sorted({str(t).rsplit("/", 1)[-1] for n in nodes for t in (n["@type"] if isinstance(n["@type"], list) else [n["@type"]])})
        for t in types:
            if t in RICH_GONE:
                self.add(
                    "jsonld-types",
                    "info",
                    f"{t} markup found: {RICH_GONE[t][1]}.",
                    "Harmless to keep; don't add it expecting Google rich results.",
                    RICH_GONE[t][0],
                )
        if types:
            self.add(
                "jsonld-types",
                "info",
                "Structured data types: " + ", ".join(types) + ".",
                "Make sure each type matches visible content; validate in the Rich Results Test.",
                "sd",
            )
        elif not errs:
            self.add(
                "jsonld-types",
                "info",
                "No JSON-LD found" + (" (microdata present)" if self.p.itemscope else "") + ".",
                "Optional. Add JSON-LD only for types in Google's gallery that match visible content.",
                "gallery",
            )

    # ---- social, international, mobile ------------------------------------------------------
    def c_social(self):
        if self.ok:
            miss = [k for k in ("og:title", "og:type", "og:image", "og:url") if not (self.p.meta(k, "property") or "").strip()]
            if miss:
                self.add(
                    "og-required",
                    "info",
                    f"Open Graph tag(s) missing: {', '.join(miss)}.",
                    "Add them for link previews (not a Google ranking factor).",
                    "og",
                )
            if not (self.p.meta("twitter:card") or "").strip():
                self.add(
                    "twitter-card",
                    "info",
                    "No twitter:card meta tag.",
                    'Add <meta name="twitter:card" content="summary_large_image"> for X previews.',
                    "og",
                )

    def c_lang_hreflang(self):
        if not self.ok:
            return
        lang = self.p.lang
        if lang is None or not lang.strip():
            self.add(
                "lang-present",
                "info",
                "<html> has no lang attribute.",
                'Add e.g. <html lang="en"> (accessibility; Google does not use it to detect language).',
                "lang",
            )
        elif not re.match(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$", lang.strip()):
            self.add(
                "lang-present",
                "warning",
                f'lang="{lang}" is not a valid language tag.',
                "Use a tag such as en, en-GB, de.",
                "lang",
            )
        alts = [(x.get("hreflang", "").strip(), x.get("href", "").strip()) for x in self.p.rel("alternate") if x.get("hreflang")]
        if not alts:
            return
        bad = [c for c, _ in alts if c.lower() != "x-default" and not re.match(r"^[a-z]{2}(-[a-z]{2})?$", c, re.I)]
        bad += [c for c, _ in alts if "-" in c and c.split("-")[1].lower() == "uk"]
        if bad:
            self.add(
                "hreflang-valid",
                "warning",
                f"Invalid hreflang value(s): {', '.join(sorted(set(bad))[:4])} (use ISO 639-1 language + optional ISO 3166-1 region, e.g. en-GB).",
                "Fix the codes.",
                "hreflang",
            )
        if any(h and not re.match(r"^https?://", h, re.I) for _, h in alts):
            self.add(
                "hreflang-valid",
                "warning",
                "Some hreflang URLs are not absolute.",
                "Use fully-qualified URLs.",
                "hreflang",
            )
        norm = lambda u: urldefrag(urljoin(self.final, u))[0].rstrip("/")
        if not any(norm(h) == norm(self.final) for _, h in alts if h):
            self.add(
                "hreflang-self-reference",
                "warning",
                "hreflang annotations do not include this page itself.",
                "Add a self-referencing hreflang link.",
                "hreflang",
            )
        if not any(c.lower() == "x-default" for c, _ in alts):
            self.add(
                "hreflang-x-default",
                "info",
                "No x-default hreflang.",
                'Consider hreflang="x-default" as the fallback.',
                "hreflang",
            )

    def c_mobile(self):
        if not self.ok:
            return
        vp = self.p.meta("viewport")
        if vp is None:
            return self.add(
                "viewport-present",
                "warning",
                'No <meta name="viewport">.',
                'Add <meta name="viewport" content="width=device-width, initial-scale=1">.',
                "mobile",
            )
        cfg = {k.strip().lower(): v.strip().lower() for k, _, v in (x.partition("=") for x in re.split(r"[,;]", vp) if x.strip())}
        w = cfg.get("width", "")
        if w and w != "device-width" and w.replace(".", "").isdigit():
            self.add(
                "viewport-config",
                "warning",
                f"Viewport uses a fixed width ({w}px).",
                "Use width=device-width, initial-scale=1 and responsive CSS.",
                "vp",
            )
        ms = cfg.get("maximum-scale", "")
        if cfg.get("user-scalable") in ("no", "0") or (ms.replace(".", "").isdigit() and float(ms) < 2):
            self.add(
                "viewport-config",
                "info",
                "Viewport restricts pinch-zoom.",
                "Remove user-scalable=no / maximum-scale (accessibility).",
                "vp",
            )
        blocking = [s["src"] for s in self.p.scripts if s["src"] and s["head"] and not s["async"] and not s["defer"] and s["type"] != "module"]
        if len(blocking) >= 3:
            self.add(
                "render-blocking-scripts",
                "info",
                f"{len(blocking)} synchronous <script src> tags in <head> (HTML-only heuristic).",
                "Add defer/async where possible.",
                "lcp",
            )

    # ---- security ---------------------------------------------------------------------------
    def c_security(self):
        if self.status is None:
            return
        if not self.https:
            self.add(
                "https-used",
                "critical",
                f"Final URL is not HTTPS: {self.final}.",
                "Install a certificate and 301-redirect HTTP to HTTPS.",
                "pageexp",
            )
            return
        if self.p is not None and self.status == 200:
            active = [u for t, u in self.p.http if t in ("script", "iframe", "object", "embed", "link")]
            passive = [u for t, u in self.p.http if t not in ("script", "iframe", "object", "embed", "link")]
            if active:
                self.add(
                    "mixed-content",
                    "critical",
                    f"{len(active)} active resource(s) load over HTTP on an HTTPS page, e.g. {active[0]}.",
                    "Load every resource over https://.",
                    "mixed",
                )
            if passive:
                self.add(
                    "mixed-content",
                    "warning",
                    f"{len(passive)} passive resource(s) (images/media) load over HTTP, e.g. {passive[0]}.",
                    "Serve media over https://.",
                    "mixed",
                )
        h = self.hdr
        if self.b.get("headers_unknown"):  # HTML supplied directly: headers were not observed
            return
        if "strict-transport-security" not in h:
            self.add(
                "hsts",
                "info",
                "No Strict-Transport-Security header.",
                "Send Strict-Transport-Security: max-age=<seconds> (security hygiene, not a ranking factor).",
                "hsts",
            )
        miss = [
            n
            for n, ok in (
                (
                    "X-Content-Type-Options: nosniff",
                    h.get("x-content-type-options", "").lower() == "nosniff",
                ),
                ("Content-Security-Policy", "content-security-policy" in h),
                ("Referrer-Policy", "referrer-policy" in h),
            )
            if not ok
        ]
        if miss and self.p is not None:
            self.add(
                "security-headers",
                "info",
                "Missing recommended header(s): " + ", ".join(miss) + ".",
                "Add at your server/CDN; start CSP in report-only mode.",
                "hdr",
            )
        if "x-xss-protection" in h:
            self.add(
                "legacy-security-headers",
                "info",
                "X-XSS-Protection header present (deprecated).",
                "Remove it and rely on Content-Security-Policy.",
                "xxss",
            )
        if "x-frame-options" in h and "frame-ancestors" not in h.get("content-security-policy", ""):
            self.add(
                "legacy-security-headers",
                "info",
                "X-Frame-Options without CSP frame-ancestors.",
                "Prefer CSP frame-ancestors.",
                "xfo",
            )


def score(findings):
    worst = {}
    for f in findings:
        if not f.get("debated") and (f["id"] not in worst or RANK[f["severity"]] < RANK[worst[f["id"]]]):
            worst[f["id"]] = f["severity"]
    return max(0, 100 - sum(POINTS[s] for s in worst.values()))


def markdown(res):
    out = [
        f"# SEO audit: {res['url']}",
        "",
        (f"Score **{res['score']}/100**" if res["score"] is not None else "Score **n/a** (the page could not be fetched)")
        + " (critical -15, warning -5, info 0 per distinct check; a prioritisation aid, not a Google metric). "
        f"{res['counts']['critical']} critical, {res['counts']['warning']} warning, {res['counts']['info']} info.",
        "",
    ]
    out += [f"> Note: {n}" for n in res.get("notes", [])]
    for f in res["findings"]:
        out += [
            f"- **[{f['severity'].upper()}] {f['id']}**: {f['found']}",
            f"  - Fix: {f['fix']}",
            f"  - Source: <{f['source']}>",
        ]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--keyword", help="optional target keyword to look for in title/H1/description")
    ap.add_argument("--format", choices=("json", "md"), default="json")
    ap.add_argument("--html", action="store_true", help="stdin is raw HTML instead of fetch.py JSON")
    ap.add_argument("--url", help="page URL (with --html)")
    a = ap.parse_args()
    raw = sys.stdin.read()
    if a.html:
        if not a.url:
            sys.exit("--html needs --url")
        bundle = {
            "url": a.url,
            "final_url": a.url,
            "status": 200,
            "headers": {"content-type": "text/html"},
            "headers_unknown": True,
            "body": raw,
            "redirects": [],
        }
    else:
        try:
            bundle = json.loads(raw)
        except ValueError:
            sys.exit("stdin is not fetch.py JSON; pipe fetch.py into this script or use --html --url URL")
    findings = Audit(bundle, a.keyword).run()
    counts = {s: sum(f["severity"] == s for f in findings) for s in RANK}
    res = {
        "url": bundle.get("final_url") or bundle["url"],
        "status": bundle.get("status"),
        "score": score(findings) if bundle.get("status") is not None else None,
        "counts": counts,
        "notes": [
            "HTML was supplied directly: HTTP status, redirects and response headers were not observed, so header checks (HSTS, security headers, X-Robots-Tag) were skipped."
        ]
        if bundle.get("headers_unknown")
        else [],
        "findings": findings,
    }
    sys.stdout.write(markdown(res) if a.format == "md" else json.dumps(res, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
