"""!
@file controls.py
@brief Keys that change the blend while the program runs (on both pictures and video).

  b      blend on / off (to show the seam)
  k      keystone on / off
  g / h  projector gamma down / up by 0.1
  c      next blend curve
  t      next test pattern (grid, white, gray, off)
  f      full-screen on / off
  q, Esc quit
"""
from stitcher.blend_mask import CURVES
from stitcher.patterns import PATTERNS

## Help text printed at start.
HELP = ("keys: b blend  k keystone  g/h gamma -/+  c curve  t test pattern  "
        "f fullscreen  q/Esc quit")


class Controls:
    """!
    @brief Applies key presses to a Pipeline and remembers the chosen test pattern.
    """

    def __init__(self, pipeline, windows=()):
        """!
        @param[in] pipeline The Pipeline to change.
        @param[in] windows  ProjectorWindow objects (for the full-screen key).
        """
        self.pipeline = pipeline
        self.windows = list(windows)
        ## Name of the test pattern shown instead of the content, or None.
        self.pattern = None

    def handle(self, key):
        """!
        @brief React to one key.

        @param[in] key Key code from poll_key() (-1 for none).
        @return Text describing the change, or None if the key did nothing.
        """
        if key == -1:
            return None
        p = self.pipeline
        ch = chr(key) if 0 <= key < 256 else ""
        if ch == "b":
            p.set_blend(enabled=not p.blend_enabled)
        elif ch == "k":
            p.keystone_enabled = not p.keystone_enabled
        elif ch == "g":
            p.set_blend(gamma=round(p.gamma - 0.1, 2))
        elif ch == "h":
            p.set_blend(gamma=round(p.gamma + 0.1, 2))
        elif ch == "c":
            p.set_blend(curve=CURVES[(CURVES.index(p.curve) + 1) % len(CURVES)]
                        if p.curve in CURVES else CURVES[0])
        elif ch == "t":
            order = PATTERNS + (None,)
            self.pattern = order[(order.index(self.pattern) + 1) % len(order)]
        elif ch == "f":
            for w in self.windows:
                w.toggle_fullscreen()
            return "fullscreen toggled"
        else:
            return None
        return self.status()

    def snapshot(self):
        """!
        @brief The live settings as a dict (sent from the leader Mac to the follower).
        """
        p = self.pipeline
        return {"blend": p.blend_enabled, "keystone": p.keystone_enabled,
                "gamma": round(p.gamma, 2), "curve": p.curve, "pattern": self.pattern}

    def apply(self, live):
        """!
        @brief Take over live settings from snapshot() (of the other Mac).

        @param[in] live Dict from snapshot(); unknown or wrong values are ignored.
        @return True if anything changed.
        """
        before = self.snapshot()
        p = self.pipeline
        curve = live.get("curve") if live.get("curve") in CURVES else None
        gamma = live.get("gamma") if isinstance(live.get("gamma"), (int, float)) else None
        blend = live.get("blend") if isinstance(live.get("blend"), bool) else None
        p.set_blend(gamma=gamma, curve=curve, enabled=blend)
        if isinstance(live.get("keystone"), bool):
            p.keystone_enabled = live["keystone"]
        if live.get("pattern") in PATTERNS + (None,):
            self.pattern = live.get("pattern")
        return self.snapshot() != before

    def status(self):
        """!
        @brief One line with the current live settings.
        """
        p = self.pipeline
        return (f"blend={'on' if p.blend_enabled else 'off'} keystone="
                f"{'on' if p.keystone_enabled else 'off'} gamma={p.gamma:.1f} curve={p.curve} "
                f"pattern={self.pattern or 'off'}")
