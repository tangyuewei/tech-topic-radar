---
name: tech-topic-radar
description: 技术自媒体热点选题雷达。当用户要求找选题、看今日技术热点、查国外一手 AI/Agent/Java 后端动态、做选题撞车检测、生成选题卡或汇总每日选题简报时触发。覆盖 Java/后端、AI 编程、AI Agent、FDE、AI 工程化、生产级 AI Coding、研发团队 AI 落地、程序员能力分水岭、工具实测、独立开发者、harness 工程、大模型测评 13 个赛道，国外一手信源优先。
display_name: "技术热点选题雷达"
version: 1.0.0
agent_created: true
author: 唐悦玮
---

# 技术热点选题雷达

## 用途

从 T0 官方一手（GitHub Releases、官方博客、arXiv）、T1 技术社区（Hacker News、Lobsters、Dev.to）、T2 权威媒体（Simon Willison、TechCrunch、The Verge、Ars Technica、InfoQ）与 T3 中文补充（IT之家、V2EX，占比 ≤20%）中发现值得写成深度文章的技术选题，输出可核验证据链与撞题提示。

## 触发场景

- 「今天有什么值得写的选题」「找点 AI Agent / Claude Code / Java 的热点」
- 「这个选题和我博客里写过的撞不撞」
- 「把今日选题简报发给我」「生成选题卡」
- 「跑一次雷达 / 查一下最近 7 天 A 档选题」

## 使用流程

1. **优先使用 MCP 工具**（若已接入 `tech-topic-radar` MCP Server）：
   - `list_topics(grade="A", days=7)` → 按档位与赛道筛选；
   - `search_topics(keyword="harness", days=30)` → 关键词检索；
   - `get_topic_detail(uid)` → 查看评分依据、一手链接与关联报道；
   - `check_topic_collision(title, topic_name)` → 与已发博客文章做撞题检测；
   - `get_latest_brief()` → 读取当日简报；
   - `list_topics_config()` → 查看 6 赛道 / 13 标签与典型角度；
   - `source_health()` → 核查信源是否降级。
2. **MCP 不可用时**，直接调用仓库脚本：
   - `python -m src.main --dry-run --no-llm`：只读试跑，不写历史索引、不推送；
   - `python -m src.main --source hn-algolia`：仅抓取指定源；
   - `python -m src.main`：完整抓取、评分、生成日报与选题卡并推送；
   - 工作目录为仓库根目录（默认 `~/Documents/tyw/tech-topic-radar`）。
3. **事实核查硬约束**：任何进入选题卡的数字、百分比、版本号必须回链 T0 一手出处并确认分母与测试条件；T2 报道只作线索，不得直接当作结论。
4. **交接写作**：选题确认后，调用 `tech-blog-writer` 技能执行完整选题门禁与文章创作；本技能只负责发现与证据归档，不直接写正文。
5. **数据口径**：分数由 `config/scoring.yaml` 六维权重决定（一手度 20 / 赛道匹配 20 / 热度 20 / 时效 15 / 可写性 15 / 受众契合 10），A≥80、B 65–79、C<65；评分依据随每条记录保存，不得凭主观改档。

## 配置与推送

- 赛道与关键词：`config/topics.yaml`（双语关键词 + 排除词）
- 信源与频率：`config/sources.yaml`（单源可启停）
- 推送渠道：`config/push.yaml`（企业微信群机器人/应用消息微信插件/Server酱、飞书、钉钉、Telegram、邮件、ntfy），凭据只放 GitHub Secrets 或环境变量，禁止写入仓库
- 撞题索引：`config/blog-index.yaml`，优先复用 `tech-blog-writer` 的 `references/published-topics.md`，可用 `BLOG_POSTS_DIR` / `BLOG_PUBLISHED_INDEX_URL` 覆盖
- 详见 `references/push-setup.md` 与 `references/usage.md`
