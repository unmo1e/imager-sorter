"""The full-screen window that shows one image at a time and records decisions."""

import tkinter as tk
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps, ImageTk

from image_sorter.results import LABELS, Results

DECISION_KEYS = {"y": "yes", "n": "no", "m": "maybe"}
LABEL_COLORS = {"yes": "#2ea043", "no": "#da3633", "maybe": "#bb8009"}
HELP_TEXT = "Y yes    N no    M maybe    ← / → back / skip    H hide help    Esc quit"
FONT = "Segoe UI"
MARGIN = 24
PREFETCH_AHEAD = 2


def load_fitted(path: Path, max_w: int, max_h: int) -> Image.Image:
    """Decode an image, apply its EXIF rotation and scale it to fit max_w x max_h."""
    with Image.open(path) as src:
        # For JPEGs this lets the decoder skip detail we would throw away anyway.
        src.draft("RGB", (max(max_w, max_h),) * 2)
        img = ImageOps.exif_transpose(src)
    has_alpha = img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info
    img = img.convert("RGBA" if has_alpha else "RGB")
    scale = min(max_w / img.width, max_h / img.height)
    size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
    if size != img.size:
        img = img.resize(size, Image.Resampling.LANCZOS)
    return img


class SorterApp:
    def __init__(
        self, window: tk.Tk, images: list[Path], image_root: Path, results: Results
    ) -> None:
        self.window = window
        self.images = images
        self.keys = [p.relative_to(image_root).as_posix() for p in images]
        self.results = results
        self.index = self._first_unsorted()
        self.show_help = True
        self._save_error: str | None = None
        self._photo: ImageTk.PhotoImage | None = None  # Tk drops images nothing references
        self._held: set[str] = set()
        self._pool = ThreadPoolExecutor(max_workers=2)
        self._loading: dict[int, Future[Image.Image]] = {}

        self.width = window.winfo_screenwidth()
        self.height = window.winfo_screenheight()
        window.title("Image Sorter")
        window.configure(bg="black")
        window.attributes("-fullscreen", True)
        self.canvas = tk.Canvas(window, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        window.bind("<KeyPress>", self._on_key_press)
        window.bind("<KeyRelease>", self._on_key_release)
        window.bind("<FocusOut>", lambda _event: self._held.clear())
        window.protocol("WM_DELETE_WINDOW", self.quit)
        window.focus_force()
        self.render()

    # --- actions -----------------------------------------------------------

    def decide(self, label: str) -> None:
        if self.index >= len(self.images):
            return
        self.results.set(self.keys[self.index], label)
        try:
            self.results.save()
            self._save_error = None
        except OSError as exc:
            self._save_error = f"Could not save results: {exc}"
        self.go_to(self.index + 1)

    def go_to(self, index: int) -> None:
        # len(self.images) is a valid stop: it's the end-of-folder screen.
        self.index = max(0, min(index, len(self.images)))
        self.render()

    def quit(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
        self.window.destroy()

    def _on_key_press(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        if key in DECISION_KEYS:
            # Ignore auto-repeat so holding a key down can't sort a run of images.
            if key in self._held:
                return
            self._held.add(key)
            self.decide(DECISION_KEYS[key])
        elif key in ("left", "backspace"):
            self.go_to(self.index - 1)
        elif key == "right":
            self.go_to(self.index + 1)
        elif key == "return" and self.index == len(self.images):
            self.go_to(self._first_unsorted())
        elif key == "h":
            self.show_help = not self.show_help
            self.render()
        elif key in ("escape", "q"):
            self.quit()

    def _on_key_release(self, event: tk.Event) -> None:
        self._held.discard(event.keysym.lower())

    # --- state helpers -----------------------------------------------------

    def _first_unsorted(self) -> int:
        return next(
            (i for i, key in enumerate(self.keys) if self.results.get(key) is None),
            len(self.keys),
        )

    def _counts(self) -> tuple[dict[str, int], int]:
        """Counts per label for the images in this folder, plus how many are unsorted."""
        counts = dict.fromkeys(LABELS, 0)
        for key in self.keys:
            label = self.results.get(key)
            if label is not None:
                counts[label] += 1
        return counts, len(self.keys) - sum(counts.values())

    def _counts_text(self) -> str:
        counts, unsorted = self._counts()
        parts = [f"{label} {n}" for label, n in counts.items()]
        return "    ".join([*parts, f"unsorted {unsorted}"])

    # --- image loading -----------------------------------------------------

    def _load(self, index: int) -> Future[Image.Image]:
        future = self._loading.get(index)
        if future is None:
            future = self._pool.submit(
                load_fitted, self.images[index], self.width, self.height
            )
            self._loading[index] = future
        return future

    def _cache_window(self) -> range:
        """Images worth keeping decoded: the previous one and the next few."""
        start = max(0, self.index - 1)
        stop = min(len(self.images), self.index + PREFETCH_AHEAD + 1)
        return range(start, stop)

    # --- drawing -----------------------------------------------------------

    def render(self) -> None:
        self.canvas.delete("all")
        self._photo = None
        if self.index < len(self.images):
            self._draw_image()
            self._draw_overlay()
        else:
            self._draw_done()
        if self._save_error:
            self._text(self.width // 2, MARGIN, self._save_error, anchor="n", fill="#ff7b72")

    def _draw_image(self) -> None:
        keep = self._cache_window()
        for i in [i for i in self._loading if i not in keep]:
            self._loading.pop(i).cancel()

        cx, cy = self.width // 2, self.height // 2
        try:
            img = self._load(self.index).result()
        except Exception as exc:  # a broken file shouldn't end the session
            self._text(
                cx, cy, f"Could not open this image\n\n{exc}",
                anchor="center", size=16, fill="#ff7b72", justify="center",
            )
        else:
            self._photo = ImageTk.PhotoImage(img)
            self.canvas.create_image(cx, cy, image=self._photo)

        for i in keep:
            self._load(i)

    def _draw_overlay(self) -> None:
        key = self.keys[self.index]
        self._text(MARGIN, MARGIN, f"{self.index + 1} / {len(self.images)}    {key}", anchor="nw")
        label = self.results.get(key)
        if label is not None:
            self._badge(self.width - MARGIN, MARGIN, label)
        if self.show_help:
            bottom = self.height - MARGIN
            self._text(MARGIN, bottom, HELP_TEXT, anchor="sw", size=12, fill="#d0d7de")
            self._text(self.width - MARGIN, bottom, self._counts_text(), anchor="se", size=12, fill="#d0d7de")

    def _draw_done(self) -> None:
        cx, cy = self.width // 2, self.height // 2
        _counts, unsorted = self._counts()
        if unsorted:
            title = "End of the folder"
            hint = f"{unsorted} image{'s' if unsorted != 1 else ''} still unsorted.  Enter jumps to the first one."
        else:
            title = "All images sorted"
            hint = ""
        hint += "\n← go back    Esc quit"
        self._text(cx, cy - 80, title, anchor="center", size=28, bold=True)
        self._text(cx, cy - 20, self._counts_text(), anchor="center", size=16)
        self._text(cx, cy + 40, hint.strip(), anchor="center", size=13, fill="#d0d7de", justify="center")
        self._text(cx, cy + 110, f"Results: {self.results.path}", anchor="center", size=11, fill="#8b949e")

    def _badge(self, right: int, top: int, label: str) -> None:
        pad_x, pad_y = 16, 8
        text_id = self.canvas.create_text(
            right - pad_x, top + pad_y, text=label.upper(), anchor="ne",
            fill="white", font=(FONT, 16, "bold"),
        )
        x1, y1, x2, y2 = self.canvas.bbox(text_id)
        rect = self.canvas.create_rectangle(
            x1 - pad_x, y1 - pad_y, x2 + pad_x, y2 + pad_y,
            fill=LABEL_COLORS[label], outline="",
        )
        self.canvas.tag_lower(rect, text_id)

    def _text(
        self, x: int, y: int, text: str, *, anchor: str, size: int = 14,
        fill: str = "white", bold: bool = False, justify: str = "left",
    ) -> None:
        """Draw text with a drop shadow so it stays readable over any image."""
        font = (FONT, size, "bold" if bold else "normal")
        for dx, color in ((2, "black"), (0, fill)):
            self.canvas.create_text(
                x + dx, y + dx, text=text, anchor=anchor, fill=color,
                font=font, justify=justify,
            )
