#!/usr/bin/env python3
"""无需 MCP 时直接查询选题索引的轻量脚本。"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.storage import load_index  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grade", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--keyword", default="")
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    rows = load_index()
    if a.grade:
        rows = [r for r in rows if r.get("grade") == a.grade.upper()]
    if a.tag:
        rows = [r for r in rows if a.tag.lower() in (r.get("topic_name", "") + r.get("topic_id", "")).lower()]
    if a.keyword:
        rows = [r for r in rows if a.keyword.lower() in (r.get("title", "") + r.get("snippet", "")).lower()]
    rows = sorted(rows, key=lambda x: -x.get("score", 0))[:a.limit]
    print(json.dumps([{"uid": r["uid"], "grade": r["grade"], "score": r["score"],
                       "title": r["title"], "url": r["url"], "topic": r["topic_name"]}
                      for r in rows], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
