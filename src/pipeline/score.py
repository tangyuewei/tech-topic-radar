from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from ..models import FetchResult, ScoredTopic, utcnow
from .blog_index import check_collision


def _heat(item: FetchResult, cfg: dict[str, Any]) -> tuple[float, list[str]]:
    caps = cfg.get("heat_caps", {})
    ex = item.extra
    parts = [
        ("HN points", ex.get("hn_points", 0), caps.get("hn_points", 500), 0.45),
        ("HN comments", ex.get("hn_comments", 0), caps.get("hn_comments", 200), 0.20),
        ("stars", ex.get("github_stars_day", 0), caps.get("github_stars_day", 500), 0.20),
        ("cross-source", ex.get("cross_source_count", 1), caps.get("cross_source_count", 4), 0.15),
    ]
    total = 0.0
    reasons = []
    for label, value, cap, weight in parts:
        if value and value > 0:
            total += min(1.0, float(value) / max(1.0, float(cap))) * weight
    # 原始热度分（如 GitHub release / RSS tag）作为补充
    total = max(total, min(1.0, item.raw_score / 15.0) * 0.7)
    return round(total * 20.0, 2), reasons


def _freshness(published_at: datetime | None, cfg: dict[str, Any]) -> float:
    if published_at is None:
        return 9.0
    age_h = max(0.0, (utcnow() - published_at).total_seconds() / 3600.0)
    half_life = max(1.0, float(cfg.get("freshness_half_life_hours", 24)))
    return round(15.0 * math.exp(-math.log(2) * age_h / half_life), 2)


def score_item(item: FetchResult, match: dict[str, Any], cfg: dict[str, Any],
               blog_index: list[dict[str, str]], sources_cfg: dict[str, Any],
               groups: dict[str, Any], first_seen: str) -> ScoredTopic:
    w = cfg.get("weights", {})
    tier_scores = sources_cfg.get("tiers", {})
    reasons: list[str] = []

    authority = float(tier_scores.get(item.tier, {}).get("score", 5))
    reasons.append(f"信源 {item.tier} {item.source_name} +{authority:.0f}")

    topic_match = min(20.0, float(match.get("match_score", 0)) * 3.0)
    reasons.append(f"赛道 {match['topic_name']} 命中 {match['match_hits']} 词 +{topic_match:.1f}")

    heat, _ = _heat(item, cfg)
    reasons.append(f"热度 +{heat:.1f}")

    freshness = _freshness(item.published_at, cfg)
    reasons.append(f"时效 +{freshness:.1f}")

    collision = check_collision(item.title, match["topic_name"], blog_index,
                                cfg.get("collision_penalty"))
    # 可写性：版本号/数字/可复现信号加分，撞题扣分
    writability = 9.0
    if any(k in item.title.lower() for k in ("v1", "v2", "release", "1.", "2.", "3.", "4.", "benchmark", "evaluation")):
        writability += 4.0
        reasons.append("含版本号/评测信号 +4")
    if item.extra.get("kind") in ("release", "paper", "repo"):
        writability += 4.0
        reasons.append("一手可复现材料 +4")
    writability = max(0.0, min(15.0, writability - collision["penalty"]))
    if collision["penalty"]:
        reasons.append(f"与已发文章相近 {collision['level']} -{collision['penalty']}")

    weight = float(groups.get(match["group"], {}).get("audience_weight", 1.0))
    audience = min(10.0, 10.0 * weight / 1.35)
    reasons.append(f"受众契合 +{audience:.1f}")

    total = authority + topic_match + heat + freshness + writability + audience
    grades = cfg.get("grades", {"A": 80, "B": 65})
    grade = "A" if total >= grades["A"] else ("B" if total >= grades["B"] else "C")

    from ..pipeline.normalize import to_cst_iso
    return ScoredTopic(
        uid=item.uid,
        title=item.title,
        url=item.url,
        source_id=item.source_id,
        source_name=item.source_name,
        tier=item.tier,
        published_at=to_cst_iso(item.published_at),
        score=round(total, 1),
        grade=grade,
        topic_id=match["topic_id"],
        topic_name=match["topic_name"],
        group=match["group"],
        angles=match.get("angles", []),
        reasons=reasons,
        snippet=item.snippet[:300],
        related=item.extra.get("related", []),
        collision=collision if collision["matches"] else None,
        first_seen=first_seen,
        raw_score=item.raw_score,
    )
