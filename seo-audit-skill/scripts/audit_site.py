#!/usr/bin/env python3
"""Site-level SEO checks and a small, polite same-domain URL discovery crawl. Network only; reads no files.

Usage:  python audit_site.py URL [--crawl] [--max-pages 25] [--depth 2] [--delay 1.0] [--format json|md]

Checks: robots.txt (RFC 9309 rules, status-code policy), whether the start URL is blocked for Googlebot,
sitemap discovery and validity, llms.txt (reported only, DEBATED), AI-crawler rules, http->https redirect.
With --crawl it lists up to --max-pages same-domain URLs (breadth-first, obeying robots.txt and Crawl-delay)
so you can audit each with:  python fetch.py URL | python audit_page.py
Standard library only. Honest User-Agent, rate limited (default 1 s between requests), hard cap 100 pages.
"""

import argparse
import gzip
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlsplit

UA = "seo-audit-skill/1.0 (SEO audit; honours robots.txt)"
TOKEN = "seo-audit-skill"
G = "https://developers.google.com/search/docs/"
SRC = {
    "robots": G + "crawling-indexing/robots/robots_txt",
    "sitemap": G + "crawling-indexing/sitemaps/build-sitemap",
    "page": G + "appearance/page-experience",
    "ai": G + "fundamentals/ai-optimization-guide",
    "openai": "https://developers.openai.com/api/docs/bots",
    "rfc": "https://www.rfc-editor.org/rfc/rfc9309",
}
AI_BOTS = [
    "GPTBot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "ClaudeBot",
    "Claude-SearchBot",
    "Claude-User",
    "Google-Extended",
    "PerplexityBot",
    "Perplexity-User",
    "Applebot",
    "Applebot-Extended",
]
SKIP_EXT = (
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".svg",
    ".ico",
    ".avif",
    ".pdf",
    ".zip",
    ".gz",
    ".mp3",
    ".mp4",
    ".css",
    ".js",
    ".json",
    ".xml",
    ".rss",
    ".woff",
    ".woff2",
    ".txt",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
)
LAST = [0.0]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def get(url, delay, cap=2_000_000, timeout=15):
    """One polite GET (manual redirects, max 10). Returns (status, final_url, headers, body_bytes, error)."""
    cur, status, hdr, body, err = url, None, {}, b"", None
    for _ in range(11):
        wait = delay - (time.monotonic() - LAST[0])
        if wait > 0:
            time.sleep(wait)
        LAST[0] = time.monotonic()
        try:
            try:
                r = OPENER.open(
                    urllib.request.Request(cur, headers={"User-Agent": UA, "Accept-Encoding": "identity"}),
                    timeout=timeout,
                )
            except urllib.error.HTTPError as e:
                r = e
            with r:
                status, hdr, body, err = (
                    int(getattr(r, "status", None) or r.code),
                    {k.lower(): v for k, v in r.headers.items()},
                    r.read(cap),
                    None,
                )
        except Exception as e:
            return None, cur, {}, b"", f"{type(e).__name__}: {e}"[:160]
        loc = hdr.get("location")
        if status in (301, 302, 303, 307, 308) and loc:
            cur = urljoin(cur, loc)
            if urlsplit(cur).scheme not in ("http", "https"):
                return status, cur, hdr, b"", "unsupported redirect target"
            continue
        return status, cur, hdr, body, err
    return status, cur, hdr, body, "more than 10 redirects"


# ---- robots.txt (RFC 9309: longest match wins, Allow wins ties, * and $ supported) ----------------
def parse_robots(text):
    groups, cur, sitemaps, last_agent = [], None, [], False
    for line in text[: 500 * 1024].splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if cur is None or not last_agent:
                cur = {"agents": [], "rules": [], "delay": None}
                groups.append(cur)
            cur["agents"].append(v.lower())
            last_agent = True
            continue
        last_agent = False
        if k == "sitemap" and v:
            sitemaps.append(v)
        elif cur is not None and k in ("allow", "disallow") and v:
            cur["rules"].append((k == "allow", v))
        elif cur is not None and k == "crawl-delay":
            try:
                cur["delay"] = float(v)
            except ValueError:
                pass
    return groups, sitemaps


