"""Rule-based article text extraction from HTML (stdlib only, no AI).

Deterministic: the same page always yields the same text. It prefers the
`<article>` element, then `<main>`, then every paragraph on the page, and drops
navigation, scripts, forms, comments, share bars and other boilerplate.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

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
