"""Load and save sorting decisions as JSON."""

import json
import os
from datetime import datetime
from pathlib import Path

from image_sorter.scanner import natural_key

LABELS = ("yes", "no", "maybe")


class Results:
    """Decisions keyed by each image's path relative to the scanned folder.

    Keys always use forward slashes so the file reads the same on every OS.
    """

    def __init__(self, path: Path, root: Path) -> None:
        self.path = path
        self.root = root
        self._decisions: dict[str, str] = {}

    @classmethod
    def load(cls, path: Path, root: Path) -> "Results":
        """Read earlier decisions from path, or start empty if it doesn't exist."""
        results = cls(path, root)
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("expected a JSON object")
            for label in LABELS:
                for key in data.get(label, []):
                    results._decisions[key] = label
        return results

    def get(self, key: str) -> str | None:
        return self._decisions.get(key)

    def set(self, key: str, label: str) -> None:
        if label not in LABELS:
            raise ValueError(f"unknown label: {label!r}")
        self._decisions[key] = label

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(LABELS, 0)
        for label in self._decisions.values():
            counts[label] += 1
        return counts

    def save(self) -> None:
        """Write all decisions, replacing the file atomically."""
        data: dict[str, object] = {
            "root": str(self.root),
            "updated": datetime.now().isoformat(timespec="seconds"),
        }
        for label in LABELS:
            keys = (key for key, value in self._decisions.items() if value == label)
            data[label] = sorted(keys, key=natural_key)

        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)
