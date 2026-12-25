from __future__ import annotations

import argparse
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import sys

from .config import load_configs, data_path
from .fetchers.base import run_source
from .fetchers.registry import build_fetchers
from .models import ScoredTopic, today_cst, utcnow
from .pipeline.normalize import normalize_results
from .pipeline.dedup import filter_seen, cluster_items
from .pipeline.tagger import Tagger
from .pipeline.blog_index import load_blog_index
from .pipeline.score import score_item
from .pipeline.brief import apply_t3_cap, write_briefs
from .pipeline.llm import enhance
from .storage import load_seen, save_seen, load_index, save_index, write_json_atomic, append_jsonl
from .push.dispatcher import dispatch

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOG = logging.getLogger("radar")


def run(dry_run: bool = False, only: list[str] | None = None,
        push_only: bool = False, llm: bool = True) -> dict:
    cfg = load_configs()
    if push_only:
        idx = load_index()
        brief = {"A": sum(1 for x in idx if x.get("grade") == "A"),
                 "B": sum(1 for x in idx if x.get("grade") == "B"),
                 "top3": [{"title": x["title"], "score": x["score"], "url": x["url"], "grade": x["grade"]}
                          for x in idx if x.get("grade") == "A"][:3],
                 "degraded": []}
        return {"push": dispatch(brief, cfg["push"], force=True)}

    day = today_cst().isoformat()
    seen = load_seen()
    health = []
    raw: list = []

    fetchers = build_fetchers(cfg["sources"], only=only)
    LOG.info("running %d sources (dry_run=%s)", len(fetchers), dry_run)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for rows, h in pool.map(run_source, fetchers):
            raw.extend(rows)
            health.append(h)

    raw = normalize_results(raw)
    scoring = cfg["scoring"]
    new_rows, fresh_seen = filter_seen(raw, seen, scoring.get("dedup_window_days", 30))
    clustered = cluster_items(new_rows, scoring.get("cluster_title_similarity", 0.72))
    tagger = Tagger(cfg["topics"])
    blog_index = load_blog_index(cfg["blog_index"])
    groups = cfg["topics"].get("groups", {})

    scored: list[ScoredTopic] = []
    for item in clustered:
        match = tagger.match(item)
        if not match:
            continue
        scored.append(score_item(item, match, scoring, blog_index, cfg["sources"], groups,
                                 fresh_seen.get(item.uid, day)))

    scored.sort(key=lambda x: (-x.score, x.tier))
    scored = apply_t3_cap(scored, scoring.get("max_t3_ratio", 0.20))
    if llm:
        enhance(scored, limit=8)

    idx = [t.to_dict() for t in scored]
    old_idx = load_index()
    # 合并近 30 天历史索引供 MCP 查询
    merged = {x["uid"]: x for x in old_idx}
    for x in idx:
        merged[x["uid"]] = x
    all_rows = sorted(merged.values(), key=lambda x: (x.get("published_at") or ""), reverse=True)[:600]

    result = {"day": day, "raw": len(raw), "new": len(new_rows), "matched": len(scored)}
    if dry_run:
        result["sample"] = [x.to_dict() for x in scored[:5]]
        result["top3"] = [{"title": t.title, "score": t.score, "grade": t.grade, "url": t.url}
                          for t in scored[:3]]
        result["degraded"] = [h.source_id for h in health if not h.ok]
        return result

    save_seen(fresh_seen, scoring.get("dedup_window_days", 30))
    save_index(all_rows)
    append_jsonl(data_path("snippets", f"{day}.jsonl"), [x.to_dict() for x in scored])
    is_daily_summary = datetime.now(timezone.utc).hour == 0  # UTC 00:00 = CST 08:00
    result["summary"] = write_briefs(scored, health, day=day, summary=is_daily_summary)
    result["push"] = dispatch(result["summary"], cfg["push"])
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="Tech Topic Radar")
    ap.add_argument("--dry-run", action="store_true", help="不更新 seen 与 index，不推送")
    ap.add_argument("--push-only", action="store_true", help="仅推送最近一次简报")
    ap.add_argument("--source", action="append", help="仅运行指定 source_id，可重复")
    ap.add_argument("--no-llm", action="store_true", help="禁用 LLM 增强")
    args = ap.parse_args()
    out = run(dry_run=args.dry_run, only=args.source,
              push_only=args.push_only, llm=not args.no_llm)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
