from __future__ import annotations

import re
import feedparser
from bs4 import BeautifulSoup

from ..models import FetchResult
from .base import Fetcher, parallel_map


def clean_html(text: str, limit: int = 320) -> str:
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()[:limit]


class RssFetcher(Fetcher):
    def fetch(self) -> list[FetchResult]:
        batches = parallel_map(self._fetch_feed, self.cfg.get("feeds", []), max_workers=6)
        return [x for batch in batches for x in batch]

    def _fetch_feed(self, feed: dict) -> list[FetchResult]:
        out: list[FetchResult] = []
        name = feed.get("name", "RSS")
        url = feed["url"]
        try:
            resp = self.get(url)
            parsed = feedparser.parse(resp.content)
        except Exception:  # noqa: BLE001
            return []
        limit = self.defaults.get("max_items_per_source", 40)
        for entry in parsed.entries[:limit]:
            title = clean_html(entry.get("title", ""), 220)
            link = entry.get("link", "")
            if not title or not link:
                continue
            summary = clean_html(entry.get("summary") or entry.get("description", ""), 320)
            published = entry.get("published_parsed") or entry.get("updated_parsed")
            score = 10.0
            for tag in entry.get("tags", []):
                if isinstance(tag, dict) and tag.get("term"):
                    score += 0.5
            out.append(self.result(
                url=link, title=f"[{name}] {title}",
                published_at=published, raw_score=min(score, 14.0),
                snippet=summary,
                extra={"feed": name, "feed_url": url},
            ))
        return out


class HtmlLinksFetcher(Fetcher):
    """官方新闻列表页（无 RSS 时）的链接提取。"""
    def fetch(self) -> list[FetchResult]:
        from urllib.parse import urljoin
        resp = self.get(self.cfg["url"])
        soup = BeautifulSoup(resp.text, "html.parser")
        prefix = self.cfg.get("link_prefix", "/news/")
        seen: set[str] = set()
        out: list[FetchResult] = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if prefix not in href:
                continue
            full = urljoin(self.cfg["url"], href)
            if full in seen:
                continue
            seen.add(full)
            title = clean_html(a.get_text(" "), 220)
            if len(title) < 8:
                continue
            out.append(self.result(url=full, title=f"[Anthropic] {title}",
                                   raw_score=14.0, snippet=title[:300]))
            if len(out) >= self.cfg.get("max_items", 20):
                break
        return out
