"""!
@file show_test_pattern.py
@brief Full-screen grid for measuring w and d and for aligning the projectors.

Usage: python tools/show_test_pattern.py [--width 1280 --height 800] [--x 1920 --y 0]
Press q or Esc to close.
"""
import argparse
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stitcher.display import ProjectorWindow, is_quit, poll_key  # noqa: E402


def make_pattern(width, height, step=80):
    """!
    @brief White grid on black with a red border and a centre cross.
    @return Array height x width x 3, uint8.
    """
    img = np.zeros((height, width, 3), np.uint8)
    img[:, ::step] = 255
    img[::step, :] = 255
    cv2.rectangle(img, (0, 0), (width - 1, height - 1), (0, 0, 255), 4)
    cv2.line(img, (width // 2, 0), (width // 2, height), (0, 255, 0), 3)
    cv2.line(img, (0, height // 2), (width, height // 2), (0, 255, 0), 3)
    return img


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--width", type=int, default=1280)
    a.add_argument("--height", type=int, default=800)
    a.add_argument("--x", type=int, help="screen left edge on the desktop")
    a.add_argument("--y", type=int, default=0)
    args = a.parse_args()
    pos = (args.x, args.y) if args.x is not None else None
    window = ProjectorWindow("test pattern", pos)
    window.show(make_pattern(args.width, args.height))
    while not is_quit(poll_key(50)):
        pass
    window.close()
