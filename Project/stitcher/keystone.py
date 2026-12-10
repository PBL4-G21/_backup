"""!
@file keystone.py
@brief Pre-warps a frame so a tilted projector still draws a rectangle on the wall.

A projector that is not square to the wall draws a trapezoid. If we know where, in the
projector's own pixels, the corners of the wanted rectangle are, we can warp the frame
into that quadrilateral (a homography). The rest of the frame stays black.

How to get the corners: show tools/show_test_pattern.py, then move the four corner points
until the picture on the wall is a rectangle lined up with the other projector, and write
the points into settings.json under "keystone".

@todo RES-1 / IMP: compute the corners from measured projector pose (ray–plane intersection)
      instead of adjusting them by hand.
"""
import cv2
import numpy as np


class Keystone:
    """!
    @brief Perspective correction for one projector.
    """

    def __init__(self, resolution, corners=None):
        """!
        @brief Build the homography once.

        @param[in] resolution (width, height) of the projector [px].
        @param[in] corners    Where the frame's corners should go, in projector pixels,
                              order: top-left, top-right, bottom-right, bottom-left.
                              None means no correction.
        """
        self.width, self.height = int(resolution[0]), int(resolution[1])
        self.matrix = None
        if corners is not None:
            src = np.float32([[0, 0], [self.width, 0], [self.width, self.height], [0, self.height]])
            dst = np.float32(corners)
            if dst.shape != (4, 2):
                raise ValueError(f"corners must be 4 (x, y) points, got shape {dst.shape}")
            self.matrix = cv2.getPerspectiveTransform(src, dst)

    @property
    def enabled(self):
        """!
        @brief True if a correction is set.
        """
        return self.matrix is not None

    def apply(self, frame):
        """!
        @brief Warp a frame; returns it unchanged when no correction is set.

        @param[in] frame Picture of the projector's size.
        @return Warped picture of the same size, black outside the quadrilateral.
        """
        if self.matrix is None:
            return frame
        return cv2.warpPerspective(frame, self.matrix, (self.width, self.height),
                                   flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                                   borderValue=0)
