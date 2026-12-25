from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date, datetime, timezone, timedelta
from typing import Any

CST = timezone(timedelta(hours=8))


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def today_cst() -> date:
    return datetime.now(CST).date()


@dataclass
class FetchResult:
    source_id: str
    tier: str
    source_name: str
    url: str
    title: str
    published_at: datetime | None = None
    raw_score: float = 0.0
    snippet: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    uid: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["published_at"] = self.published_at.isoformat() if self.published_at else None
        return d


@dataclass
class ScoredTopic:
    uid: str
    title: str
    url: str
    source_id: str
    source_name: str
    tier: str
    published_at: str | None
    score: float
    grade: str
    topic_id: str
    topic_name: str
    group: str
    angles: list[str]
    reasons: list[str]
    snippet: str
    related: list[dict[str, str]] = field(default_factory=list)
    collision: dict[str, Any] | None = None
    ai: dict[str, Any] | None = None
    first_seen: str = ""
    raw_score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SourceHealth:
    source_id: str
    ok: bool
    items: int = 0
    error: str = ""
    duration_ms: int = 0
    checked_at: str = field(default_factory=lambda: utcnow().isoformat())
