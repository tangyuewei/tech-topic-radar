from __future__ import annotations

from .base import Fetcher
from .github import GitHubReleasesFetcher, GitHubSearchFetcher
from .rss import RssFetcher, HtmlLinksFetcher
from .hn import HnAlgoliaFetcher, HnFirebaseFetcher
from .others import ArxivFetcher, DevtoFetcher, NewsnowFetcher

REGISTRY: dict[str, type[Fetcher]] = {
    "github_releases": GitHubReleasesFetcher,
    "github_search": GitHubSearchFetcher,
    "rss": RssFetcher,
    "html_links": HtmlLinksFetcher,
    "hn_algolia": HnAlgoliaFetcher,
    "hn_firebase": HnFirebaseFetcher,
    "arxiv": ArxivFetcher,
    "devto": DevtoFetcher,
    "newsnow": NewsnowFetcher,
}


def build_fetchers(sources_cfg: dict, only: list[str] | None = None) -> list[Fetcher]:
    defaults = sources_cfg.get("defaults", {})
    result = []
    for cfg in sources_cfg.get("sources", []):
        if not cfg.get("enabled", False):
            continue
        if only and cfg["id"] not in only:
            continue
        cls = REGISTRY.get(cfg.get("type", ""))
        if cls is None:
            continue
        result.append(cls(cfg, defaults))
    return result
