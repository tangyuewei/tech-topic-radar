from __future__ import annotations

import logging
from typing import Any
import requests

LOG = logging.getLogger("radar.push")


class PushBase:
    name = "base"

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg

    def send(self, title: str, markdown: str) -> tuple[bool, str]:
        raise NotImplementedError

    def post_json(self, url: str, payload: dict[str, Any],
                  headers: dict[str, str] | None = None) -> tuple[bool, str]:
        try:
            resp = requests.post(url, json=payload, headers=headers or {}, timeout=15)
            resp.raise_for_status()
            return True, resp.text[:300]
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)[:300]


def chunk_text(text: str, limit: int = 3500) -> list[str]:
    if len(text) <= limit:
        return [text]
    out, buf = [], ""
    for line in text.splitlines(keepends=True):
        if len(buf) + len(line) > limit:
            out.append(buf)
            buf = line
        else:
            buf += line
    if buf:
        out.append(buf)
    return out
