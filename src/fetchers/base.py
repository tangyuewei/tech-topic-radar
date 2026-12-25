from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any
import requests

from ..models import FetchResult, SourceHealth

LOG = logging.getLogger("radar.fetch")


class Fetcher:
    def __init__(self, cfg: dict[str, Any], defaults: dict[str, Any]):
        self.cfg = cfg
        self.defaults = defaults
        self._local = threading.local()
        self.defaults = defaults
        self.timeout = defaults.get("timeout_seconds", 15)
        self.token = __import__("os").environ.get("GITHUB_TOKEN", "")

    @property
    def session(self) -> requests.Session:
        if not hasattr(self._local, "session"):
            s = requests.Session()
            s.headers.update({
                "User-Agent": self.defaults.get("user_agent", "TechTopicRadar/1.0"),
                "Accept": "*/*",
            })
            if self.token:
                s.headers["Authorization"] = f"Bearer {self.token}"
            self._local.session = s
        return self._local.session

    def get(self, url: str, params: dict[str, Any] | None = None,
            extra_headers: dict[str, str] | None = None, retries: int = 1) -> requests.Response:
        last_err = None
        for attempt in range(retries + 1):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout,
                                        headers=extra_headers or {})
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                resp.raise_for_status()
                return resp
            except Exception as exc:  # noqa: BLE001 - 单源失败不应中断整体
                last_err = exc
                if attempt < retries:
                    time.sleep(1.0 * (attempt + 1))
        raise last_err or RuntimeError("fetch failed")

    def parse_date(self, value: Any) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, (int, float)):
            dt = datetime.fromtimestamp(value, tz=timezone.utc)
        else:
            s = str(value).strip()
            if not s:
                return None
            try:
                dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            except ValueError:
                from email.utils import parsedate_to_datetime
                try:
                    dt = parsedate_to_datetime(s)
                except Exception:  # noqa: BLE001
                    return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    def result(self, url: str, title: str, published_at: Any = None,
               raw_score: float = 0.0, snippet: str = "",
               extra: dict[str, Any] | None = None) -> FetchResult:
        return FetchResult(
            source_id=self.cfg["id"],
            tier=self.cfg["tier"],
            source_name=self.cfg.get("name", self.cfg["id"]),
            url=url,
            title=title,
            published_at=self.parse_date(published_at),
            raw_score=raw_score,
            snippet=snippet,
            extra=extra or {},
        )

    def fetch(self) -> list[FetchResult]:
        raise NotImplementedError


def run_source(fetcher: Fetcher) -> tuple[list[FetchResult], SourceHealth]:
    t0 = time.monotonic()
    try:
        rows = fetcher.fetch()
        return rows, SourceHealth(
            source_id=fetcher.cfg["id"], ok=True, items=len(rows),
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    except Exception as exc:  # noqa: BLE001
        LOG.warning("source %s failed: %s", fetcher.cfg["id"], exc)
        return [], SourceHealth(
            source_id=fetcher.cfg["id"], ok=False, error=str(exc)[:300],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )


def parallel_map(func, items, max_workers: int = 6) -> list:
    """并发执行轻量的 HTTP 子任务，保持结果顺序；单个异常由调用方吞掉。"""
    items = list(items)
    if not items:
        return []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(pool.map(func, items))
