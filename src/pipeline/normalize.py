from __future__ import annotations

import hashlib
import re
from datetime import datetime
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

from ..models import FetchResult, CST, utcnow

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "ref_src", "fbclid", "gclid", "mc_cid", "mc_eid", "spm", "from",
}
PUNCT = re.compile(r"[^\w\u4e00-\u9fff]+", re.UNICODE)


def canonical_url(url: str) -> str:
    if not url:
        return ""
    try:
        p = urlparse(url.strip())
        scheme = "https" if p.scheme in ("http", "https") else p.scheme
        query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=False)
                 if k.lower() not in TRACKING_PARAMS]
        return urlunparse((scheme, p.netloc.lower(), p.path.rstrip("/") or "/",
                           "", urlencode(query), ""))
    except Exception:  # noqa: BLE001
        return url.strip()


def normalize_title(title: str) -> str:
    return PUNCT.sub(" ", title.lower()).strip()


def make_uid(url: str, title: str) -> str:
    key = canonical_url(url) or normalize_title(title)
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def normalize_results(rows: list[FetchResult]) -> list[FetchResult]:
    for r in rows:
        r.url = canonical_url(r.url)
        r.title = re.sub(r"\s+", " ", r.title).strip()
        if not r.uid:
            r.uid = make_uid(r.url, r.title)
    return rows


def to_cst_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(CST).isoformat(timespec="seconds")
