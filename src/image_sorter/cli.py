"""Command-line entry point."""

import argparse
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

from image_sorter.results import Results
from image_sorter.scanner import find_images
from image_sorter.viewer import SorterApp

RESULTS_FILENAME = "image-sorter-results.json"


def _enable_dpi_awareness() -> None:
    """Stop Windows from stretching the window on scaled displays, which blurs images."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def _ask_for_folder() -> Path | None:
    picker = tk.Tk()
    picker.withdraw()
    chosen = filedialog.askdirectory(parent=picker, title="Choose a folder of images")
    picker.destroy()
    return Path(chosen) if chosen else None


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="image-sorter",
        description="Sort images into yes / no / maybe, one full-screen image at a time.",
    )
    parser.add_argument(
        "folder", nargs="?", type=Path,
        help="folder to scan for images, subfolders included (opens a picker if omitted)",
    )
    parser.add_argument(
        "-o", "--output", type=Path,
        help=f"where to save the results (default: FOLDER/{RESULTS_FILENAME})",
    )
    args = parser.parse_args()

    _enable_dpi_awareness()

    folder = args.folder or _ask_for_folder()
    if folder is None:
        return
    folder = folder.resolve()
    if not folder.is_dir():
        sys.exit(f"Not a folder: {folder}")

    print(f"Scanning {folder} ...")
    images = find_images(folder)
    if not images:
        sys.exit(f"No images found in {folder}")

    output = (args.output or folder / RESULTS_FILENAME).resolve()
    try:
        results = Results.load(output, folder)
    except (OSError, ValueError) as exc:
        sys.exit(f"Could not read existing results {output}: {exc}")

    already = sum(1 for p in images if results.get(p.relative_to(folder).as_posix()))
    print(f"Found {len(images)} images ({already} already sorted). Results go to {output}")

    window = tk.Tk()
    SorterApp(window, images, folder, results)
    window.mainloop()

    counts = results.counts()
    print("Done: " + ", ".join(f"{n} {label}" for label, n in counts.items()))
