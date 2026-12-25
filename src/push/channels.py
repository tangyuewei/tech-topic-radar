from __future__ import annotations

import smtplib
from email.message import EmailMessage
import requests

from .base import PushBase, chunk_text


class FeishuPush(PushBase):
    name = "feishu"

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        ok_all, errs = True, []
        for chunk in chunk_text(f"**{title}**\n\n" + markdown, 8000):
            ok, msg = self.post_json(self.cfg["url"],
                                     {"msg_type": "markdown", "content": {"text": chunk}})
            ok_all &= ok
            if not ok:
                errs.append(msg)
        return ok_all, "; ".join(errs) or "ok"


class DingtalkPush(PushBase):
    name = "dingtalk"

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        ok_all, errs = True, []
        for chunk in chunk_text(markdown, 8000):
            ok, msg = self.post_json(self.cfg["url"], {
                "msgtype": "markdown",
                "markdown": {"title": title, "text": f"### {title}\n\n" + chunk},
            })
            ok_all &= ok
            if not ok:
                errs.append(msg)
        return ok_all, "; ".join(errs) or "ok"


class TelegramPush(PushBase):
    name = "telegram"

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        url = f"https://api.telegram.org/bot{self.cfg['token']}/sendMessage"
        text = f"{title}\n\n{markdown}"
        ok_all, errs = True, []
        for chunk in chunk_text(text, 3800):
            ok, msg = self.post_json(url, {"chat_id": self.cfg["chat_id"], "text": chunk})
            ok_all &= ok
            if not ok:
                errs.append(msg)
        return ok_all, "; ".join(errs) or "ok"


class EmailPush(PushBase):
    name = "email"

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        try:
            msg = EmailMessage()
            msg["Subject"] = title
            msg["From"] = self.cfg["user"]
            msg["To"] = self.cfg["to"]
            msg.set_content(markdown, subtype="plain", charset="utf-8")
            port = int(self.cfg.get("port", 465))
            if port == 465:
                with smtplib.SMTP_SSL(self.cfg["server"], port, timeout=15) as s:
                    s.login(self.cfg["user"], self.cfg["password"])
                    s.send_message(msg)
            else:
                with smtplib.SMTP(self.cfg["server"], port, timeout=15) as s:
                    s.starttls()
                    s.login(self.cfg["user"], self.cfg["password"])
                    s.send_message(msg)
            return True, "ok"
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)[:300]


class NtfyPush(PushBase):
    name = "ntfy"

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        base = self.cfg.get("server_url", "https://ntfy.sh").rstrip("/")
        url = f"{base}/{self.cfg['topic']}"
        headers = {"Title": title[:120], "Priority": "3", "Tags": "rocket,technologist"}
        if self.cfg.get("token"):
            headers["Authorization"] = f"Bearer {self.cfg['token']}"
        try:
            resp = requests.post(url, data=markdown[:4000].encode("utf-8"),
                                 headers=headers, timeout=15)
            resp.raise_for_status()
            return True, "ok"
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)[:300]
