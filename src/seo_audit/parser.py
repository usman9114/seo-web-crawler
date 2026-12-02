"""HTML parsing: bytes -> text, and text -> ``PageData`` (standard library only)."""

from __future__ import annotations

import codecs
import re
from html.parser import HTMLParser
from typing import Any

from seo_audit.models import PageData

_CHARSET_HEADER = re.compile(r"charset\s*=\s*['\"]?([\w.:-]+)", re.I)
_CHARSET_META = re.compile(rb"<meta[^>]+charset\s*=\s*['\"]?\s*([\w.:-]+)", re.I)
_WORD = re.compile(r"\w+", re.UNICODE)

VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
    "source", "track", "wbr",
}  # fmt: skip
_SKIP_TEXT = {"script", "style", "noscript", "template", "svg", "head"}
_MIXED_CONTENT_ATTRS = {
    "img": "src", "script": "src", "iframe": "src", "source": "src", "video": "src",
    "audio": "src", "embed": "src", "object": "data", "track": "src",
}  # fmt: skip
_ROOT_IDS = {"root", "app", "__next", "__nuxt", "___gatsby", "svelte"}


def decode_body(body: bytes, content_type: str = "") -> str:
    """Decode HTTP body bytes: BOM, then HTTP charset, then ``<meta charset>``, then UTF-8."""
    if body.startswith(codecs.BOM_UTF8):
        return body[3:].decode("utf-8", errors="replace")
    candidates: list[str] = []
    if m := _CHARSET_HEADER.search(content_type):
        candidates.append(m.group(1))
    if m2 := _CHARSET_META.search(body[:4096]):
        candidates.append(m2.group(1).decode("ascii", errors="ignore"))
    candidates.append("utf-8")
    for name in candidates:
        try:
            codecs.lookup(name)
            return body.decode(name, errors="replace")
        except LookupError:
            continue
    return body.decode("utf-8", errors="replace")


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.page = PageData()
        self._stack: list[str] = []
        self._in_head = False
        self._title: list[str] | None = None
        self._heading: tuple[int, list[str]] | None = None
        self._anchor: dict[str, Any] | None = None
        self._script: dict[str, Any] | None = None
        self._svg_depth = 0
        self._skip_depth = 0
        self._noscript_depth = 0
        self._picture = False
        self._text: list[str] = []

    # --- helpers -------------------------------------------------------------------------
    def _attrs(self, attrs: list[tuple[str, str | None]]) -> dict[str, str]:
        return {k.lower(): (v if v is not None else "") for k, v in attrs}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = self._attrs(attrs)
        p = self.page
        if tag not in VOID:
            self._stack.append(tag)
        if a.get("id") and a["id"] in _ROOT_IDS and a["id"] not in p.root_ids:
            p.root_ids.append(a["id"])
        if "itemscope" in a:
            p.itemscope_count += 1
        if "data-nosnippet" in a:
            p.nosnippet_attr_count += 1
        if tag == "html":
            p.html_lang = a.get("lang") if a.get("lang") is not None else a.get("xml:lang")
        elif tag == "head":
            self._in_head = True
        elif tag == "body":
            p.body_seen = True
            self._in_head = False
        elif tag == "svg":
            self._svg_depth += 1
        elif tag == "title" and self._svg_depth == 0:
            self._title = []
        elif tag == "meta":
            p.metas.append(a)
        elif tag == "base":
            p.base_href = p.base_href or a.get("href")
        elif tag == "link":
            p.links.append(a)
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = (int(tag[1]), [])
        elif tag == "a":
            self._anchor = {
                "href": a.get("href"), "rel": a.get("rel", "").lower().split(),
                "title": a.get("title", ""), "aria_label": a.get("aria-label", ""),
                "target": a.get("target", ""), "text": [], "img_alts": [],
                "has_img": False, "in_nav": "nav" in self._stack,
            }  # fmt: skip
        elif tag == "img":
            self._handle_img(a)
        elif tag == "script":
            self._script = {
                "src": a.get("src"), "type": a.get("type", "").lower(),
                "async": "async" in a, "defer": "defer" in a,
                "in_head": self._in_head, "inline_chars": 0, "buf": [],
            }  # fmt: skip
        elif tag == "noscript":
            self._noscript_depth += 1
        elif tag == "picture":
            self._picture = True
        if tag in _SKIP_TEXT and tag != "head":
            self._skip_depth += 1
        # mixed-content candidates (resolved against https by the check)
        attr = _MIXED_CONTENT_ATTRS.get(tag)
        if attr and a.get(attr, "").lower().startswith("http://"):
            p.http_resources.append((tag, attr, a[attr]))
        if tag == "link" and a.get("href", "").lower().startswith("http://"):
            rel = a.get("rel", "").lower().split()
            if {"stylesheet", "icon", "preload", "modulepreload"} & set(rel):
                p.http_resources.append((tag, "href", a["href"]))

    def _handle_img(self, a: dict[str, str]) -> None:
        src = a.get("src") or a.get("data-src") or ""
        img = {
            "src": src, "alt": a.get("alt"), "width": a.get("width"), "height": a.get("height"),
            "loading": a.get("loading", "").lower(), "fetchpriority": a.get("fetchpriority", "").lower(),
            "srcset": a.get("srcset", ""), "in_picture": self._picture,
            "in_link": self._anchor is not None, "index": len(self.page.images),
            "in_noscript": self._noscript_depth > 0,
        }  # fmt: skip
        self.page.images.append(img)
        if self._anchor is not None:
            self._anchor["has_img"] = True
            self._anchor["img_alts"].append((a.get("alt") or "").strip())

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        p = self.page
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass
        if tag == "head":
            self._in_head = False
        elif tag == "svg":
            self._svg_depth = max(0, self._svg_depth - 1)
        elif tag == "title" and self._title is not None:
            p.title_texts.append(" ".join("".join(self._title).split()))
            self._title = None
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading:
            level, buf = self._heading
            p.headings.append((level, " ".join("".join(buf).split())))
            self._heading = None
        elif tag == "a" and self._anchor is not None:
            self._anchor["text"] = " ".join("".join(self._anchor["text"]).split())
            p.anchors.append(self._anchor)
            self._anchor = None
        elif tag == "script" and self._script is not None:
            s = self._script
            raw = "".join(s.pop("buf"))
            s["inline_chars"] = len(raw)
            if s["type"].split(";")[0].strip() == "application/ld+json":
                p.jsonld_blocks.append(raw)
            p.scripts.append(s)
            self._script = None
        elif tag == "noscript":
            self._noscript_depth = max(0, self._noscript_depth - 1)
        elif tag == "picture":
            self._picture = False
        if tag in _SKIP_TEXT and tag != "head":
            self._skip_depth = max(0, self._skip_depth - 1)

    def handle_data(self, data: str) -> None:
        if self._title is not None:
            self._title.append(data)
        if self._script is not None:
            self._script["buf"].append(data)
            return
        if self._noscript_depth:
            self.page.noscript_chars += len(data.strip())
        if self._heading:
            self._heading[1].append(data)
        if self._anchor is not None:
            self._anchor["text"].append(data)
        if self._skip_depth == 0 and self._title is None and self._svg_depth == 0:
            self._text.append(data)


def parse_html(html: str) -> PageData:
    """Parse an HTML string into ``PageData``. Never raises on malformed markup."""
    c = _Collector()
    try:
        c.feed(html)
        c.close()
    except Exception:
        pass
    page = c.page
    page.text = " ".join(" ".join(c._text).split())
    page.word_count = len(_WORD.findall(page.text))
    return page
