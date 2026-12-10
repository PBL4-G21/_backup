"""!
@file adjust_keystone.py
@brief Move the four corners of one projector's picture until it is a rectangle on the
       wall and lines up with the other projector; then save them to the settings file.

Usage:
  python tools/adjust_keystone.py settings.json --side left

Run it on each Mac while the other one shows its grid (python main.py settings.json
--side right, then press t). Controls:
  1 2 3 4         select corner (top-left, top-right, bottom-right, bottom-left)
  mouse drag      move the nearest corner
  arrows / i j k l  move the selected corner
  [ / ]           step 1 px / 10 px
  r               reset (no correction)
  Enter or p      save to the settings file
  q / Esc         quit (unsaved changes are lost)
"""
import argparse
import os
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stitcher.display import ProjectorWindow  # noqa: E402
from stitcher.keystone_editor import CORNER_NAMES, KeystoneEditor  # noqa: E402
from stitcher.pipeline import Pipeline  # noqa: E402
from stitcher.screens import projector_screens  # noqa: E402
from stitcher.settings import Settings  # noqa: E402
from stitcher.settings_file import update_settings  # noqa: E402
from stitcher.side import Side  # noqa: E402

## waitKeyEx codes of the arrow keys on macOS, Linux and Windows: (dx, dy).
ARROWS = {
    63232: (0, -1), 63233: (0, 1), 63234: (-1, 0), 63235: (1, 0),
    65362: (0, -1), 65364: (0, 1), 65361: (-1, 0), 65363: (1, 0),
    2490368: (0, -1), 2621440: (0, 1), 2424832: (-1, 0), 2555904: (1, 0),
}
LETTERS = {ord("i"): (0, -1), ord("k"): (0, 1), ord("j"): (-1, 0), ord("l"): (1, 0)}


def draw(pipeline, editor, side):
    """!
    @brief Grid through the current keystone, with the corners marked.
    """
    pipeline.set_keystone(side, editor.to_list())
    img = pipeline.render_pattern("grid", side)
    for i, (x, y) in enumerate(editor.corners.astype(int)):
        colour = (0, 0, 255) if i == editor.selected else (0, 255, 255)
        cv2.circle(img, (int(x), int(y)), 14, colour, 3)
        cv2.putText(img, str(i + 1), (int(x) + 12, int(y) + 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                    colour, 2)
    return img


def main(argv=None):
    a = argparse.ArgumentParser(description="Adjust keystone corners for one projector.")
    a.add_argument("settings")
    a.add_argument("--side", choices=["left", "right"], type=str.lower)
    args = a.parse_args(argv)

    settings = Settings.load(args.settings)
    side = Side.parse(args.side) if args.side else settings.side
    pipeline = Pipeline(settings)
    editor = KeystoneEditor(settings.projector_resolution, settings.keystone.get(side.value))

    screens = projector_screens()
    pos = settings.window_positions.get(side.value) or ((screens[0].x, screens[0].y) if screens else None)
    window = ProjectorWindow(f"keystone {side.value}", pos)
    window.show(draw(pipeline, editor, side))

    def on_mouse(event, x, y, flags, _param):
        if event == cv2.EVENT_LBUTTONDOWN:
            editor.select(editor.nearest(x, y))
            editor.place(x, y)
        elif event == cv2.EVENT_MOUSEMOVE and flags & cv2.EVENT_FLAG_LBUTTON:
            editor.place(x, y)
        else:
            return
        window.show(draw(pipeline, editor, side))

    cv2.setMouseCallback(window.name, on_mouse)
    step = 1
    print(__doc__.split("Controls:")[1])
    while True:
        key = cv2.waitKeyEx(30)
        if key == -1:
            continue
        low = key & 0xFF
        if low in (27, ord("q")) and key not in ARROWS:
            print("quit without saving")
            break
        if key in ARROWS or key in LETTERS:
            dx, dy = ARROWS.get(key) or LETTERS[key]
            editor.move(dx * step, dy * step)
        elif ord("1") <= low <= ord("4"):
            editor.select(low - ord("1"))
            print("selected", CORNER_NAMES[editor.selected])
        elif low == ord("["):
            step = 1
        elif low == ord("]"):
            step = 10
        elif low == ord("r"):
            editor.reset()
        elif low in (13, 10, ord("p")):
            update_settings(args.settings, {("keystone", side.value): editor.to_list()})
            print(f"saved keystone.{side.value} = {editor.to_list()} to {args.settings}")
        else:
            continue
        window.show(draw(pipeline, editor, side))
    window.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
