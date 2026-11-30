from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import UTC, datetime

from news_api.platform.errors import InvalidCursor


@dataclass(frozen=True)
class Cursor:
    score: float
    published_at: datetime
    article_id: str
    as_of: datetime


def encode_cursor(score: float, published_at: datetime, article_id: str, as_of: datetime) -> str:
    """``score`` is the decayed rank score at ``as_of``; both travel with the cursor.

    The score is not rounded: the next page compares against it in SQL, and a rounded
    value would repeat or skip the boundary row.
    """
    payload = {
        "v": 2,
        "s": float(score),
        "p": published_at.astimezone(UTC).isoformat(),
        "i": str(article_id),
        "t": as_of.astimezone(UTC).isoformat(),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(value: str | None) -> Cursor | None:
    if not value:
        return None
    if len(value) > 512:
        raise InvalidCursor("Cursor is too long.")
    padded = value + "=" * (-len(value) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        payload = json.loads(raw)
    except (binascii.Error, ValueError, UnicodeDecodeError) as exc:
        raise InvalidCursor("Cursor is malformed.") from exc
    if not isinstance(payload, dict) or payload.get("v") != 2:
        raise InvalidCursor("Unsupported cursor version.")
    try:
        score = float(payload["s"])
        published_at = datetime.fromisoformat(str(payload["p"]))
        article_id = str(payload["i"])
        as_of = datetime.fromisoformat(str(payload["t"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidCursor("Cursor is malformed.") from exc
    if published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=UTC)
    if as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=UTC)
    return Cursor(score=score, published_at=published_at, article_id=article_id, as_of=as_of)
