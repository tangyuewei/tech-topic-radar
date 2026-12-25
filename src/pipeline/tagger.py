from __future__ import annotations

import re
from typing import Any

from ..models import FetchResult


def _compile(words: list[str], english: bool) -> list[re.Pattern[str]]:
    out = []
    for w in words:
        w = w.strip()
        if not w:
            continue
        pat = r"(?<![a-z0-9])" + re.escape(w.lower()) + r"(?![a-z0-9])" if english else re.escape(w.lower())
        out.append(re.compile(pat, re.IGNORECASE))
    return out


class Tagger:
    def __init__(self, topics_cfg: dict[str, Any]):
        self.topics = topics_cfg.get("topics", [])
        self.groups = topics_cfg.get("groups", {})
        self.global_exclude = [x.lower() for x in topics_cfg.get("global_exclude", [])]
        for t in self.topics:
            kw = t.get("keywords", {})
            t["_en"] = _compile(kw.get("en", []), True)
            t["_zh"] = _compile(kw.get("zh", []), False)
            t["_ex"] = [x.lower() for x in t.get("exclude", [])]

    def match(self, item: FetchResult) -> dict[str, Any] | None:
        text = f"{item.title} {item.snippet}".lower()
        if any(x in text for x in self.global_exclude):
            return None
        best = None
        best_score = 0.0
        for t in self.topics:
            if any(x in text for x in t["_ex"]):
                continue
            en_hits = sum(1 for p in t["_en"] if p.search(text))
            zh_hits = sum(1 for p in t["_zh"] if p.search(text))
            if en_hits + zh_hits == 0:
                continue
            # 标题命中权重更高
            title_hits = sum(1 for p in t["_en"] + t["_zh"] if p.search(item.title.lower()))
            score = en_hits * 2.0 + zh_hits * 1.5 + title_hits * 1.5
            if score > best_score:
                best_score = score
                best = {
                    "topic_id": t["id"],
                    "topic_name": t["name"],
                    "group": t.get("group", ""),
                    "match_score": score,
                    "match_hits": en_hits + zh_hits,
                    "angles": t.get("angles", []),
                }
        return best