def group_for(groups, token):
    for want in (token.lower(), "*"):
        hit = [g for g in groups if want in g["agents"]]
        if hit:
            return {
                "rules": [r for g in hit for r in g["rules"]],
                "delay": next((g["delay"] for g in hit if g["delay"]), None),
                "explicit": want != "*",
            }
    return None


def allowed(groups, token, url):
    g = group_for(groups, token)
    p = urlsplit(url)
    path = (p.path or "/") + ("?" + p.query if p.query else "")
    if not g or path == "/robots.txt":
        return True
    best = None
    for allow, pat in g["rules"]:
        rx = "^" + re.escape(pat).replace(r"\*", ".*").replace(r"\$", "$")
        if re.match(rx, path) and (best is None or len(pat) > len(best[1]) or (len(pat) == len(best[1]) and allow)):
            best = (allow, pat)
    return True if best is None else best[0]


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs, self.base = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        elif tag == "base" and a.get("href") and not self.base:
            self.base = a["href"]


def norm(u):
    p = urlsplit(urldefrag(u)[0])
    host = (p.hostname or "").lower()
    port = f":{p.port}" if p.port not in (None, 80, 443) else ""
    return f"{p.scheme.lower()}://{host}{port}{p.path or '/'}" + (f"?{p.query}" if p.query else "")


