"""Optional Core Web Vitals field data from the PageSpeed Insights API (v5).

Uses ``loadingExperience`` (real-user CrUX data). ``CUMULATIVE_LAYOUT_SHIFT_SCORE`` is reported
by the API multiplied by 100, so it is divided by 100 here. No key is needed for light use but the
unauthenticated quota is small; pass ``--psi-key`` for more. Failures never abort an audit.
"""

from __future__ import annotations

import json
import logging
from typing import Any
from urllib.parse import urlencode

from seo_audit.fetcher import Fetcher

log = logging.getLogger("seo_audit.psi")
ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
_METRICS = {
    "LARGEST_CONTENTFUL_PAINT_MS": "LCP",
    "INTERACTION_TO_NEXT_PAINT": "INP",
    "CUMULATIVE_LAYOUT_SHIFT_SCORE": "CLS",
}


def parse_psi(payload: dict[str, Any]) -> dict[str, dict[str, object]]:
    metrics = (payload.get("loadingExperience") or {}).get("metrics") or {}
    out: dict[str, dict[str, object]] = {}
    for key, name in _METRICS.items():
        m = metrics.get(key)
        if not m:
            continue
        pct = m.get("percentile")
        if name == "CLS" and isinstance(pct, (int, float)):
            pct = round(pct / 100, 3)
        out[name] = {"percentile": pct, "category": m.get("category", "")}
    return out


def fetch_psi(
    fetcher: Fetcher, url: str, key: str | None = None
) -> tuple[dict[str, dict[str, object]] | None, str | None]:
    """Return ``(metrics, error)``; ``metrics`` is None when unavailable (no field data / API error)."""
    params = {"url": url, "strategy": "mobile", "category": "performance"}
    if key:
        params["key"] = key
    res = fetcher.get(f"{ENDPOINT}?{urlencode(params)}", max_bytes=4 * 1024 * 1024)
    if res.error or res.status is None:
        return None, f"PageSpeed Insights unreachable: {res.error}"
    if res.status != 200:
        return None, f"PageSpeed Insights returned HTTP {res.status}" + (
            " (quota - use --psi-key)" if res.status == 429 else ""
        )
    try:
        metrics = parse_psi(json.loads(res.text))
    except (json.JSONDecodeError, AttributeError):
        return None, "PageSpeed Insights returned invalid JSON"
    if not metrics:
        return None, "no field (CrUX) data for this URL - too little real-user traffic"
    return metrics, None
