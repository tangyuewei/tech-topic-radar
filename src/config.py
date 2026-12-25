from __future__ import annotations

import os
from pathlib import Path
from typing import Any
import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_yaml(name: str) -> dict[str, Any]:
    path = ROOT / "config" / name
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_configs() -> dict[str, Any]:
    return {
        "sources": load_yaml("sources.yaml"),
        "topics": load_yaml("topics.yaml"),
        "scoring": load_yaml("scoring.yaml"),
        "push": load_yaml("push.yaml"),
        "blog_index": load_yaml("blog-index.yaml"),
    }


def env_first(*names: str, default: str = "") -> str:
    for n in names:
        v = os.environ.get(n, "").strip()
        if v:
            return v
    return default


def data_path(*parts: str) -> Path:
    p = ROOT / "data" / Path(*parts)
    if not p.parent.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
    return p
