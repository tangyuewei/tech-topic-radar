from __future__ import annotations

import re
from pathlib import Path
from typing import Any
import requests
import yaml

from ..config import ROOT, env_first

ROW_RE = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|")
FRONT_RE = re.compile(r"^---\s*\n(.*?)\n---", re.DOTALL)


def parse_published_index(text: str) -> list[dict[str, str]]:
    rows = []
    for line in text.splitlines():
        m = ROW_RE.match(line.strip())
        if m:
            date_s, slug, title, tags = (x.strip() for x in m.groups())
            rows.append({"date": date_s, "slug": slug, "title": title, "tags": tags})
    return rows


def parse_posts_dir(path: Path) -> list[dict[str, str]]:
    rows = []
    for md in path.rglob("*.md"):
        try:
            text = md.read_text(encoding="utf-8")
        except OSError:
            continue
        m = FRONT_RE.match(text)
        if not m:
            continue
        try:
            fm = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            continue
        title = str(fm.get("title", md.stem))
        dt = fm.get("date")
        date_s = dt.strftime("%Y-%m-%d") if hasattr(dt, "strftime") else str(dt or "")[:10]
        tags = fm.get("tags") or fm.get("categories") or []
        rows.append({"date": date_s, "slug": md.stem, "title": title,
                     "tags": ",".join(map(str, tags))})
    return rows


def load_blog_index(cfg: dict[str, Any]) -> list[dict[str, str]]:
    if not cfg.get("enabled", True):
        return []
    mode = env_first("BLOG_INDEX_MODE", default=cfg.get("mode", "auto"))
    if mode == "off":
        return []
    url = env_first("BLOG_PUBLISHED_INDEX_URL", default=cfg.get("url", ""))
    posts_dir = env_first("BLOG_POSTS_DIR", default=cfg.get("posts_dir", ""))
    index_path = env_first("BLOG_PUBLISHED_INDEX_PATH", default=cfg.get("published_index_path", ""))

    if mode in ("auto", "url") and url:
        try:
            return parse_published_index(requests.get(url, timeout=12).text)
        except Exception:  # noqa: BLE001
            pass
    if mode in ("auto", "posts_dir") and posts_dir:
        p = Path(posts_dir).expanduser()
        if p.is_dir():
            return parse_posts_dir(p)
    p = Path(index_path).expanduser() if index_path else ROOT / "data" / "published-index.json"
    if p.is_file():
        if p.suffix == ".json":
            import json
            return json.loads(p.read_text(encoding="utf-8"))
        return parse_published_index(p.read_text(encoding="utf-8"))
    return []


def _bigrams(text: str) -> set[str]:
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "", text.lower())
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}


def similarity(a: str, b: str) -> float:
    ga, gb = _bigrams(a), _bigrams(b)
    return len(ga & gb) / len(ga | gb) if (ga | gb) else 0.0


def check_collision(title: str, topic_name: str, index: list[dict[str, str]],
                    penalties: dict[str, int] | None = None) -> dict[str, Any]:
    penalties = penalties or {"high": 8, "medium": 4, "low": 0}
    best = None
    best_sim = 0.0
    for row in index:
        t = row.get("title", "")
        sim = max(similarity(title, t), similarity(topic_name, t) * 0.6)
        if sim > best_sim:
            best_sim = sim
            best = row
    if best is None or best_sim < 0.22:
        return {"level": "none", "penalty": 0, "matches": []}
    level = "high" if best_sim >= 0.48 else ("medium" if best_sim >= 0.32 else "low")
    return {
        "level": level,
        "penalty": penalties.get(level, 0),
        "similarity": round(best_sim, 3),
        "update_candidate": level == "high",
        "matches": [best],
    }
