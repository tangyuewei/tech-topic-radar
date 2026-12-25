"""MCP Server：以自然语言查询热点选题库、检测撞题并触发雷达。"""
from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

from fastmcp import FastMCP

from src.config import load_configs, data_path
from src.storage import load_index, read_json
from src.pipeline.blog_index import load_blog_index, check_collision

mcp = FastMCP("tech-topic-radar")


def _rows() -> list[dict[str, Any]]:
    return load_index()


def _within_days(row: dict[str, Any], days: int) -> bool:
    if days <= 0:
        return True
    ds = (row.get("published_at") or row.get("first_seen") or "")[:10]
    if not ds:
        return False
    try:
        return date.fromisoformat(ds) >= date.today() - timedelta(days=days)
    except ValueError:
        return False


@mcp.tool()
def get_latest_brief(day: str = "") -> str:
    """读取指定日期（YYYY-MM-DD，默认今日）的每日选题简报 Markdown。"""
    day = day or date.today().isoformat()
    p = data_path("daily", f"{day}.md")
    if not p.exists():
        return f"未找到 {day} 的简报，请先运行雷达。"
    return p.read_text(encoding="utf-8")


@mcp.tool()
def list_topics(grade: str = "", tag: str = "", days: int = 7,
                min_score: float = 0, limit: int = 20) -> str:
    """按档位(A/B/C)、赛道标签、天数与最低分筛选选题。"""
    rows = [r for r in _rows()
            if (not grade or r.get("grade") == grade.upper())
            and (not tag or tag.lower() in (r.get("topic_name", "") + r.get("topic_id", "")).lower()
                 or tag.lower() in r.get("group", "").lower())
            and r.get("score", 0) >= min_score
            and _within_days(r, days)]
    rows = sorted(rows, key=lambda x: -x.get("score", 0))[:limit]
    return json.dumps([{
        "uid": r["uid"], "grade": r["grade"], "score": r["score"],
        "title": r["title"], "url": r["url"], "tier": r["tier"],
        "topic": r["topic_name"], "published_at": r.get("published_at"),
    } for r in rows], ensure_ascii=False, indent=2)


@mcp.tool()
def search_topics(keyword: str, days: int = 30, limit: int = 20) -> str:
    """在标题、摘要、赛道与来源中全文检索选题。"""
    kw = keyword.lower()
    rows = [r for r in _rows() if _within_days(r, days) and kw in (
        r.get("title", "") + " " + r.get("snippet", "") + " " + r.get("topic_name", "")
    ).lower()]
    return json.dumps(sorted(rows, key=lambda x: -x.get("score", 0))[:limit],
                      ensure_ascii=False, indent=2)


@mcp.tool()
def get_topic_detail(uid: str) -> str:
    """按 uid 查看单条选题的完整评分依据、关联报道、撞题提示与 AI 摘要。"""
    for r in _rows():
        if r.get("uid") == uid:
            return json.dumps(r, ensure_ascii=False, indent=2)
    return f"未找到 uid={uid}"


@mcp.tool()
def check_topic_collision(title: str, topic_name: str = "") -> str:
    """检测候选选题是否与作者已发博客文章撞题，返回相似度与相近文章。"""
    cfg = load_configs()
    index = load_blog_index(cfg["blog_index"])
    result = check_collision(title, topic_name, index, cfg["scoring"].get("collision_penalty"))
    result["index_size"] = len(index)
    return json.dumps(result, ensure_ascii=False, indent=2)


@mcp.tool()
def source_health() -> str:
    """查看各信源最近一次抓取成功率与降级原因。"""
    data = read_json(data_path("source-health.json"), {})
    return json.dumps(data, ensure_ascii=False, indent=2)


@mcp.tool()
def list_topics_config() -> str:
    """列出全部赛道、二级标签与典型角度，便于按方向检索。"""
    cfg = load_configs()["topics"]
    return json.dumps({
        "groups": cfg.get("groups", {}),
        "topics": [{"id": t["id"], "name": t["name"], "group": t.get("group"),
                    "angles": t.get("angles", [])} for t in cfg.get("topics", [])],
    }, ensure_ascii=False, indent=2)


@mcp.tool()
def run_radar(dry_run: bool = True, sources: list[str] | None = None) -> str:
    """手动触发一次雷达抓取与评分；dry_run=True 时不写历史索引也不推送。"""
    from src.main import run
    out = run(dry_run=dry_run, only=sources or None, llm=False)
    return json.dumps(out, ensure_ascii=False, indent=2)


@mcp.tool()
def push_latest() -> str:
    """把最近一次简报的 A 档摘要推送到已配置的渠道。"""
    from src.main import run
    return json.dumps(run(push_only=True), ensure_ascii=False, indent=2)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
