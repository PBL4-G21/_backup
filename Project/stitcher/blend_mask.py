"""!
@file blend_mask.py
@brief Brightness fade across the overlap so the seam is invisible.

Why gamma matters: a projector turns pixel value v (0..1) into light v ** gamma.
We want the LIGHT of the two projectors to add up to 1 everywhere in the overlap:

    light_left(t) + light_right(t) = 1,   t = 0..1 across the overlap

So we choose the light ramp r(t) first (linear or smoothstep), then convert it to a
pixel weight with weight = r ** (1 / gamma). With gamma = 1 the overlap looks too dark.
"""
import numpy as np

from stitcher.side import Side

## Shapes of the light ramp, in the order the live "c" key cycles through them.
CURVES = ("smoothstep", "linear")


class BlendMask:
    """!
    @brief Builds the per-column weights for one projector and applies them.
    """

    def __init__(self, width, overlap_px, side, gamma=2.2, curve="smoothstep"):
        """!
        @brief Build the weights once; they are the same for every frame.

        @param[in] width      Width of one projector frame [px].
        @param[in] overlap_px Width of the overlap [px].
        @param[in] side       Side.LEFT fades out on its right edge, Side.RIGHT fades in on its left edge.
        @param[in] gamma      Projector display gamma.
        @param[in] curve      "linear" or "smoothstep" shape of the light ramp.
        """
        if not 0 < overlap_px <= width:
            raise ValueError(f"overlap_px must be in 1..{width}, got {overlap_px}")
        # Sample at pixel centres so the two sides are exact mirror images.
        t = (np.arange(overlap_px) + 0.5) / overlap_px
        light = self.light_ramp(t, curve)  # 0 -> 1, right projector's share
        if side is Side.LEFT:
            light = 1.0 - light
        fade = light ** (1.0 / gamma)

        self.weights = np.ones(width, dtype=np.float32)
        if side is Side.LEFT:
            self.columns = slice(width - overlap_px, width)
        else:
            self.columns = slice(0, overlap_px)
        self.weights[self.columns] = fade

    @staticmethod
    def light_ramp(t, curve):
        """!
        @brief Share of light from the right projector at position t.

        Both curves satisfy r(t) + r(1 - t) = 1, so left + right = 1.

        @param[in] t     Positions 0..1 across the overlap.
        @param[in] curve "linear" or "smoothstep".
        @return Array of the same shape as t, values 0..1.
        """
        if curve == "linear":
            return t
        if curve == "smoothstep":
            return t * t * (3.0 - 2.0 * t)
        raise ValueError(f"unknown blend curve {curve!r}")

    def as_image(self, height):
        """!
        @brief The weights as a height x width float32 picture (used to warp the mask).
        """
        return np.tile(self.weights, (height, 1))

    def apply(self, frame):
        """!
        @brief Multiply each column of a frame by its weight.

        Only the overlap columns are calculated; the rest is copied.

        @param[in] frame Picture (H x W x C, uint8), W must equal the mask width.
        @return New uint8 picture; the input is not changed.
        """
        if frame.shape[1] != self.weights.shape[0]:
            raise ValueError(f"frame width {frame.shape[1]} != mask width {self.weights.shape[0]}")
        out = frame.copy()
        part = frame[:, self.columns].astype(np.float32)
        w = self.weights[self.columns].reshape((1, -1) + (1,) * (frame.ndim - 2))
        out[:, self.columns] = np.clip(np.rint(part * w), 0, 255).astype(np.uint8)
        return out
