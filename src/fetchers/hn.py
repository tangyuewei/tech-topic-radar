from __future__ import annotations

from datetime import timedelta
import requests

from ..models import FetchResult, utcnow
from .base import Fetcher, parallel_map


class HnAlgoliaFetcher(Fetcher):
    def fetch(self) -> list[FetchResult]:
        since = (utcnow() - timedelta(days=3)).timestamp()
        batches = parallel_map(lambda q: self._fetch_query(q, since),
                               self.cfg.get("queries", []), max_workers=6)
        return [x for batch in batches for x in batch]

    def _fetch_query(self, q: str, since: float) -> list[FetchResult]:
        out: list[FetchResult] = []
        threshold = self.cfg.get("points_threshold", 10)
        try:
            resp = self.get(
                "https://hn.algolia.com/api/v1/search_by_date",
                params={"query": q, "tags": "story",
                        "numericFilters": f"created_at_i>{int(since)}",
                        "hitsPerPage": self.cfg.get("hits_per_query", 20)},
            )
            hits = resp.json().get("hits", [])
        except (requests.RequestException, ValueError):
            return []
        for h in hits:
            title = h.get("title") or ""
            if not title:
                continue
            points = int(h.get("points") or 0)
            comments = int(h.get("num_comments") or 0)
            if points + comments * 2 < threshold:
                continue
            url = h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}"
            out.append(self.result(
                url=url, title=f"[HN] {title}",
                published_at=h.get("created_at"),
                raw_score=min(20.0, points / 25.0 + comments / 20.0),
                snippet=(h.get("story_text") or "")[:300],
                extra={"hn_points": points, "hn_comments": comments,
                       "hn_url": f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                       "query": q},
            ))
        return out


class HnFirebaseFetcher(Fetcher):
    def fetch(self) -> list[FetchResult]:
        limit = self.cfg.get("limit", 60)
        try:
            ids = self.get("https://hacker-news.firebaseio.com/v0/topstories.json").json()[:limit]
        except (requests.RequestException, ValueError):
            return []
        pairs = parallel_map(lambda sid: (sid, self._fetch_item(sid)), ids, max_workers=10)
        out: list[FetchResult] = []
        for sid, item in pairs:
            if not isinstance(item, dict) or not item.get("title"):
                continue
            url = item.get("url") or f"https://news.ycombinator.com/item?id={sid}"
            points = int(item.get("score") or 0)
            comments = int(item.get("descendants") or 0)
            out.append(self.result(
                url=url, title=f"[HN] {item['title']}",
                published_at=item.get("time"),
                raw_score=min(20.0, points / 25.0 + comments / 20.0),
                extra={"hn_points": points, "hn_comments": comments,
                       "hn_url": f"https://news.ycombinator.com/item?id={sid}"},
            ))
        return out

    def _fetch_item(self, sid: int) -> dict:
        try:
            return self.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json").json()
        except (requests.RequestException, ValueError):
            return {}
