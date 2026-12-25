from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from ..config import ROOT, data_path
from ..models import ScoredTopic, SourceHealth

SLUG_BAD = re.compile(r"[^\w\u4e00-\u9fff]+")


def slugify(text: str, max_len: int = 40) -> str:
    s = SLUG_BAD.sub("-", text.lower()).strip("-")
    return s[:max_len].strip("-") or "topic"


def apply_t3_cap(topics: list[ScoredTopic], max_ratio: float) -> list[ScoredTopic]:
    """强制中文补充源占比不超过上限，按总分保留高分之一。"""
    if not topics:
        return topics
    limit = int(len(topics) * max_ratio)
    t3 = [t for t in topics if t.tier == "T3"]
    if len(t3) <= limit:
        return topics
    drop = {t.uid for t in sorted(t3, key=lambda x: -x.score)[limit:]}
    return [t for t in topics if t.uid not in drop]


def render_topic_card(t: ScoredTopic, day: str) -> str:
    ai = t.ai or {}
    summary = ai.get("summary_zh") or t.snippet or "（无摘要，请点击一手链接核实）"
    angles = ai.get("angles") or t.angles[:3]
    checklist = ai.get("verify_checklist") or [
        "核对一手出处中的发布时间与版本号",
        "核对所有百分比的分母与测试条件",
        "确认是否官方自测或第三方可复现",
    ]
    diff = ai.get("diff_note") or (
        "未命中已发相近文章" if not t.collision
        else f"已发相近：{t.collision['matches'][0]['title']}（{t.collision['matches'][0]['date']}）"
    )
    related = "\n".join(f"  - [{r['title']}]({r['url']})（{r['source_name']}）" for r in t.related[:4])
    reasons = "\n".join(f"  - {r}" for r in t.reasons)
    return f"""# {t.title}

> 日期：{day} | 档位：{t.grade} | 分数：{t.score} | 赛道：{t.topic_name} | 一手层级：{t.tier}

- 一手链接：{t.url}
- 来源：{t.source_name}（{t.source_id}）
- 发布时间：{t.published_at or '未知'}

## 事实概要
{summary}

## 可写角度
{chr(10).join(f'{i + 1}. {a}' for i, a in enumerate(angles))}

## 查证清单
{chr(10).join(f'- [ ] {c}' for c in checklist)}

## 撞题核对
{diff}

## 评分依据
{reasons}

## 关联报道
{related or '  - 无'}

## 写作交接
确认立项后，可调用 `tech-blog-writer` 技能执行完整选题门禁与正文创作。
"""


def write_briefs(topics: list[ScoredTopic], health: list[SourceHealth],
                 day: str | None = None, summary: bool = False) -> dict[str, Any]:
    day = day or date.today().isoformat()
    a = [t for t in topics if t.grade == "A"]
    b = [t for t in topics if t.grade == "B"]
    c = [t for t in topics if t.grade == "C"]
    bad = [h for h in health if not h.ok]

    lines = [f"# {day} 技术选题雷达", "",
             f"> 候选 {len(topics)} 条 | A 档 {len(a)} | B 档 {len(b)} | C 档 {len(c)} | 信源异常 {len(bad)}",
             "", "## A 档（≥80，建议立即立项）", ""]
    if a:
        for i, t in enumerate(a, 1):
            card = f"../../topics/{day}-{slugify(t.title)}.md"
            lines.append(f"{i}. **[{t.title}]({t.url})** — {t.score} 分 | {t.topic_name} | {t.tier} {t.source_name}")
            lines.append(f"   - 选题卡：[{card}]({card}) | 发布时间：{t.published_at or '未知'}")
            if t.collision:
                lines.append(f"   - 撞题提示：{t.collision['level']}（{t.collision['matches'][0]['title']}）")
            if t.ai and t.ai.get("summary_zh"):
                lines.append(f"   - 概要：{t.ai['summary_zh']}")
    else:
        lines.append("（今日暂无 A 档选题）")

    lines += ["", "## B 档（65–79，候选池）", "",
              "| 分数 | 赛道 | 标题 | 来源 | 链接 |", "| --- | --- | --- | --- | --- |"]
    for t in b[:25]:
        safe_title = t.title.replace("|", "\\|")
        lines.append(f"| {t.score} | {t.topic_name} | {safe_title} | {t.tier} {t.source_name} | [打开]({t.url}) |")
    if not b:
        lines.append("| — | — | — | — | — |")

    lines += ["", "## 信源健康度", ""]
    if bad:
        lines += [f"- 降级：`{h.source_id}` — {h.error[:160]}" for h in bad]
    else:
        lines.append("- 全部信源正常")
    lines.append("")

    brief_path = data_path("daily", f"{day}.md")
    brief_path.write_text("\n".join(lines), encoding="utf-8")

    # 08:00 每日汇总：附加 24 小时趋势
    if summary:
        groups: dict[str, int] = {}
        for t in topics:
            groups[t.topic_name] = groups.get(t.topic_name, 0) + 1
        top_groups = sorted(groups.items(), key=lambda x: -x[1])[:6]
        summ = [f"# {day} 每日选题汇总（08:00）", "",
                "## 今日赛道分布", "",
                "| 赛道 | 候选数 |", "| --- | --- |"]
        summ += [f"| {k} | {v} |" for k, v in top_groups]
        summ += ["", f"详见 [当日简报]({day}.md)。", ""]
        (data_path("daily", f"{day}-summary.md")).write_text("\n".join(summ), encoding="utf-8")

    # 选题卡：仅 A 档，最多 12 条
    for t in a[:12]:
        (ROOT / "topics" / f"{day}-{slugify(t.title)}.md").write_text(
            render_topic_card(t, day), encoding="utf-8")

    health_doc = {
        "checked_at": health[0].checked_at if health else "",
        "sources": [h.__dict__ for h in health],
    }
    health_path = data_path("source-health.json")
    health_path.write_text(json.dumps(health_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "brief_path": str(brief_path),
        "A": len(a), "B": len(b), "C": len(c),
        "top3": [{"title": t.title, "score": t.score, "url": t.url, "grade": t.grade} for t in a[:3]],
        "degraded": [h.source_id for h in bad],
    }
