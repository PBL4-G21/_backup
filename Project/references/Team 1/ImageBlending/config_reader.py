import json
import os


class ConfigReader:
    """The big getter class. Every other class gets its settings from here.
    Reads config.json if it exists, otherwise uses the defaults below."""

    def __init__(self, config_path="config.json"):
        # settings from the class diagram
        self.p_width = 1920       # projector resolution in pixels
        self.p_height = 1080
        self.p_distance = 100     # distance between the two pictures' left edges (cm)
        self.p_overlap = 0        # set this to force an overlap in pixels (0 = calculate it)
        self.p_length = 300       # width of one projector's picture on the wall (cm)
        self.gamma = 1.0          # projector gamma compensation (1.0 = none)

        # extra settings
        self.image_name = "test_picture.jpg"
        self.side = "both"            # "left", "right" or "both"
        self.alpha = 1.0              # how strongly the edge fades (1.0 = fully to black)
        self.curve_shape = "linear"   # "linear", "smoothstep", "cosine" or "ease"
        self.curve_strength = 2.0     # only used by "ease": 1 = linear, bigger = steeper in the middle

        # replace the defaults with whatever is in the file
        if os.path.exists(config_path):
            with open(config_path) as config_file:
                settings = json.load(config_file)
            for name, value in settings.items():
                setattr(self, name, value)

    # --- from the class diagram ---
    def getProjectedImageWidth(self):
        # total width of both pictures together on the wall
        return self.p_distance + self.p_length

    def getDistanceBetweenProjector(self):
        return self.p_distance

    def getImageWidth(self):
        return self.p_width

    def getImageHeight(self):
        return self.p_height

    def getImageName(self):
        return self.image_name

    def getSide(self):
        return self.side

    def getGamma(self):
        return self.gamma

    def getProjectionLength(self):
        return self.p_length

    def getProjectionWidth(self):
        return self.p_width

    def getProjectionHeight(self):
        return self.p_height

    # --- extra getters for the added settings ---
    def getOverlap(self):
        return self.p_overlap

    def getAlpha(self):
        return self.alpha

    def getCurveShape(self):
        return self.curve_shape

    def getCurveStrength(self):
        return self.curve_strength
