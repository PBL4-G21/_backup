"""!
@file keystone_editor.py
@brief Corner editing logic for tools/adjust_keystone.py (kept apart so it can be tested).
"""
import numpy as np

## Names of the corners, in the order Keystone expects them.
CORNER_NAMES = ("top-left", "top-right", "bottom-right", "bottom-left")


class KeystoneEditor:
    """!
    @brief Four movable corner points inside one projector's frame.
    """

    def __init__(self, resolution, corners=None):
        """!
        @param[in] resolution (width, height) of the projector [px].
        @param[in] corners    Start corners, or None for the full frame (no correction).
        """
        self.width, self.height = int(resolution[0]), int(resolution[1])
        self.corners = (np.array(corners, dtype=float) if corners is not None
                        else self.full_frame())
        ## Index of the selected corner (0..3).
        self.selected = 0

    def full_frame(self):
        """!
        @brief Corners of the whole frame = no correction.
        """
        w, h = self.width, self.height
        return np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=float)

    def reset(self):
        """!
        @brief Back to no correction.
        """
        self.corners = self.full_frame()

    def select(self, index):
        """!
        @brief Choose the corner that move() changes.
        """
        self.selected = int(index) % 4

    def nearest(self, x, y):
        """!
        @brief Index of the corner closest to (x, y).
        """
        d = np.hypot(self.corners[:, 0] - x, self.corners[:, 1] - y)
        return int(np.argmin(d))

    def move(self, dx, dy):
        """!
        @brief Move the selected corner, kept inside the frame.
        """
        self.place(self.corners[self.selected][0] + dx, self.corners[self.selected][1] + dy)

    def place(self, x, y):
        """!
        @brief Put the selected corner at (x, y), kept inside the frame.
        """
        self.corners[self.selected] = (min(max(x, 0), self.width), min(max(y, 0), self.height))

    def is_identity(self):
        """!
        @brief True if the corners are the full frame.
        """
        return bool(np.allclose(self.corners, self.full_frame()))

    def to_list(self):
        """!
        @brief Corners for the settings file, or None when there is no correction.
        """
        if self.is_identity():
            return None
        return [[round(float(x), 1), round(float(y), 1)] for x, y in self.corners]
