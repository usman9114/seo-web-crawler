#!/usr/bin/env python3
"""Fetch ONE web page politely and print a JSON bundle for audit_page.py.

Usage:  python fetch.py URL [--timeout 15] [--max-bytes 2000000] [--head] | python audit_page.py

Standard library only. Follows redirects by hand (max 10) and records the chain, retries 429/502/503/504
with backoff, identifies itself honestly, and caps the download. It never reads or writes files.
Pipe the output into audit_page.py instead of printing it: the bundle contains the whole HTML.
"""

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit

UA = "seo-audit-skill/1.0 (SEO audit; honours robots.txt)"
REDIRECTS = {301, 302, 303, 307, 308}
RETRY = {429, 502, 503, 504}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def once(url, timeout, cap, method):
    req = urllib.request.Request(
        url,
        method=method,
        headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.5", "Accept-Encoding": "identity"},
    )
    try:
        resp = OPENER.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        resp = e
    with resp:
        hdrs = {k.lower(): v for k, v in resp.headers.items()}
        body = b"" if method == "HEAD" else resp.read(cap + 1)
        return int(getattr(resp, "status", None) or resp.code), hdrs, body[:cap], len(body) > cap


def decode(body, ctype):
    m = re.search(r"charset=([\w-]+)", ctype or "", re.I) or re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:4096], re.I)
    enc = m.group(1).decode() if m and isinstance(m.group(1), bytes) else m.group(1) if m else "utf-8"
    try:
        return body.decode(enc, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def fetch(url, timeout=15.0, cap=2_000_000, method="GET"):
    out = {
        "url": url,
        "final_url": url,
        "status": None,
        "redirects": [],
        "headers": {},
        "error": None,
        "truncated": False,
        "body": "",
    }
    if urlsplit(url).scheme not in ("http", "https") or not urlsplit(url).hostname:
        out["error"] = "only http(s) URLs are supported"
        return out
    start, cur, body = time.monotonic(), url, b""
    for _hop in range(11):
        got = None
        for attempt in range(3):
            try:
                got = once(cur, timeout, cap, method)
                out["error"] = None
            except Exception as e:  # network errors become findings, not crashes
                out["error"] = f"{type(e).__name__}: {e}"[:200]
                got = None
            if got and got[0] in RETRY and attempt < 2:
                ra = got[1].get("retry-after", "")
                time.sleep(min(float(ra) if ra.isdigit() else 1.5 * 2**attempt, 20))
                continue
            if got is None and attempt < 2:
                time.sleep(1.5 * 2**attempt)
                continue
            break
        if got is None:
            break
        out["status"], out["headers"], body, out["truncated"] = got
        out["final_url"] = cur
        loc = out["headers"].get("location")
        if out["status"] in REDIRECTS and loc:
            out["redirects"].append([cur, out["status"]])
            nxt = urljoin(cur, loc)
            if urlsplit(nxt).scheme not in ("http", "https") or any(nxt == u for u, _ in out["redirects"]) or nxt == cur:
                out["error"] = "redirect loop or unsupported redirect target"
                break
            cur = nxt
            continue
        break
    else:
        out["error"] = "more than 10 redirects"
    out["body"] = decode(body, out["headers"].get("content-type", ""))
    out["elapsed"] = round(time.monotonic() - start, 2)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("url")
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--max-bytes", type=int, default=2_000_000)
    ap.add_argument("--head", action="store_true", help="HEAD request (status and headers only)")
    a = ap.parse_args()
    url = a.url if "://" in a.url else "https://" + a.url
    json.dump(fetch(url, a.timeout, a.max_bytes, "HEAD" if a.head else "GET"), sys.stdout)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
