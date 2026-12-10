"""!
@file settings.py
@brief Loads and checks the JSON settings file.
"""
import json
import math
import os
from dataclasses import dataclass, field

from stitcher.side import Side

## Allowed values of blend_curve.
BLEND_CURVES = ("linear", "smoothstep")
## Allowed values of scale_mode.
SCALE_MODES = ("cover", "contain")


class SettingsError(ValueError):
    """!
    @brief Raised when the settings file is missing a value or has a wrong one.
    """


@dataclass
class Settings:
    """!
    @brief All values the program needs, read from one JSON file.

    Both computers (or both windows) use the same file; only @c side differs.

    @attention Lengths on the wall are in cm, sizes on the projector are in px.
    """
    ## Resolution of one projector, (width, height) [px].
    projector_resolution: tuple
    ## Width of the picture of ONE projector on the wall [cm].
    image_width_cm: float
    ## Distance from the left edge of the left picture to the left edge of the right picture [cm].
    projector_spacing_cm: float
    ## Path of the picture to show. A relative path is relative to the settings file.
    source_path: str
    ## Which projector this run drives.
    side: Side = Side.LEFT
    ## Display gamma of the projectors (about 2.2). Used so the two halves add up in light.
    projector_gamma: float = 2.2
    ## Shape of the fade in the overlap: "linear" or "smoothstep".
    blend_curve: str = "smoothstep"
    ## "cover" fills the canvas and cuts the edges, "contain" shows all with black bars.
    scale_mode: str = "cover"
    ## Keystone corners per side: {"left": [[x, y] * 4] or None, "right": ...} [px].
    keystone: dict = field(default_factory=lambda: {"left": None, "right": None})
    ## Top-left of each projector's screen on the desktop: {"left": [x, y] or None, ...} [px].
    window_positions: dict = field(default_factory=lambda: {"left": None, "right": None})

    @classmethod
    def load(cls, path, check_source=True):
        """!
        @brief Read a settings file and check it.

        @param[in] path         Path of the JSON settings file.
        @param[in] check_source False to allow a missing source_path (pre-rendered videos).
        @return A checked Settings object.
        @exception FileNotFoundError If the file does not exist.
        @exception SettingsError If the file is not valid or a value is wrong.
        """
        with open(path, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError as e:
                raise SettingsError(f"{path} is not valid JSON: {e}") from e
        if not isinstance(data, dict):
            raise SettingsError(f"{path} must contain a JSON object")

        required = ("projector_resolution", "image_width_cm", "projector_spacing_cm", "source_path")
        missing = [key for key in required if key not in data]
        if missing:
            raise SettingsError(f"{path} is missing: {', '.join(missing)}")

        source = os.path.expanduser(str(data["source_path"]))
        if not os.path.isabs(source):
            source = os.path.join(os.path.dirname(os.path.abspath(path)), source)

        keystone = data.get("keystone") or {}
        positions = data.get("window_positions") or {}
        settings = cls(
            projector_resolution=tuple(data["projector_resolution"]),
            image_width_cm=data["image_width_cm"],
            projector_spacing_cm=data["projector_spacing_cm"],
            source_path=source,
            side=Side.parse(data.get("side", "left")),
            projector_gamma=data.get("projector_gamma", 2.2),
            blend_curve=str(data.get("blend_curve", "smoothstep")).lower(),
            scale_mode=str(data.get("scale_mode", "cover")).lower(),
            keystone={"left": keystone.get("left"), "right": keystone.get("right")},
            window_positions={"left": positions.get("left"), "right": positions.get("right")},
        )
        settings.validate(check_source)
        return settings

    def validate(self, check_source=True):
        """!
        @brief Check every value. Called by load(); call it again after changing a value.

        @param[in] check_source False to skip the check that source_path exists.

        @exception SettingsError Names the first wrong value.
        """
        res = self.projector_resolution
        if len(res) != 2 or not all(_is_int(v) and v > 0 for v in res):
            raise SettingsError(f"projector_resolution must be [width, height] > 0, got {res!r}")
        w, d = self.image_width_cm, self.projector_spacing_cm
        if not _is_positive(w):
            raise SettingsError(f"image_width_cm must be > 0, got {w!r}")
        if not _is_positive(d):
            raise SettingsError(f"projector_spacing_cm must be > 0, got {d!r}")
        if d >= w:
            raise SettingsError(
                f"projector_spacing_cm ({d}) must be smaller than image_width_cm ({w}), "
                "otherwise the pictures do not overlap")
        if not _is_positive(self.projector_gamma) or not 1.0 <= self.projector_gamma <= 3.0:
            raise SettingsError(f"projector_gamma must be between 1.0 and 3.0, got {self.projector_gamma!r}")
        if self.blend_curve not in BLEND_CURVES:
            raise SettingsError(f"blend_curve must be one of {BLEND_CURVES}, got {self.blend_curve!r}")
        if self.scale_mode not in SCALE_MODES:
            raise SettingsError(f"scale_mode must be one of {SCALE_MODES}, got {self.scale_mode!r}")
        for name, corners in self.keystone.items():
            if corners is not None and (len(corners) != 4 or any(len(p) != 2 for p in corners)):
                raise SettingsError(f"keystone.{name} must be 4 [x, y] points or null")
        for name, pos in self.window_positions.items():
            if pos is not None and len(pos) != 2:
                raise SettingsError(f"window_positions.{name} must be [x, y] or null")
        if check_source and not os.path.isfile(self.source_path):
            raise SettingsError(f"source_path not found: {self.source_path}")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_positive(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value > 0)
