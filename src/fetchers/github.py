from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import timedelta
import requests

from ..models import FetchResult, utcnow
from .base import Fetcher, parallel_map

ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}


class GitHubReleasesFetcher(Fetcher):
    def fetch(self) -> list[FetchResult]:
        max_per_repo = self.cfg.get("max_items_per_repo", 6)
        batches = parallel_map(lambda repo: self._fetch_repo(repo, max_per_repo),
                               self.cfg.get("repos", []), max_workers=6)
        return [x for batch in batches for x in batch]

    def _fetch_repo(self, repo: str, max_per_repo: int) -> list[FetchResult]:
        out: list[FetchResult] = []
        try:
            resp = self.get(f"https://github.com/{repo}/releases.atom")
            root = ET.fromstring(resp.content)
            for entry in root.findall("a:entry", ATOM_NS)[:max_per_repo]:
                title_el = entry.find("a:title", ATOM_NS)
                link_el = entry.find("a:link", ATOM_NS)
                updated_el = entry.find("a:updated", ATOM_NS)
                summary_el = entry.find("a:summary", ATOM_NS)
                if title_el is None or link_el is None:
                    continue
                title = (title_el.text or "").strip()
                href = link_el.attrib.get("href", "")
                if not title or not href:
                    continue
                out.append(self.result(
                    url=href,
                    title=f"[{repo}] {title}",
                    published_at=updated_el.text if updated_el is not None else None,
                    raw_score=12.0,
                    snippet=(summary_el.text or "")[:300].strip() if summary_el is not None else "",
                    extra={"repo": repo, "kind": "release"},
                ))
        except Exception:  # noqa: BLE001 - 单个仓库失败不影响其他仓库
            return []
        return out


class GitHubSearchFetcher(Fetcher):
    def fetch(self) -> list[FetchResult]:
        since = (utcnow() - timedelta(days=14)).date().isoformat()
        batches = parallel_map(lambda q: self._fetch_query(q.replace("{since}", since)),
                               self.cfg.get("queries", []), max_workers=4)
        return [x for batch in batches for x in batch]

    def _fetch_query(self, query: str) -> list[FetchResult]:
        out: list[FetchResult] = []
        try:
            resp = self.get("https://api.github.com/search/repositories",
                            params={"q": query, "sort": "stars", "order": "desc",
                                    "per_page": self.cfg.get("max_items_per_query", 15)})
            data = resp.json()
        except (requests.RequestException, ValueError):
            return []
        for item in data.get("items", []):
            out.append(self.result(
                url=item.get("html_url", ""),
                title=f"[GitHub] {item.get('full_name', '')} — {item.get('description', '')}".strip(" —"),
                published_at=item.get("created_at"),
                raw_score=min(20.0, float(item.get("stargazers_count", 0)) / 100.0),
                snippet=(item.get("description") or "")[:300],
                extra={"stars": item.get("stargazers_count", 0), "kind": "repo"},
            ))
        return out
