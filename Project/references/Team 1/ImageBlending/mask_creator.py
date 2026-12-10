import numpy as np


class MaskCreator:
    """Turns the alpha ramp into a full mask for one part of the picture.

    gamma - compensates for the projector's gamma so the overlap doesn't look too dark
    alpha - how far the edge fades (1.0 = all the way to black)
    """

    def __init__(self, configReader, overlapPx):
        self.gamma = configReader.getGamma()
        self.alpha = configReader.getAlpha()
        self.overlapPx = overlapPx

    def createMask(self, side, ramp, partHeight, partWidth):
        # gamma compensation
        fade = ramp ** (1.0 / self.gamma)

        # alpha: 1.0 fades all the way, lower values stop the fade earlier
        fade = 1.0 - self.alpha * (1.0 - fade)

        # everything is fully visible except the overlapping edge
        mask = np.ones((partHeight, partWidth), dtype=np.float32)
        if side == "left":
            mask[:, -self.overlapPx:] = fade
        else:
            mask[:, :self.overlapPx] = fade
        return mask
