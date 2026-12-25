# 使用与评分口径

## 信源层级

| 层级 | 定义 | 一手度得分 |
| --- | --- | --- |
| T0 | 官方 Release / 官方博客 / 论文原文 | 20 |
| T1 | Hacker News / Lobsters / Dev.to 等一线社区 | 15 |
| T2 | 权威科技媒体与分析博客 | 10 |
| T3 | 中文科技媒体与社区（占比 ≤20%） | 5 |

## 流水线

1. 归一化：URL 去追踪参数、标题规范化、时区统一 UTC+8、生成 uid
2. 历史去重：近 30 天 `data/seen.json`
3. 跨源聚类：相似标题合并，保留 T0 为主条目，记录关联报道与跨平台次数
4. 赛道打标：中英双语关键词命中 + 排除词过滤
5. 六维评分：见 `config/scoring.yaml`，逐条输出 `reasons`
6. 输出：`data/daily/YYYY-MM-DD.md`、`topics/YYYY-MM-DD-<slug>.md`、`data/index.json`、`site/data.json`

## 与写作技能的边界

- 本技能负责「发现 + 证据链 + 撞题提示 + 选题卡」
- `tech-blog-writer` 负责「选题门禁 + 正文 + 配图 + 平台发布」
- 选题卡末尾的「写作交接」用于串接两者

## 定时任务

`.github/workflows/radar.yml`：每 2 小时抓取一次（UTC 整点），每日 UTC 00:00（北京时间 08:00）生成汇总，另支持 `workflow_dispatch` 手动触发 `full / dry-run / push-only`。
