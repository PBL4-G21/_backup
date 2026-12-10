import numpy as np

CURVE_SHAPES = ["linear", "smoothstep", "cosine", "ease"]


class CalculateOverlap:
    """Works out how many pixels the two projectors share,
    and the alpha ramp (the fade) across that overlap."""

    def __init__(self, configReader, side, imageWidth):
        self.side = side
        self.overlapWidth = 0
        self.curveShape = configReader.getCurveShape()
        self.curveStrength = configReader.getCurveStrength()

        if configReader.getOverlap() > 0:
            # overlap was set by hand in the config
            self.overlapWidth = configReader.getOverlap()
        else:
            # overlap on the wall = picture width - distance between the pictures
            overlapOnWall = configReader.getProjectionLength() - configReader.getDistanceBetweenProjector()
            overlapFraction = overlapOnWall / configReader.getProjectionLength()
            self.overlapWidth = int(overlapFraction * configReader.getImageWidth())

        # overlap can't be bigger than the image
        if imageWidth <= self.overlapWidth:
            self.overlapWidth = imageWidth // 3

    def shapeCurve(self, ramp):
        """Bends a straight 0 -> 1 ramp into the chosen shape.
        Every shape is symmetric, so the left fade-out and right fade-in still add up to 1."""
        if self.curveShape == "smoothstep":
            return 3 * ramp ** 2 - 2 * ramp ** 3

        if self.curveShape == "cosine":
            return (1 - np.cos(np.pi * ramp)) / 2

        if self.curveShape == "ease":
            # first half curves up, second half is the mirror image
            firstHalf = 0.5 * (2 * ramp) ** self.curveStrength
            secondHalf = 1 - 0.5 * (2 * (1 - ramp)) ** self.curveStrength
            return np.where(ramp < 0.5, firstHalf, secondHalf)

        # "linear" (or anything we don't know)
        return ramp

    def alphaGamma(self):
        """The alpha ramp across the overlap for this side.
        Left fades out (1 -> 0), right fades in (0 -> 1)."""
        ramp = np.linspace(0.0, 1.0, self.overlapWidth)
        curve = self.shapeCurve(ramp)

        if self.side == "left":
            return 1.0 - curve
        return curve
