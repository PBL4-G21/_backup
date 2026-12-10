"""!
@file pipeline.py
@brief Turns one source picture (or video frame) into the frame each projector must show.
"""
import hashlib
import json

import cv2
import numpy as np

from stitcher.blend_mask import BlendMask
from stitcher.geometry import Geometry
from stitcher.image_source import ImageSource
from stitcher.keystone import Keystone
from stitcher.patterns import make_pattern
from stitcher.side import Side

## Below this scale a source is first shrunk with area averaging, to avoid aliasing.
_PRESHRINK_BELOW = 0.5


class Pipeline:
    """!
    @brief fit to canvas + crop + keystone (one warp) -> blend, for one side.

    Everything that depends only on the settings and the source size (warp matrix,
    masks) is built once and cached, so each video frame costs one warp and one multiply.
    """

    def __init__(self, settings):
        """!
        @param[in] settings A checked Settings object.
        """
        self.settings = settings
        self.geometry = Geometry(settings.projector_resolution,
                                 settings.image_width_cm, settings.projector_spacing_cm)
        self.frame_size = (self.geometry.res_x, self.geometry.res_y)
        self.keystones = {
            side: Keystone(settings.projector_resolution, settings.keystone.get(side.value))
            for side in Side
        }
        ## Live state, changed by the keyboard controls.
        self.blend_enabled = True
        self.keystone_enabled = True
        self.gamma = settings.projector_gamma
        self.curve = settings.blend_curve
        self._build_masks()

    # ----- live settings -----

    def set_blend(self, gamma=None, curve=None, enabled=None):
        """!
        @brief Change the blend while running; masks are rebuilt.

        @param[in] gamma   New projector gamma, or None to keep it.
        @param[in] curve   New curve name, or None to keep it.
        @param[in] enabled True/False to switch the blend on/off, or None to keep it.
        """
        if gamma is not None:
            self.gamma = min(3.0, max(1.0, float(gamma)))
        if curve is not None:
            self.curve = curve
        if enabled is not None:
            self.blend_enabled = bool(enabled)
        self._build_masks()

    def set_keystone(self, side, corners):
        """!
        @brief Replace one side's keystone corners while running.

        @param[in] side    Side.LEFT or Side.RIGHT.
        @param[in] corners 4 [x, y] points (TL, TR, BR, BL), or None for no correction.
        """
        self.keystones[side] = Keystone(self.settings.projector_resolution, corners)
        self._plans = {}

    def _build_masks(self):
        res_x = self.geometry.res_x
        self.masks = {side: BlendMask(res_x, self.geometry.overlap_px, side, self.gamma, self.curve)
                      for side in Side}
        self._plans = {}

    # ----- rendering -----

    def render(self, source_image, side, blend=None, keystone=None):
        """!
        @brief Make the frame for one projector.

        @param[in] source_image The whole picture, any size (H x W x 3, uint8).
        @param[in] side         Side.LEFT or Side.RIGHT.
        @param[in] blend        False skips the fade; None uses the live setting.
        @param[in] keystone     False skips the perspective warp; None uses the live setting.
        @return Frame of the projector's resolution, uint8.
        """
        blend = self.blend_enabled if blend is None else blend
        keystone = self.keystone_enabled if keystone is None else keystone
        src = source_image
        scale = self.geometry.source_scale((src.shape[1], src.shape[0]), self.settings.scale_mode)
        if scale < _PRESHRINK_BELOW:
            size = (max(1, round(src.shape[1] * scale)), max(1, round(src.shape[0] * scale)))
            src = cv2.resize(src, size, interpolation=cv2.INTER_AREA)

        matrix, mask = self._plan((src.shape[1], src.shape[0]), side, blend, keystone)
        if matrix[2, 0] == 0 and matrix[2, 1] == 0 and matrix[2, 2] == 1:
            frame = cv2.warpAffine(src, matrix[:2], self.frame_size, flags=cv2.INTER_LINEAR,
                                   borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        else:
            frame = cv2.warpPerspective(src, matrix, self.frame_size, flags=cv2.INTER_LINEAR,
                                        borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        if mask is None:
            return frame
        if isinstance(mask, BlendMask):
            return mask.apply(frame)
        out = frame.astype(np.float32) * mask
        return np.clip(np.rint(out), 0, 255).astype(np.uint8)

    def _plan(self, src_size, side, blend, keystone):
        """!
        @brief Warp matrix and mask for one source size and side (cached).

        @return (3x3 matrix, mask) where mask is None, a BlendMask (columns only), or a
                warped H x W x 1 float32 weight picture when keystone is on.
        """
        key = (src_size, side, blend, keystone)
        if key not in self._plans:
            matrix = self.geometry.side_transform(src_size, side, self.settings.scale_mode)
            ks = self.keystones[side]
            mask = self.masks[side] if blend else None
            if keystone and ks.enabled:
                matrix = ks.matrix @ matrix
                if mask is not None:
                    mask = ks.apply(mask.as_image(self.geometry.res_y))[:, :, None]
            self._plans[key] = (matrix, mask)
        return self._plans[key]

    def render_file(self, side):
        """!
        @brief Read settings.source_path and render one side.
        """
        return self.render(ImageSource(self.settings.source_path).read(), side)

    def pattern_canvas(self, name):
        """!
        @brief A test pattern (see patterns.py) of the whole canvas, overlap marked.
        """
        g = self.geometry
        start = g.region(Side.RIGHT).x_start
        return make_pattern(name, g.canvas_size, start, start + g.overlap_px)

    def render_pattern(self, name, side):
        """!
        @brief Render a test pattern for one side.
        """
        return self.render(self.pattern_canvas(name), side)

    def simulate_wall(self, left, right):
        """!
        @brief Approximate what the wall shows: add the LIGHT of both projectors.

        Converts pixel values to light with the projector gamma, adds the two frames at
        their positions on the canvas, and converts back. Ignores keystone.

        @param[in] left  Left frame (without keystone).
        @param[in] right Right frame (without keystone).
        @return Picture of canvas_size.
        """
        to_light, to_pixel = self._wall_tables()
        width, height = self.geometry.canvas_size
        light = np.zeros((height, width) + left.shape[2:], dtype=np.float32)
        for frame, side in ((left, Side.LEFT), (right, Side.RIGHT)):
            r = self.geometry.region(side)
            light[:, r.x_start:r.x_start + r.width] += to_light[frame]
        # Look-up tables instead of float powers: fast enough for a live video preview.
        index = np.minimum(light * 65535.0, 65535.0).astype(np.uint16)
        return to_pixel[index]

    def _wall_tables(self):
        """!
        @brief Cached tables: pixel value -> light, and light (16 bit) -> pixel value.
        """
        g = self.settings.projector_gamma
        if getattr(self, "_tables_gamma", None) != g:
            self._to_light = ((np.arange(256) / 255.0) ** g).astype(np.float32)
            self._to_pixel = np.rint((np.arange(65536) / 65535.0) ** (1.0 / g) * 255.0
                                     ).astype(np.uint8)
            self._tables_gamma = g
        return self._to_light, self._to_pixel

    def render_wall(self, source_image):
        """!
        @brief Both sides (blend on, keystone off) added on the simulated wall.
        """
        return self.simulate_wall(self.render(source_image, Side.LEFT, keystone=False),
                                  self.render(source_image, Side.RIGHT, keystone=False))

    # ----- checks between computers -----

    def fingerprint(self, source_desc=()):
        """!
        @brief Short code of everything both computers must agree on.

        Resolution, w, d, gamma, curve, scale mode and a description of the content
        (size, and for a video frame count and fps). If the code differs between the two
        Macs the seam will not line up. Keystone and side are left out because they are
        allowed to differ. The content is described by its size, not the file's bytes, so a
        re-encoded copy of the same video still matches.

        @param[in] source_desc Tuple describing the source, e.g. ("video", 2560, 800, 300, 30.0).
        @return 8-character hex string.
        """
        s = self.settings
        data = [list(s.projector_resolution), round(float(s.image_width_cm), 3),
                round(float(s.projector_spacing_cm), 3), round(float(s.projector_gamma), 3),
                s.blend_curve, s.scale_mode, list(source_desc)]
        return hashlib.sha1(json.dumps(data).encode()).hexdigest()[:8]
