from __future__ import annotations

from datetime import date, timedelta
from difflib import SequenceMatcher
import re
from typing import Any

from ..models import FetchResult
from .normalize import normalize_title

TIER_ORDER = {"T0": 0, "T1": 1, "T2": 2, "T3": 3}


def tokens(text: str) -> set[str]:
    zh = set(re.findall(r"[\u4e00-\u9fff]{2,}", text))
    en = set(re.findall(r"[a-z0-9]{3,}", normalize_title(text)))
    return zh | en


def title_similarity(a: str, b: str) -> float:
    na, nb = normalize_title(a), normalize_title(b)
    if not na or not nb:
        return 0.0
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = tokens(a), tokens(b)
    jac = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
    return max(seq, jac)


def filter_seen(items: list[FetchResult], seen: dict[str, str],
                window_days: int) -> tuple[list[FetchResult], dict[str, str]]:
    today = date.today()
    cutoff = (today - timedelta(days=window_days)).isoformat()
    fresh_seen = {k: v for k, v in seen.items() if v >= cutoff}
    out = []
    for item in items:
        if item.uid in fresh_seen:
            continue
        fresh_seen[item.uid] = today.isoformat()
        out.append(item)
    return out, fresh_seen


def cluster_items(items: list[FetchResult], threshold: float) -> list[FetchResult]:
    """跨源事件聚类：相似标题合并，选 T0 优先且热度高者为主条目。"""
    items = sorted(items, key=lambda x: (TIER_ORDER.get(x.tier, 9), -x.raw_score))
    reps: list[FetchResult] = []
    for item in items:
        matched = None
        for rep in reps:
            if title_similarity(item.title, rep.title) >= threshold:
                matched = rep
                break
        if matched is None:
            item.extra["related"] = []
            reps.append(item)
        else:
            matched.extra.setdefault("related", []).append({
                "title": item.title, "url": item.url,
                "source_name": item.source_name, "tier": item.tier,
            })
            matched.extra["cross_source_count"] = (
                matched.extra.get("cross_source_count", 1) + 1
            )
            for key in ("hn_points", "hn_comments", "github_stars_day"):
                if key in item.extra:
                    matched.extra[key] = max(matched.extra.get(key, 0), item.extra[key])
    return reps
