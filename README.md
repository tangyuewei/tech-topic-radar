# Tech Topic Radar · 技术热点选题雷达

面向技术自媒体选题的 GitHub 仓库：以**国外一手信源优先**，自动发现 Java/后端、AI 编程、AI Agent、harness 工程、生产级 AI Coding、研发团队 AI 落地、FDE、独立开发者、大模型更新测评等方向的热点，输出带证据链、可解释评分与撞题提示的每日选题简报。

参考 [xu756/TrendRadar](https://github.com/xu756/TrendRadar) 的工程骨架，重写数据源、评分与输出层。

## 核心特性

- **四层信源**：T0 官方一手（GitHub Releases、官方博客、arXiv） / T1 技术社区（Hacker News、Lobsters、Dev.to） / T2 权威媒体（Simon Willison、TechCrunch、The Verge、Ars Technica、InfoQ） / T3 中文补充（IT之家、V2EX，占比 ≤20%）
- **六维可解释评分**：一手度 20 + 赛道匹配 20 + 热度 20 + 时效 15 + 可写性 15 + 受众契合 10；A≥80、B 65–79、C<65，每条附 `reasons`
- **两级去重**：30 天历史 uid 去重 + 跨源事件聚类（合并同一事件的多个报道并保留 T0 主条目）
- **博客撞题联动**：读取 `tech-blog-writer` 技能维护的已发主题索引，对相近选题扣分并标 `UPDATE_CANDIDATE`
- **每日交付**：`data/daily/YYYY-MM-DD.md` 分档简报、`topics/YYYY-MM-DD-<slug>.md` 选题卡、`site/index.html` 静态看板
- **六渠道推送**：企业微信（群机器人 / 自建应用+微信插件 / Server酱微信直达）、飞书、钉钉、Telegram、邮件、ntfy
- **可选 LLM 增强**：走 OpenAI 兼容端点，生成中文概要、可写角度与查证清单；失败自动降级
- **MCP Server + WorkBuddy Skill**：自然语言查询选题库、检测撞题、手动触发雷达

## 目录结构

```
.github/workflows/radar.yml   # 每 2 小时抓取 + 每日 08:00 汇总 + 手动触发
config/                       # sources / topics / scoring / push / blog-index 五份 YAML
src/fetchers/                 # 分层信源适配器（并发抓取、单源故障隔离）
src/pipeline/                 # 归一化、去重聚类、打标、评分、撞题、LLM、简报
src/push/                     # 六渠道推送分发器
mcp_server/server.py          # fastmcp MCP Server
skill/                        # WorkBuddy Skill（SKILL.md + references + scripts）
site/index.html               # GitHub Pages 静态看板
data/                         # 每日简报、原始快照、seen 索引、信源健康度
topics/                       # A 档选题卡与长期选题池
```

## 本地运行

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m src.main --dry-run --no-llm          # 只读试跑，不写历史、不推送
python -m src.main --source hn-algolia         # 单源试跑
python -m src.main                             # 完整抓取、评分、写日报并推送
python -m src.main --push-only                 # 仅推送最近一次简报
```

## GitHub Actions 与 Secrets

工作流已内置 `schedule`（每 2 小时 + 北京时间 08:00 汇总）与 `workflow_dispatch`（`full / dry-run / push-only`）。在仓库 **Settings → Secrets and variables → Actions** 中填写需要的密钥即可，留空的渠道自动跳过。

| 渠道 | Secrets |
| --- | --- |
| 企业微信群机器人 | `WECOM_WEBHOOK_URL` |
| 企业微信应用（微信插件直达微信） | `WECOM_CORP_ID`、`WECOM_CORP_SECRET`、`WECOM_AGENT_ID`、`WECOM_TO_USER` |
| Server酱（微信直达，最简） | `SERVERCHAN_SENDKEY` |
| 飞书 | `FEISHU_WEBHOOK_URL` |
| 钉钉 | `DINGTALK_WEBHOOK_URL` |
| Telegram | `TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID` |
| 邮件 | `EMAIL_SMTP_SERVER`、`EMAIL_SMTP_PORT`、`EMAIL_USER`、`EMAIL_PASSWORD`、`EMAIL_TO` |
| ntfy | `NTFY_SERVER_URL`、`NTFY_TOPIC`、`NTFY_TOKEN`（可选） |
| LLM 增强 | `OPENAI_BASE_URL`、`OPENAI_API_KEY`、`OPENAI_MODEL` |
| 博客撞题 | `BLOG_POSTS_DIR` 或 `BLOG_PUBLISHED_INDEX_URL`（可选） |

推送渠道开关在 `config/push.yaml`；微信直达的三种方案详见 `skill/references/push-setup.md`。`config/push.yaml` 的 `window` 可限制时段与每天只推一次。

## MCP Server 接入

```bash
# 本地运行（stdio）
python -m mcp_server.server
```

在 `~/.workbuddy/mcp.json` 中追加：

```json
{
  "mcpServers": {
    "tech-topic-radar": {
      "command": "/Users/tyw/Documents/tyw/tech-topic-radar/.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/Users/tyw/Documents/tyw/tech-topic-radar"
    }
  }
}
```

工具清单：`get_latest_brief`、`list_topics`、`search_topics`、`get_topic_detail`、`check_topic_collision`、`source_health`、`list_topics_config`、`run_radar`、`push_latest`。

## WorkBuddy Skill 安装

```bash
ln -s "$(pwd)/skill" ~/.workbuddy/skills/tech-topic-radar
```

安装后，说「今天有什么 AI Agent 选题」「这个选题撞不撞」即可触发。Skill 负责发现与证据归档，确认立项后交给 `tech-blog-writer` 完成正文创作。

## 配置说明

- `config/topics.yaml`：6 个一级赛道、13 个二级标签，双语关键词与排除词；新增方向只改本文件
- `config/sources.yaml`：信源分层、启停、超时、并发与阈值
- `config/scoring.yaml`：权重、分档、半衰期、T3 占比上限、撞题扣分档位
- `config/blog-index.yaml`：默认读取本机 `tech-blog-writer` 的 `references/published-topics.md`，可用环境变量覆盖为博客 `_posts` 目录或公开索引 URL

## GitHub Pages

仓库 Settings → Pages → Source 选 `Deploy from a branch` → `main` / `root`。看板读取 `site/data.json`，支持按档位、赛道、关键词筛选。
