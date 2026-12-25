# 推送渠道与微信直达配置

全部凭据放在 GitHub 仓库 Settings → Secrets and variables → Actions，不要在 `config/push.yaml` 填写任何密钥。

| 渠道 | 所需 Secrets | 手机/微信到达方式 |
| --- | --- | --- |
| `wecom_webhook` | `WECOM_WEBHOOK_URL` | 企业微信群机器人，手机企业微信推送 |
| `wecom_app` | `WECOM_CORP_ID`、`WECOM_CORP_SECRET`、`WECOM_AGENT_ID`、`WECOM_TO_USER` | 企业微信自建应用；成员在「微信插件」中关注后，可在个人微信接收应用消息 |
| `serverchan` | `SERVERCHAN_SENDKEY` | Server酱 Turbo，通过微信服务号推送到个人微信（最简单的微信直达） |
| `feishu` | `FEISHU_WEBHOOK_URL` | 飞书机器人 |
| `dingtalk` | `DINGTALK_WEBHOOK_URL` | 钉钉群机器人 |
| `telegram` | `TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID` | Telegram Bot |
| `email` | `EMAIL_SMTP_SERVER`、`EMAIL_SMTP_PORT`、`EMAIL_USER`、`EMAIL_PASSWORD`、`EMAIL_TO` | 邮箱（465 走 SSL，其他端口走 STARTTLS） |
| `ntfy` | `NTFY_SERVER_URL`、`NTFY_TOPIC`、`NTFY_TOKEN`（可选） | ntfy App 推送 |

## 微信直达推荐组合

1. **最省事**：申请 Server酱 Turbo SendKey，填 `SERVERCHAN_SENDKEY` 并把 `push.yaml` 中 `serverchan.enabled` 改为 `true`。
2. **企业内控**：用企业微信自建应用 + 「微信插件」，把上述 4 个 Secrets 填好并开启 `wecom_app.enabled`。
3. **群内协作**：企业微信群机器人 `WECOM_WEBHOOK_URL` 默认开启。

`config/push.yaml` 的 `window` 可限制推送时段并配置每天只推一次，避免刷屏。
