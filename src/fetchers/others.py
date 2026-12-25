from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from datetime import timedelta
import requests

from ..models import FetchResult, utcnow
from .base import Fetcher, parallel_map
from .rss import clean_html

ATOM = {"a": "http://www.w3.org/2005/Atom"}


class ArxivFetcher(Fetcher):
    def fetch(self) -> list[FetchResult]:
        out: list[FetchResult] = []
        interval = self.cfg.get("request_interval_seconds", 3)
        for idx, q in enumerate(self.cfg.get("queries", [])):
            if idx:
                time.sleep(interval)
            try:
                resp = self.get("https://export.arxiv.org/api/query",
                                params={"search_query": q, "start": 0,
                                        "max_results": self.cfg.get("max_results", 12),
                                        "sortBy": "submittedDate", "sortOrder": "descending"})
                root = ET.fromstring(resp.content)
            except (requests.RequestException, ET.ParseError):
                continue
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns):
                title = clean_html(entry.findtext("atom:title", "", ns), 220)
                link = entry.findtext("atom:id", "", ns)
                summary = clean_html(entry.findtext("atom:summary", "", ns), 300)
                published = entry.findtext("atom:published", "", ns)
                if title and link:
                    out.append(self.result(url=link, title=f"[arXiv] {title}",
                                           published_at=published, raw_score=11.0,
                                           snippet=summary, extra={"kind": "paper"}))
        return out


class DevtoFetcher(Fetcher):
    def fetch(self) -> list[FetchResult]:
        batches = parallel_map(self._fetch_tag, self.cfg.get("tags", []), max_workers=4)
        return [x for batch in batches for x in batch]

    def _fetch_tag(self, tag: str) -> list[FetchResult]:
        out: list[FetchResult] = []
        try:
            data = self.get("https://dev.to/api/articles",
                            params={"tag": tag, "per_page": self.cfg.get("per_page", 15),
                                    "top": 3}).json()
        except (requests.RequestException, ValueError):
            return []
        for item in data:
                out.append(self.result(
                    url=item.get("url", ""),
                    title=f"[Dev.to] {item.get('title', '')}",
                    published_at=item.get("published_at"),
                    raw_score=min(15.0, (item.get("positive_reactions_count") or 0) / 10.0),
                    snippet=(item.get("description") or "")[:300],
                    extra={"tag": tag, "reactions": item.get("positive_reactions_count", 0)},
                ))
        return out


class NewsnowFetcher(Fetcher):
    """可选中文热榜适配器（默认关闭，需先核实实例可用性）。"""
    def fetch(self) -> list[FetchResult]:
        out: list[FetchResult] = []
        base = self.cfg.get("base_url", "").rstrip("/")
        for platform in self.cfg.get("platforms", []):
            try:
                data = self.get(f"{base}?id={platform}").json()
            except (requests.RequestException, ValueError):
                continue
            for item in (data.get("data") or [])[:30]:
                title = item.get("title", "")
                url = item.get("url") or item.get("mobileUrl") or ""
                if not title:
                    continue
                out.append(self.result(url=url or f"https://newsnow.busiyi.world/#/platform/{platform}",
                                       title=f"[{platform}] {title}",
                                       raw_score=8.0, extra={"platform": platform}))
        return out
