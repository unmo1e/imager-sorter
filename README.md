# image-sorter

Walk through every image in a folder (subfolders included), one at a time in
full screen, and mark each one **yes**, **no** or **maybe**. Decisions are
saved to a JSON file after every key press, so you can quit at any time and
pick up where you left off.

## Run

```sh
uv run image-sorter "D:\Photos\Trip"          # sort a folder
uv run image-sorter                           # pick the folder in a dialog
uv run image-sorter "D:\Photos" -o picks.json # save results somewhere else
```

## Keys

| Key                 | Action                                  |
| ------------------- | --------------------------------------- |
| `Y` / `N` / `M`     | yes / no / maybe, then the next image   |
| `←` or `Backspace`  | previous image (press Y/N/M to change it) |
| `→`                 | skip without deciding                   |
| `Enter`             | on the end screen: first unsorted image |
| `H`                 | hide or show the help and counts        |
| `Esc` or `Q`        | quit                                    |

Holding a decision key down only counts once, so you can't sort a run of
images by accident.

## Results

By default the results go to `image-sorter-results.json` inside the sorted
folder. Paths are relative to that folder and use forward slashes:

```json
{
  "root": "D:\\Photos\\Trip",
  "updated": "2026-12-10T21:14:17",
  "yes": ["day1/beach.jpg", "day2/sunset.png"],
  "no": ["day1/blurry.jpg"],
  "maybe": ["day2/group.jpg"]
}
```

Next time you run it on the same folder, it starts at the first image you
haven't sorted yet.

Supported formats: JPEG, PNG, GIF (first frame), BMP, WebP, TIFF.
