from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .config import data_path, ROOT


def write_json_atomic(path: Path, data: Any) -> None:
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def append_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def load_seen() -> dict[str, str]:
    return read_json(data_path("seen.json"), {}) or {}


def save_seen(seen: dict[str, str], window_days: int = 30) -> None:
    cutoff = (date.today() - timedelta(days=window_days)).isoformat()
    pruned = {k: v for k, v in seen.items() if v >= cutoff}
    write_json_atomic(data_path("seen.json"), pruned)


def load_index() -> list[dict[str, Any]]:
    return read_json(data_path("index.json"), []) or []


def save_index(rows: list[dict[str, Any]]) -> None:
    write_json_atomic(data_path("index.json"), rows)
    write_json_atomic(ROOT / "site" / "data.json", rows)
    write_json_atomic(ROOT / "data.json", rows)
