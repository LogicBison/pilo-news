"""Rule-based article text extraction from HTML (stdlib only, no AI).

Deterministic: the same page always yields the same text. It prefers the
`<article>` element, then `<main>`, then every paragraph on the page, and drops
navigation, scripts, forms, comments, share bars and other boilerplate.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin

MAX_CHARS = 200_000
MIN_CHARS = 200  # below this the page is a stub, a paywall or script-rendered

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
SKIP_TAGS = {
    "script", "style", "noscript", "template", "svg", "iframe", "form", "nav", "header",
    "footer", "aside", "button", "select", "dialog", "canvas", "audio", "video", "head",
}  # fmt: skip
BLOCK_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "pre", "figcaption"}
NOISE = re.compile(
    r"(comment|share|social|cookie|consent|newsletter|subscribe|promo|advert|sponsor|"
    r"sidebar|breadcrumb|related|recommend|menu|popup|modal|paywall|signup|banner)",
    re.IGNORECASE,
)


class _Extractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []  # (tag, skips)
        self.skip_depth = 0
        self.scope_depth = {"article": 0, "main": 0}
        self.block: list[str] = []
        self.block_tag = ""
        self.found: dict[str, list[str]] = {"article": [], "main": [], "other": []}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in VOID:
            if tag == "br" and self.block_tag:
                self.block.append(" ")
            return
        marker = " ".join(value or "" for key, value in attrs if key in ("class", "id", "role"))
        skips = tag in SKIP_TAGS or bool(marker and NOISE.search(marker))
        if tag in BLOCK_TAGS:
            self._flush()
            if not skips and not self.skip_depth:
                self.block_tag = tag
        self.stack.append((tag, skips))
        if skips:
            self.skip_depth += 1
        if tag in self.scope_depth and not skips:
            self.scope_depth[tag] += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID or not any(open_tag == tag for open_tag, _ in self.stack):
            return
        while self.stack:
            open_tag, skips = self.stack.pop()
            if open_tag in BLOCK_TAGS:
                self._flush()
            if skips:
                self.skip_depth -= 1
            if open_tag in self.scope_depth and not skips:
                self.scope_depth[open_tag] -= 1
            if open_tag == tag:
                break

    def handle_data(self, data: str) -> None:
        if self.block_tag and not self.skip_depth:
            self.block.append(data)

    def _flush(self) -> None:
        if not self.block_tag:
            self.block = []
            return
        text = re.sub(r"\s+", " ", "".join(self.block)).strip()
        heading = self.block_tag.startswith("h") and len(self.block_tag) == 2
        if text and (heading or len(text) >= 25):
            scope = (
                "article"
                if self.scope_depth["article"]
                else "main"
                if self.scope_depth["main"]
                else "other"
            )
            self.found[scope].append(text)
        self.block, self.block_tag = [], ""


def _body_chars(paragraphs: list[str]) -> int:
    return sum(len(item) for item in paragraphs)


def extract_text(html: str) -> str:
    """Return the article text, or an empty string when the page has none."""
    parser = _Extractor()
    parser.feed(html)
    parser.close()
    parser._flush()
    for scope in ("article", "main", "other"):
        paragraphs = parser.found[scope]
        if _body_chars(paragraphs) >= MIN_CHARS:
            break
    else:
        return ""
    unique = list(dict.fromkeys(paragraphs))
    return "\n\n".join(unique)[:MAX_CHARS].strip()


_JSON_SCRIPT = re.compile(
    r"<script[^>]*type=[\"']application/(?:ld\+)?json[\"'][^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)
_AMP_LINK = re.compile(r"<link\b[^>]*rel=[\"']amphtml[\"'][^>]*>", re.IGNORECASE)
_HREF = re.compile(r"href=[\"']([^\"']+)[\"']", re.IGNORECASE)


def _bodies(node: object) -> list[str]:
    """Every `articleBody` string in a decoded JSON document (JSON-LD, Next.js data)."""
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "articleBody" and isinstance(value, str):
                found.append(value)
            else:
                found += _bodies(value)
    elif isinstance(node, list):
        for item in node:
            found += _bodies(item)
    return found


def extract_embedded_text(html: str) -> str:
    """Article text shipped as data inside the page, for script-rendered sites.

    Reads `articleBody` from JSON-LD and embedded JSON state. Nothing is executed.
    """
    best = ""
    for match in _JSON_SCRIPT.finditer(html):
        try:
            document = json.loads(match.group(1))
        except ValueError:
            continue
        for body in _bodies(document):
            text = extract_text(f"<article>{body}</article>") if "<" in body else ""
            if not text:
                text = re.sub(r"[ \t]+", " ", body).strip()
                text = re.sub(r"\n{3,}", "\n\n", text)
            if len(text) >= MIN_CHARS and len(text) > len(best):
                best = text
    return best[:MAX_CHARS]


def find_amp_url(html: str, base_url: str) -> str | None:
    """The page's declared AMP twin, which is usually server-rendered."""
    tag = _AMP_LINK.search(html)
    href = _HREF.search(tag.group(0)) if tag else None
    return urljoin(base_url, href.group(1)) if href else None
