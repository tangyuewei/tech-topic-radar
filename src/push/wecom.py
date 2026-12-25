from __future__ import annotations

import requests

from .base import PushBase, chunk_text


class WecomWebhookPush(PushBase):
    name = "wecom_webhook"

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        url = self.cfg["url"]
        errs = []
        for chunk in chunk_text(markdown, 3500):
            ok, msg = self.post_json(url, {"msgtype": "markdown", "markdown": {"content": chunk}})
            if not ok:
                errs.append(msg)
            elif '"errcode":0' not in msg.replace(" ", "") and '"errcode": 0' not in msg:
                errs.append(msg)
        return (not errs), "; ".join(errs) or "ok"


class WecomAppPush(PushBase):
    """企业微信自建应用消息；成员开启「微信插件」后可在个人微信直接接收。"""

    name = "wecom_app"

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        try:
            r = requests.get(
                "https://qyapi.weixin.qq.com/cgi-bin/gettoken",
                params={"corpid": self.cfg["corp_id"], "corpsecret": self.cfg["corp_secret"]},
                timeout=12,
            )
            r.raise_for_status()
            token = r.json().get("access_token", "")
            if not token:
                return False, f"gettoken failed: {r.text[:200]}"
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)[:300]
        payload = {
            "touser": self.cfg.get("to_user", "@all"),
            "msgtype": "text",
            "agentid": int(self.cfg["agent_id"]),
            "text": {"content": f"{title}\n\n{markdown}"[:2048]},
            "safe": 0,
        }
        return self.post_json(
            f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}", payload)


class ServerChanPush(PushBase):
    """Server酱 Turbo：将消息转发至微信服务号/企业微信，直达手机微信。"""

    name = "serverchan"

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        key = self.cfg["sendkey"]
        try:
            resp = requests.post(f"https://sctapi.ftqq.com/{key}.send",
                                 data={"title": title[:100], "desp": markdown}, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            return data.get("code", 0) == 0, str(data.get("message", ""))[:300]
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)[:300]
