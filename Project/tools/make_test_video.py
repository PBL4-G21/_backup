"""!
@file make_test_video.py
@brief Write a test video that makes sync and blend errors easy to see.

  - the frame number is written in the middle (across the seam) and once on each half:
    if the two Macs are out of step the middle number is doubled/smeared and the two
    half numbers differ;
  - a white bar sweeps across the whole picture: it must cross the seam without a jump,
    flash or dark band;
  - the video loops without a jump (the bar goes out and back).

Usage: python tools/make_test_video.py [out.mp4] [--seconds 10] [--fps 30] [--size 2560x800]
"""
import argparse
import os
import sys

import cv2
import numpy as np


def draw_frame(index, count, width, height):
    """!
    @brief One frame of the test video.

    @param[in] index  Frame number.
    @param[in] count  Number of frames in the video.
    @param[in] width  Frame width [px].
    @param[in] height Frame height [px].
    @return BGR uint8 picture.
    """
    img = np.full((height, width, 3), 35, np.uint8)
    step = max(20, width // 32)
    img[:, ::step] = 70
    img[::step, :] = 70
    # Background gradient on the bottom strip (shows banding in the overlap).
    strip = height // 6
    img[-strip:] = np.linspace(0, 255, width, dtype=np.uint8)[None, :, None]

    # Bar: out and back over one loop.
    t = index / max(1, count - 1)
    phase = 1.0 - abs(2.0 * t - 1.0)
    bar = max(8, width // 50)
    x = int(phase * (width - bar))
    img[: height - strip, x:x + bar] = 255

    font = cv2.FONT_HERSHEY_SIMPLEX
    big = height / 220.0
    text = f"{index:04d}"
    (tw, th), _ = cv2.getTextSize(text, font, big, 8)
    cv2.putText(img, text, ((width - tw) // 2, (height + th) // 2), font, big, (0, 220, 255), 8,
                cv2.LINE_AA)
    small = big / 2.5
    for cx in (width // 4, 3 * width // 4):
        (sw, _sh), _ = cv2.getTextSize(text, font, small, 3)
        cv2.putText(img, text, (cx - sw // 2, height // 5), font, small, (255, 255, 255), 3,
                    cv2.LINE_AA)
    # A moving circle in each half.
    r = height // 12
    cy = int(height * 0.65)
    for cx in (width // 4, 3 * width // 4):
        angle = 2 * np.pi * t
        px = int(cx + r * 2 * np.cos(angle))
        py = int(cy + r * np.sin(angle))
        cv2.circle(img, (px, py), r // 2, (80, 200, 80), -1, cv2.LINE_AA)
    return img


def make_test_video(path, seconds=10.0, fps=30.0, size=(2560, 800)):
    """!
    @brief Write the test video.

    @return Number of frames written.
    @exception OSError If the file cannot be written.
    """
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    count = max(2, int(round(seconds * fps)))
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    if not writer.isOpened():
        raise OSError(f"cannot write video {path}")
    try:
        for i in range(count):
            writer.write(draw_frame(i, count, size[0], size[1]))
    finally:
        writer.release()
    return count


def main(argv=None):
    a = argparse.ArgumentParser(description="Write a test video for sync and blending.")
    a.add_argument("out", nargs="?", default="assets/test_video.mp4")
    a.add_argument("--seconds", type=float, default=10.0)
    a.add_argument("--fps", type=float, default=30.0)
    a.add_argument("--size", default="2560x800", help="WIDTHxHEIGHT")
    a.add_argument("--force", action="store_true", help="overwrite an existing file")
    args = a.parse_args(argv)
    if os.path.exists(args.out) and not args.force:
        print(f"{args.out} already exists (use --force to write it again)")
        return 0
    try:
        size = tuple(int(v) for v in args.size.lower().split("x"))
        assert len(size) == 2
    except (ValueError, AssertionError):
        print("--size must look like 2560x800", file=sys.stderr)
        return 2
    count = make_test_video(args.out, args.seconds, args.fps, size)
    print(f"wrote {args.out}: {count} frames, {size[0]}x{size[1]}, {args.fps:g} fps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
