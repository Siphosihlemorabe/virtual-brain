"""Official exam outlines (F18), one JSON file per exam, typed from the official exam guide."""

import json
from pathlib import Path
from typing import Any

DIRECTORY = Path(__file__).parent


def load_all() -> list[dict[str, Any]]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(DIRECTORY.glob("*.json"))]
