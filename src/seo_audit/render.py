"""Optional JavaScript rendering with Playwright (``pip install seo-web-crawler[render]``)."""

from __future__ import annotations

from dataclasses import dataclass


class RenderUnavailable(RuntimeError):
    """Playwright (or its browser) is not installed / could not start."""


@dataclass
class RenderedPage:
    html: str
    final_url: str
    status: int | None


def render_page(
    url: str, *, user_agent: str, timeout: float = 30.0, chromium_path: str | None = None
) -> RenderedPage:
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RenderUnavailable(
            "JS rendering needs Playwright: pip install 'seo-web-crawler[render]' && playwright install chromium"
        ) from exc
    try:
        with sync_playwright() as pw:
            browser = (
                pw.chromium.launch(executable_path=chromium_path)
                if chromium_path
                else pw.chromium.launch()
            )
            try:
                page = browser.new_context(user_agent=user_agent).new_page()
                resp = page.goto(url, wait_until="networkidle", timeout=timeout * 1000)
                return RenderedPage(page.content(), page.url, resp.status if resp else None)
            finally:
                browser.close()
    except PlaywrightError as exc:
        raise RenderUnavailable(
            f"Playwright could not render {url}: {str(exc).splitlines()[0]}"
        ) from exc
