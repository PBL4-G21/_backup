"""!
@file geometry.py
@brief Overlap size and the part of the picture each projector shows.

Model (both pictures the same size, side by side, same height):

    |<------------- w ------------->|
    |   left picture                |
                |<------------- w ------------->|
                |   right picture               |
    |<--- d --->|<-- o = w - d -->|

  o  [cm] = w - d
  o  [px] = o[cm] * resX / w
  canvas width [px] = 2 * resX - o[px]

@todo RES-1: replace this flat model with ray–plane intersection when the projectors are
      not square to the wall; the keystone step corrects the shape in the meantime.
"""
import math
from dataclasses import dataclass

import cv2
import numpy as np

from stitcher.side import Side


@dataclass(frozen=True)
class Region:
    """!
    @brief Columns of the combined canvas that one projector shows.
    """
    ## First column [px].
    x_start: int
    ## Number of columns [px].
    width: int


class Geometry:
    """!
    @brief Works out the overlap and the canvas from the measured sizes.
    """

    def __init__(self, resolution, image_width_cm, spacing_cm):
        """!
        @brief Store the measured values and compute the overlap once.

        @param[in] resolution   (width, height) of one projector [px].
        @param[in] image_width_cm Width of one projected picture [cm].
        @param[in] spacing_cm   Left edge to left edge distance [cm].
        @exception ValueError If the pictures do not overlap or overlap completely.
        """
        self.res_x, self.res_y = int(resolution[0]), int(resolution[1])
        overlap_cm = float(image_width_cm) - float(spacing_cm)
        # Round half up so every computer gets the same whole number.
        self.overlap_px = int(math.floor(overlap_cm * self.res_x / float(image_width_cm) + 0.5))
        if not 0 < self.overlap_px < self.res_x:
            raise ValueError(f"overlap must be between 1 and {self.res_x - 1} px, got {self.overlap_px}")

    @property
    def canvas_size(self):
        """!
        @brief Size of the combined picture both projectors show together.
        @return (width, height) [px].
        """
        return 2 * self.res_x - self.overlap_px, self.res_y

    def region(self, side):
        """!
        @brief Columns of the canvas that one projector shows.

        @param[in] side Side.LEFT or Side.RIGHT.
        @return Region with x_start and width (width is always resX).
        """
        if side is Side.LEFT:
            return Region(0, self.res_x)
        return Region(self.res_x - self.overlap_px, self.res_x)

    def fit_to_canvas(self, image, mode="cover"):
        """!
        @brief Scale a picture to the canvas size without stretching it.

        @param[in] image Picture (H x W x 3, uint8).
        @param[in] mode  "cover": fill and cut the edges; "contain": all visible, black bars.
        @return New array of exactly canvas_size.
        """
        dst_w, dst_h = self.canvas_size
        src_h, src_w = image.shape[:2]
        pick = max if mode == "cover" else min
        scale = pick(dst_w / src_w, dst_h / src_h)
        new_w = max(1, round(src_w * scale))
        new_h = max(1, round(src_h * scale))
        if mode == "cover":
            new_w, new_h = max(new_w, dst_w), max(new_h, dst_h)
        else:
            new_w, new_h = min(new_w, dst_w), min(new_h, dst_h)
        interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
        resized = cv2.resize(image, (new_w, new_h), interpolation=interp)

        if mode == "cover":
            x0, y0 = (new_w - dst_w) // 2, (new_h - dst_h) // 2
            return resized[y0:y0 + dst_h, x0:x0 + dst_w].copy()
        canvas = np.zeros((dst_h, dst_w) + image.shape[2:], dtype=image.dtype)
        x0, y0 = (dst_w - new_w) // 2, (dst_h - new_h) // 2
        canvas[y0:y0 + new_h, x0:x0 + new_w] = resized
        return canvas

    def side_transform(self, src_size, side, mode="cover"):
        """!
        @brief 3x3 matrix taking source pixels straight to one projector's frame.

        Does fit_to_canvas() and crop() in one step, so a video frame needs only one
        warp (no full-size resize, then a cut). Pixel centres are mapped exactly.

        @param[in] src_size (width, height) of the source [px].
        @param[in] side     Side.LEFT or Side.RIGHT.
        @param[in] mode     "cover" or "contain", as in fit_to_canvas().
        @return numpy 3x3 float64 matrix (source -> frame).
        """
        src_w, src_h = src_size
        dst_w, dst_h = self.canvas_size
        pick = max if mode == "cover" else min
        s = pick(dst_w / src_w, dst_h / src_h)
        # Centre the scaled picture on the canvas (negative offset = cut, positive = bars).
        tx = (dst_w - src_w * s) / 2.0 - self.region(side).x_start
        ty = (dst_h - src_h * s) / 2.0
        # Map pixel centres: (x + 0.5) * s + t = x' + 0.5
        return np.array([[s, 0.0, tx + 0.5 * s - 0.5],
                         [0.0, s, ty + 0.5 * s - 0.5],
                         [0.0, 0.0, 1.0]])

    def source_scale(self, src_size, mode="cover"):
        """!
        @brief Scale factor from the source to the canvas.
        """
        dst_w, dst_h = self.canvas_size
        pick = max if mode == "cover" else min
        return pick(dst_w / src_size[0], dst_h / src_size[1])

    def crop(self, canvas, side):
        """!
        @brief Cut one projector's part out of the canvas.

        @param[in] canvas Picture of canvas_size.
        @param[in] side   Side.LEFT or Side.RIGHT.
        @return Copy of the part, resX wide.
        """
        r = self.region(side)
        return canvas[:, r.x_start:r.x_start + r.width].copy()
