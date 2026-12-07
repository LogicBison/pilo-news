"""Rule-based article text extraction from HTML (stdlib only, no AI).

Deterministic: the same page always yields the same text. It prefers the
`<article>` element, then `<main>`, then every paragraph on the page, and drops
navigation, scripts, forms, comments, share bars and other boilerplate.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from html.parser import HTMLParser
from urllib.parse import urljoin

MAX_CHARS = 200_000
MIN_CHARS = 200  # below this the page is a stub, a paywall or script-rendered
LOGIN_WALL = "publisher login wall"
PAYWALL = "publisher paywall"

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
SKIP_TAGS = {
    "script", "style", "noscript", "template", "svg", "iframe", "form", "nav", "header",
    "footer", "aside", "button", "select", "dialog", "canvas", "audio", "video", "head",
}  # fmt: skip
BLOCK_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "pre", "figcaption"}
# Whole class tokens only. A substring match treats `menu-ani-1` on <body> as a menu
# and `is-highlight-shares` as a share bar, and the article text is thrown away.
_NOISE_WORDS = frozenset(
    "comment share social cookie consent newsletter subscribe promo advert sponsor "
    "sidebar breadcrumb related recommend menu popup modal paywall signup banner login".split()
)


def _noise(tag: str, marker: str) -> bool:
    """True when this element is chrome, not the story.

    A noise word counts when it is the whole class, or one half of a two-part
    class such as ``share-bar``. A longer layout name that merely contains the
    word, such as ``responsive-menu-page-wrapper``, is the page itself.
    ``html`` and ``body`` are never chrome: a theme class there used to hide
    every paragraph.
    """
    if tag in {"html", "body"} or not marker:
        return False
    marker = re.sub(r"(?<!\S)(?:no-paywall|paywall-free)(?!\S)", "", marker.lower())
    for token in marker.split():
        parts = [part for part in re.split(r"[^a-z0-9]+", token) if part]
        if len(parts) == 1 and parts[0] in _NOISE_WORDS:
            return True
        if len(parts) == 2 and any(part in _NOISE_WORDS for part in parts):
            return True
    return False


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
        skips = tag in SKIP_TAGS or _noise(tag, marker)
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


def fragment_text(markup: str) -> str:
    """Text of an HTML fragment (a feed entry's full content); empty when it is a stub."""
    if "<" not in markup:
        paragraphs = [part.strip() for part in re.split(r"\n\s*\n", markup) if part.strip()]
        joined = "\n\n".join(paragraphs)
        return joined[:MAX_CHARS] if len(joined) >= MIN_CHARS else ""
    return extract_text(f"<article>{markup}</article>")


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


def _json_documents(html: str) -> Iterator[object]:
    for match in _JSON_SCRIPT.finditer(html):
        try:
            yield json.loads(match.group(1))
        except (ValueError, RecursionError):
            continue


def extract_embedded_text(html: str) -> str:
    """Article text shipped as data inside the page, for script-rendered sites."""
    return _embedded_text(_json_documents(html))


def _embedded_text(documents: Iterator[object]) -> str:
    best = ""
    for document in documents:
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


_ARTICLE_REGION = re.compile(r"<article\b[^>]*>.*?</article>", re.IGNORECASE | re.DOTALL)
_MAIN_REGION = re.compile(r"<main\b[^>]*>.*?</main>", re.IGNORECASE | re.DOTALL)
_PAGE_CHROME = re.compile(
    r"<!--.*?-->|<(header|footer|aside|nav|script|style|template|noscript)\b[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
_PASSWORD_INPUT = re.compile(
    r"<input\b[^>]*\s+type\s*=\s*(?:[\"']password[\"']|password(?=[\s/>]))",
    re.IGNORECASE,
)
_LOGIN_FORM = re.compile(r"<form\b[^>]*\b(?:login|sign-?in|user-login)\b", re.IGNORECASE)
_PAYWALL_MARKER = re.compile(
    r"<[a-z][^<>]*\s+data-paywall\s*=\s*(?:[\"'](?:true|locked)[\"']|(?:true|locked)(?=[\s/>]))",
    re.IGNORECASE,
)
_OPEN_TAG = re.compile(r"<[a-z][^<>]*>", re.IGNORECASE)
_CLASS_OR_ID = re.compile(r"\s+(?:class|id)\s*=\s*([\"'])(.*?)\1", re.IGNORECASE | re.DOTALL)
_WALL_CLASSES = {"paywall", "metered-paywall", "subscription-wall", "registration-wall"}


def _article_region(html: str) -> str:
    markup = _PAGE_CHROME.sub("", html)
    regions = _ARTICLE_REGION.findall(markup)
    if not regions:
        main = _MAIN_REGION.search(markup)
        regions = [main.group(0)] if main else []
    return "\n".join(regions)


def _restricted_article(node: object) -> bool:
    if isinstance(node, list):
        return any(_restricted_article(item) for item in node)
    if not isinstance(node, dict):
        return False
    kinds = node.get("@type")
    kinds = kinds if isinstance(kinds, list) else [kinds]
    is_article = any(isinstance(kind, str) and kind.lower().endswith("article") for kind in kinds)
    if is_article:
        parts = node.get("hasPart")
        parts = parts if isinstance(parts, list) else [parts]
        for item in [node, *parts]:
            if isinstance(item, dict) and str(item.get("isAccessibleForFree")).lower() == "false":
                return True
    return any(_restricted_article(item) for item in node.values())


def resolve_html(html: str) -> tuple[str, str | None]:
    """Check the article's access restrictions before any extraction fallback."""
    region = _article_region(html)
    if _PASSWORD_INPUT.search(region) or _LOGIN_FORM.search(region):
        return "", LOGIN_WALL
    if _PAYWALL_MARKER.search(region) or any(
        _WALL_CLASSES.intersection(classes.lower().split())
        for tag in _OPEN_TAG.findall(region)
        for _, classes in _CLASS_OR_ID.findall(tag)
    ):
        return "", PAYWALL
    documents = list(_json_documents(html))
    if any(_restricted_article(doc) for doc in documents):
        return "", PAYWALL
    return extract_text(html) or _embedded_text(iter(documents)), None
