"""Command-line interface: ``seo-audit URL [options]``.

Exit codes: 0 success; 1 a finding at or above ``--fail-on`` severity; 2 usage error or the start
page could not be fetched.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from seo_audit import __version__
from seo_audit.audit import run_audit
from seo_audit.context import AuditOptions
from seo_audit.reporters import EXTENSIONS, FORMATS, render

FAIL_LEVELS = {"never": None, "critical": 0, "warning": 1, "info": 2}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="seo-audit",
        description="Audit a page (or a small same-domain crawl) against current, source-cited SEO checks.",
    )
    p.add_argument("url", help="page to audit, e.g. https://example.com/")
    p.add_argument("--crawl", action="store_true", help="follow same-domain links (breadth-first)")
    p.add_argument(
        "--max-pages", type=int, default=25, help="crawl page limit (default 25, hard cap 500)"
    )
    p.add_argument(
        "--depth", type=int, default=2, help="crawl depth from the start URL (default 2)"
    )
    p.add_argument(
        "--use-sitemap", action="store_true", help="also seed the crawl with URLs from the sitemap"
    )
    p.add_argument(
        "--check-links",
        action="store_true",
        help="HEAD-check links found on the audited pages (max 200)",
    )
    p.add_argument(
        "--delay", type=float, default=1.0, help="seconds between requests to a host (default 1.0)"
    )
    p.add_argument(
        "--timeout", type=float, default=15.0, help="per-request timeout in seconds (default 15)"
    )
    p.add_argument(
        "--render",
        action="store_true",
        help="render JavaScript with Playwright (needs the [render] extra)",
    )
    p.add_argument(
        "--chromium-path",
        help="Chromium/Chrome executable to use with --render (default: Playwright's own)",
    )
    p.add_argument(
        "--psi", action="store_true", help="add Core Web Vitals field data from PageSpeed Insights"
    )
    p.add_argument("--psi-key", help="PageSpeed Insights API key (optional; raises the quota)")
    p.add_argument("--keyword", help="optional target keyword to look for in title/H1/description")
    p.add_argument(
        "--user-agent", help="override the User-Agent (default identifies this tool honestly)"
    )
    p.add_argument(
        "--format",
        choices=[*FORMATS, "all"],
        default="markdown",
        help="report format (default markdown)",
    )
    p.add_argument(
        "--out", help="output file (single format) or directory (--format all); default stdout"
    )
    p.add_argument(
        "--fail-on",
        choices=list(FAIL_LEVELS),
        default="never",
        help="exit 1 if a finding at/above this severity exists",
    )
    p.add_argument(
        "-v", "--verbose", action="store_true", help="log requests and check errors to stderr"
    )
    p.add_argument("--version", action="version", version=f"seo-audit {__version__}")
    return p


def _write(fmt: str, text: str, out: str | None, multi: bool) -> None:
    if out is None:
        sys.stdout.write(text)
        return
    path = Path(out)
    if multi or path.is_dir():
        path.mkdir(parents=True, exist_ok=True)
        path = path / f"seo-audit.{EXTENSIONS[fmt]}"
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING, format="%(name)s: %(message)s"
    )
    if args.format == "all" and args.out is None:
        print("error: --format all needs --out DIR", file=sys.stderr)
        return 2
    options = AuditOptions(
        keyword=args.keyword, crawl=args.crawl, max_pages=args.max_pages, max_depth=args.depth,
        delay=args.delay, timeout=args.timeout, render=args.render, psi=args.psi, psi_key=args.psi_key,
        check_links=args.check_links, seed_sitemap=args.use_sitemap,
        chromium_path=args.chromium_path, user_agent=args.user_agent,
    )  # fmt: skip
    try:
        result = run_audit(args.url, options)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    formats = list(FORMATS) if args.format == "all" else [args.format]
    for fmt in formats:
        _write(fmt, render(result, fmt), args.out, multi=args.format == "all")
    if result.start_page_failed:
        print(
            f"error: could not fetch {result.url}: {result.pages[0].fetch.error if result.pages else 'no response'}",
            file=sys.stderr,
        )
        return 2
    threshold = FAIL_LEVELS[args.fail_on]
    if threshold is not None and any(f.severity.rank <= threshold for f in result.findings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