def parse_sitemap(body, depth=0):
    """Return {kind, urls, children, issues} for sitemap bytes; rejects DOCTYPE/ENTITY (XML bombs)."""
    if body[:2] == b"\x1f\x8b":
        try:
            body = gzip.decompress(body)[:50_000_000]
        except Exception:
            return {
                "kind": "invalid",
                "urls": [],
                "children": [],
                "issues": ["gzip could not be decoded"],
            }
    if re.search(rb"<!(DOCTYPE|ENTITY)", body[:4096] + body[-4096:], re.I):
        return {
            "kind": "invalid",
            "urls": [],
            "children": [],
            "issues": ["DOCTYPE/ENTITY not allowed"],
        }
    try:
        root = ET.fromstring(body)
    except ET.ParseError as e:
        return {"kind": "invalid", "urls": [], "children": [], "issues": [f"XML parse error: {e}"]}
    tag = lambda e: e.tag.rsplit("}", 1)[-1]
    locs = [(e.text or "").strip() for e in root.iter() if tag(e) == "loc"]
    issues = []
    if len(body) > 50_000_000 or len(locs) > 50_000:
        issues.append("over Google's 50 MB / 50,000-URL limit")
    ignored = {tag(e) for e in root.iter() if tag(e) in ("priority", "changefreq")}
    bad = sum(1 for e in root.iter() if tag(e) == "lastmod" and not re.match(r"^\d{4}(-\d{2}(-\d{2}(T[\d:.]+(Z|[+-]\d{2}:\d{2})?)?)?)?$", (e.text or "").strip()))
    if bad:
        issues.append(f"{bad} lastmod value(s) are not W3C datetimes")
    if ignored:
        issues.append("uses <" + ">, <".join(sorted(ignored)) + "> (Google ignores them)")
    kind = "index" if tag(root) == "sitemapindex" else "urlset" if tag(root) == "urlset" else "invalid"
    if kind == "invalid":
        issues.append("root element is not urlset/sitemapindex")
    return {
        "kind": kind,
        "urls": locs if kind == "urlset" else [],
        "children": locs if kind == "index" else [],
        "issues": issues,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("url")
    ap.add_argument("--crawl", action="store_true", help="list same-domain URLs (breadth-first)")
    ap.add_argument("--max-pages", type=int, default=25)
    ap.add_argument("--depth", type=int, default=2)
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (default 1)")
    ap.add_argument("--format", choices=("json", "md"), default="json")
    a = ap.parse_args()
    start = norm(a.url if "://" in a.url else "https://" + a.url)
    p = urlsplit(start)
    origin, host = f"{p.scheme}://{p.netloc}", (p.hostname or "").removeprefix("www.")
    F, notes = [], []

    def add(cid, sev, found, fix, src, **extra):
        F.append(
            {
                "id": cid,
                "severity": sev,
                "found": found,
                "fix": fix,
                "source": SRC.get(src, src),
                **extra,
            }
        )

    # robots.txt
    st, _, _, body, err = get(origin + "/robots.txt", a.delay, 600_000)
    groups, declared, server_error = (
        [],
        [],
        err is not None or (st is not None and (st >= 500 or st == 429)),
    )
    if err and st is None:
        add(
            "robots-txt",
            "warning",
            f"robots.txt could not be fetched: {err}.",
            "Make sure /robots.txt is reachable (RFC 9309: unreachable = assume disallow).",
            "rfc",
        )
    elif server_error:
        add(
            "robots-txt",
            "critical",
            f"robots.txt returns HTTP {st}.",
            "Return 200 (or 404 if you have none): crawlers treat 5xx/429 as 'disallow everything'.",
            "robots",
        )
    elif st == 200:
        groups, declared = parse_robots(body.decode("utf-8", "replace"))
        star = group_for(groups, "*")
        if star and any(not al and pat in ("/", "/*") for al, pat in star["rules"]) and not any(al for al, _ in star["rules"]):
            add(
                "robots-txt",
                "critical",
                "robots.txt blocks all crawlers (User-agent: * / Disallow: /).",
                "Remove 'Disallow: /' on production sites (common after a staging launch).",
                "robots",
            )
        if len(body) > 500 * 1024:
            add(
                "robots-txt",
                "warning",
                "robots.txt is over Google's 500 KiB limit; the rest is ignored.",
                "Consolidate rules.",
                "robots",
            )
    else:
        add(
            "robots-txt",
            "info",
            f"No robots.txt (HTTP {st}).",
            "Optional: add one with a Sitemap: line. Google treats 4xx as 'no restrictions'.",
            "robots",
        )
    if not allowed(groups, "googlebot", start):
        add(
            "robots-blocks-googlebot",
            "critical",
            f"robots.txt disallows Googlebot from {start}.",
            "Narrow the Disallow rule; to keep a page out of the index use noindex on a crawlable page.",
            "robots",
        )
    crawl_delay = (group_for(groups, TOKEN) or {}).get("delay")
    delay = max(a.delay, min(crawl_delay or 0, 30))
    if crawl_delay:
        notes.append(f"Honouring robots.txt Crawl-delay: {delay:g}s")

    # sitemaps
    maps, all_urls = [], []
    for sm in (declared or [origin + "/sitemap.xml"])[:5]:
        s, _, _, b, e = get(sm, delay, 50_000_000)
        info = {"url": sm, "status": s, "error": e}
        if s == 200:
            info.update(parse_sitemap(b))
            for child in info["children"][:10]:
                cs, _, _, cb, _ = get(child, delay, 50_000_000)
                if cs == 200:
                    c = parse_sitemap(cb)
                    info["urls"] = info.get("urls", []) + c["urls"]
                    info["issues"] += [f"{child}: {i}" for i in c["issues"]]
        maps.append(info)
        all_urls += info.get("urls", [])
    good = [m for m in maps if m.get("kind") in ("urlset", "index")]
    if not good:
        add(
            "sitemap-discovered",
            "info",
            "No sitemap found"
            + (f" (declared but not fetchable by this tool: {maps[0]['url']} -> HTTP {maps[0]['status']})" if declared else " in robots.txt or at /sitemap.xml")
            + ".",
            "Optional for small, well-linked sites; helpful for large/new ones. Publish one and add a Sitemap: line to robots.txt.",
            "sitemap",
        )
    for m in maps:
        if m.get("kind") == "invalid":
            add(
                "sitemap-valid",
                "warning",
                f"Sitemap {m['url']} is invalid: {'; '.join(m['issues'])}.",
                "Make it valid sitemap XML.",
                "sitemap",
            )
        elif m.get("issues"):
            sev = "critical" if any("limit" in i for i in m["issues"]) else "info"
            add(
                "sitemap-valid",
                sev,
                f"Sitemap {m['url']}: " + "; ".join(m["issues"]) + ".",
                "Split over-limit sitemaps; use W3C dates; drop priority/changefreq.",
                "sitemap",
            )

    # llms.txt (debated), AI crawlers, http -> https
    ls, _, lh, lb, _ = get(origin + "/llms.txt", delay, 262144)
    llms = ls == 200 and bool(lb) and "html" not in lh.get("content-type", "")
    add(
        "llms-txt",
        "info",
        f"/llms.txt is {'present' if llms else 'not present'}.",
        "DEBATED: Google says its Search does not use llms.txt and it neither helps nor harms rankings. Publish one only for agent/developer tooling.",
        "ai",
        debated=True,
    )
    if not server_error:
        table = {}
        for t in AI_BOTS:
            g = group_for(groups, t)
            ok_all = allowed(groups, t, origin + "/")
            table[t] = ("blocked" if not ok_all else "partially restricted" if g and any(not al for al, _ in g["rules"]) else "allowed") + (
                "" if g and g["explicit"] else " (via *)" if g else " (no rule)"
            )
        add(
            "ai-crawler-rules",
            "info",
            "AI crawler status from robots.txt: " + "; ".join(f"{k}: {v}" for k, v in table.items()) + ".",
            "Training bots (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended), search bots (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Applebot) and user fetchers are separate tokens; blocking is a business choice, not an error.",
            "openai",
            crawlers=table,
        )
    if p.scheme == "https":
        hs, hu, _, _, he = get("http://" + p.netloc + "/", delay, 65536)
        if hs is not None and not he and urlsplit(hu).scheme != "https":
            add(
                "https-redirect",
                "warning",
                f"http://{p.netloc}/ does not redirect to HTTPS.",
                "301-redirect every http:// URL to its https:// equivalent.",
                "page",
            )

    # optional discovery crawl
    urls = []
    if a.crawl:
        cap, depth_max = max(1, min(a.max_pages, 100)), max(0, min(a.depth, 4))
        queue, seen, skipped = [(start, 0)], {start}, 0
        while queue and len(urls) < cap:
            u, d = queue.pop(0)
            s, final, h, b, e = get(u, delay, 1_500_000)
            urls.append(
                {
                    "url": u,
                    "final_url": final if final != u else None,
                    "status": s,
                    "error": e,
                    "depth": d,
                }
            )
            if s == 200 and "html" in h.get("content-type", "html") and d < depth_max:
                lp = Links()
                try:
                    lp.feed(b.decode("utf-8", "replace"))
                except Exception:
                    pass
                base = urljoin(final, lp.base) if lp.base else final
                for href in lp.hrefs:
                    if href.strip().lower().startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
                        continue
                    n = norm(urljoin(base, href))
                    q = urlsplit(n)
                    if n in seen or q.scheme not in ("http", "https") or (q.hostname or "").removeprefix("www.") != host or q.path.lower().endswith(SKIP_EXT):
                        continue
                    seen.add(n)
                    if not server_error and not allowed(groups, TOKEN, n):
                        skipped += 1
                        continue
                    queue.append((n, d + 1))
        if skipped:
            notes.append(f"{skipped} URL(s) skipped because robots.txt disallows them.")
        if queue:
            notes.append(f"Stopped at --max-pages ({cap}); more URLs exist.")
    rank = {"critical": 0, "warning": 1, "info": 2}
    F.sort(key=lambda f: (rank[f["severity"]], f["id"]))
    res = {
        "origin": origin,
        "findings": F,
        "sitemap_urls": len(all_urls),
        "notes": notes,
        "urls": urls,
    }
    if a.format == "md":
        out = [f"# Site checks: {origin}", ""] + [f"- **[{f['severity'].upper()}] {f['id']}**: {f['found']}\n  - Fix: {f['fix']}\n  - Source: <{f['source']}>" for f in F]
        out += ["", *[f"> {n}" for n in notes]]
        if urls:
            out += ["", "## URLs discovered", *[f"- {u['status']} {u['url']}" for u in urls]]
        sys.stdout.write("\n".join(out) + "\n")
    else:
        sys.stdout.write(json.dumps(res, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
