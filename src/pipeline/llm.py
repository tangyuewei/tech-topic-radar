from __future__ import annotations

import json
import logging
from typing import Any
import requests

from ..config import env_first
from ..models import ScoredTopic

LOG = logging.getLogger("radar.llm")

PROMPT = """你是技术自媒体选题编辑。请基于以下一手技术热点，输出严格 JSON（不要 Markdown 代码块）：
{
  "summary_zh": "用不超过 90 字概括事件事实，只写可由链接证实的内容",
  "angles": ["角度1", "角度2", "角度3"],
  "verify_checklist": ["需核查的数据口径/版本范围/分母", "..."],
  "diff_note": "与作者已发文章的差异；如无已发相近文章则写'无撞题'"
}
标题：{title}
来源：{source}（{tier}）
链接：{url}
摘要：{snippet}
已发相近文章：{collision}
"""


def enhance(topics: list[ScoredTopic], limit: int = 8) -> int:
    base = env_first("OPENAI_BASE_URL")
    key = env_first("OPENAI_API_KEY")
    model = env_first("OPENAI_MODEL", default="gpt-4o-mini")
    if not base or not key:
        return 0
    targets = [t for t in topics if t.grade == "A"][:limit]
    done = 0
    for t in targets:
        collision = json.dumps(t.collision, ensure_ascii=False) if t.collision else "无"
        prompt = PROMPT.format(title=t.title, source=t.source_name, tier=t.tier,
                               url=t.url, snippet=t.snippet[:250], collision=collision)
        try:
            resp = requests.post(
                base.rstrip("/") + "/chat/completions",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json={"model": model, "temperature": 0.2,
                      "messages": [{"role": "user", "content": prompt}]},
                timeout=25,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            start, end = content.find("{"), content.rfind("}")
            data = json.loads(content[start:end + 1]) if start >= 0 and end > start else {}
            if isinstance(data, dict):
                t.ai = data
                done += 1
        except Exception as exc:  # noqa: BLE001 - LLM 失败不影响确定性输出
            LOG.warning("LLM enhance failed for %s: %s", t.uid, exc)
    return done
