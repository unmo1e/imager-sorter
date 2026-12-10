"""Find image files under a folder."""

import os
import re
from pathlib import Path

IMAGE_EXTENSIONS = frozenset(
    {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff"}
)


def natural_key(text: str) -> list[int | str]:
    """Sort key that orders "img2" before "img10"."""
    return [
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r"(\d+)", text)
    ]


def find_images(root: Path) -> list[Path]:
    """Return every image under root, including subfolders, in natural order."""
    images = [
        Path(dirpath, name)
        for dirpath, _dirnames, filenames in os.walk(root)
        for name in filenames
        if Path(name).suffix.lower() in IMAGE_EXTENSIONS
    ]
    return sorted(images, key=lambda p: natural_key(p.relative_to(root).as_posix()))
