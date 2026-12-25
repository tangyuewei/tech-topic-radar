from __future__ import annotations

from datetime import datetime, timedelta
import json
import logging
from typing import Any

from ..config import data_path, env_first
from .wecom import WecomWebhookPush, WecomAppPush, ServerChanPush
from .channels import FeishuPush, DingtalkPush, TelegramPush, EmailPush, NtfyPush

LOG = logging.getLogger("radar.push")


def build_message(brief: dict[str, Any]) -> tuple[str, str]:
    from ..models import today_cst
    day = today_cst().isoformat()
    title = f"技术选题雷达 {day}｜A 档 {brief['A']} 条"
    lines = [f"**A 档 {brief['A']} 条｜B 档 {brief['B']} 条**", ""]
    for i, t in enumerate(brief["top3"], 1):
        lines.append(f"{i}. [{t['title']}]({t['url']}) — {t['score']} 分｜{t['grade']} 档")
    if brief["A"] > 3:
        lines.append(f"\n其余 {brief['A'] - 3} 条见仓库 `data/daily/{day}.md`")
    if brief["degraded"]:
        lines.append(f"\n信源降级：{', '.join(brief['degraded'])}")
    return title, "\n".join(lines)


def _channel_instances(cfg: dict[str, Any]) -> list[tuple[str, Any]]:
    ch = cfg.get("channels", {})
    out = []
    specs = [
        ("wecom_webhook", WecomWebhookPush, lambda: {"url": env_first("WECOM_WEBHOOK_URL")}),
        ("wecom_app", WecomAppPush, lambda: {
            "corp_id": env_first("WECOM_CORP_ID"), "corp_secret": env_first("WECOM_CORP_SECRET"),
            "agent_id": env_first("WECOM_AGENT_ID"), "to_user": env_first("WECOM_TO_USER", default="@all")}),
        ("serverchan", ServerChanPush, lambda: {"sendkey": env_first("SERVERCHAN_SENDKEY")}),
        ("feishu", FeishuPush, lambda: {"url": env_first("FEISHU_WEBHOOK_URL")}),
        ("dingtalk", DingtalkPush, lambda: {"url": env_first("DINGTALK_WEBHOOK_URL")}),
        ("telegram", TelegramPush, lambda: {
            "token": env_first("TELEGRAM_BOT_TOKEN"), "chat_id": env_first("TELEGRAM_CHAT_ID")}),
        ("email", EmailPush, lambda: {
            "server": env_first("EMAIL_SMTP_SERVER"), "port": env_first("EMAIL_SMTP_PORT", default="465"),
            "user": env_first("EMAIL_USER"), "password": env_first("EMAIL_PASSWORD"),
            "to": env_first("EMAIL_TO")}),
        ("ntfy", NtfyPush, lambda: {
            "server_url": env_first("NTFY_SERVER_URL", default="https://ntfy.sh"),
            "topic": env_first("NTFY_TOPIC"), "token": env_first("NTFY_TOKEN")}),
    ]
    for name, cls, getter in specs:
        c = ch.get(name, {})
        if not c.get("enabled", False):
            continue
        params = getter()
        if any(v in (None, "") for v in params.values() if isinstance(v, str)):
            LOG.info("skip %s: missing secret", name)
            continue
        out.append((name, cls(c | params)))
    return out


def dispatch(brief: dict[str, Any], cfg: dict[str, Any], force: bool = False) -> dict[str, Any]:
    if not cfg.get("enabled", True):
        return {"skipped": "disabled"}
    win = cfg.get("window", {})
    if win.get("enabled") and not force:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(win.get("timezone", "Asia/Shanghai"))
        now = datetime.now(tz)
        start, end = win["start"], win["end"]
        cur = now.strftime("%H:%M")
        if not (start <= cur <= end):
            return {"skipped": "outside window"}
        if win.get("once_per_day"):
            marker = data_path("push-marker.json")
            try:
                last = json.loads(marker.read_text(encoding="utf-8")).get("date", "")
            except Exception:  # noqa: BLE001
                last = ""
            if last == now.strftime("%Y-%m-%d"):
                return {"skipped": "already pushed today"}
            marker.write_text(json.dumps({"date": now.strftime("%Y-%m-%d")}), encoding="utf-8")

    title, markdown = build_message(brief)
    results = {}
    for name, inst in _channel_instances(cfg):
        ok, msg = inst.send(title, markdown)
        results[name] = {"ok": ok, "detail": msg}
        LOG.info("push %s -> %s: %s", name, "ok" if ok else "fail", msg[:160])
    return results
