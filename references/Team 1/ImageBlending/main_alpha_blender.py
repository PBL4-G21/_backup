import cv2
import numpy as np

from config_reader import ConfigReader
from image_read_write import ImageReadWrite
from calculate_overlap import CalculateOverlap, CURVE_SHAPES
from crop_image import CropImage
from mask_creator import MaskCreator


class MainAlphaBlender:
    """Puts everything together and shows the result on the projectors."""

    def __init__(self):
        self.__configReader = ConfigReader()
        configReader = self.__configReader

        # which projector(s) are we showing?
        if configReader.getSide() == "both":
            self.sides = ["left", "right"]
        else:
            self.sides = [configReader.getSide()]

        imageReadWrite = ImageReadWrite(configReader)
        self.image = imageReadWrite.getImage()
        imageWidth = self.image.shape[1]

        # one CalculateOverlap per side, because the fade goes the opposite way on each
        self.calculateOverlaps = {}
        for side in self.sides:
            self.calculateOverlaps[side] = CalculateOverlap(configReader, side, imageWidth)
        overlapWidth = self.calculateOverlaps[self.sides[0]].overlapWidth

        self.cropImage = CropImage(configReader, self.image, overlapWidth)
        self.cropImage.crop()

        self.maskCreator = MaskCreator(configReader, overlapWidth)

        self.windowNames = []

    def makeScreen(self, side):
        screenWidth = self.__configReader.getProjectionWidth()
        screenHeight = self.__configReader.getProjectionHeight()

        if side == "left":
            part = self.cropImage.img_left
        else:
            part = self.cropImage.img_right

        # multiply each color channel by the mask
        ramp = self.calculateOverlaps[side].alphaGamma()
        mask = self.maskCreator.createMask(side, ramp, part.shape[0], part.shape[1])
        fadedPart = part.astype(np.float32)
        for channel in range(3):
            fadedPart[:, :, channel] *= mask
        fadedPart = fadedPart.astype(np.uint8)

        # scale to screen height
        newWidth = int(fadedPart.shape[1] * screenHeight / fadedPart.shape[0])
        resizedPart = cv2.resize(fadedPart, (newWidth, screenHeight))

        # if it's wider than the screen just stretch it to fit
        if newWidth > screenWidth:
            return cv2.resize(resizedPart, (screenWidth, screenHeight))

        # black background, image goes toward the middle where the projectors meet
        screen = np.zeros((screenHeight, screenWidth, 3), dtype=np.uint8)
        if side == "left":
            screen[:, screenWidth - newWidth:] = resizedPart
        else:
            screen[:, :newWidth] = resizedPart
        return screen

    def showScreens(self):
        for side in self.sides:
            cv2.imshow(side.capitalize() + " Projector", self.makeScreen(side))

    def printSettings(self):
        firstOverlap = self.calculateOverlaps[self.sides[0]]
        print("gamma=%.2f  alpha=%.2f  curve=%s" % (
            self.maskCreator.gamma, self.maskCreator.alpha, firstOverlap.curveShape))

    def handleKey(self, key):
        """Changes a setting if one of the tuning keys was pressed. Returns True to quit."""
        changed = False

        if key == ord("f"):
            for windowName in self.windowNames:
                cv2.setWindowProperty(windowName, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

        if key == ord("g"):
            self.maskCreator.gamma = max(0.1, self.maskCreator.gamma - 0.1)
            changed = True
        if key == ord("h"):
            self.maskCreator.gamma = self.maskCreator.gamma + 0.1
            changed = True

        if key == ord("a"):
            self.maskCreator.alpha = max(0.0, self.maskCreator.alpha - 0.05)
            changed = True
        if key == ord("s"):
            self.maskCreator.alpha = min(1.0, self.maskCreator.alpha + 0.05)
            changed = True

        if key == ord("c"):
            currentShape = self.calculateOverlaps[self.sides[0]].curveShape
            position = CURVE_SHAPES.index(currentShape) if currentShape in CURVE_SHAPES else 0
            nextShape = CURVE_SHAPES[(position + 1) % len(CURVE_SHAPES)]
            for calculateOverlap in self.calculateOverlaps.values():
                calculateOverlap.curveShape = nextShape
            changed = True

        if changed:
            self.showScreens()
            self.printSettings()

        return key == ord("q")

    def display(self):
        for side in self.sides:
            windowName = side.capitalize() + " Projector"
            cv2.namedWindow(windowName, cv2.WINDOW_NORMAL)
            self.windowNames.append(windowName)
        self.showScreens()

        print("drag each window to its projector, then press f for fullscreen")
        print("g / h = gamma down / up")
        print("a / s = alpha down / up")
        print("c     = next curve shape")
        print("q     = quit")
        self.printSettings()

        while True:
            key = cv2.waitKey(100)
            if self.handleKey(key):
                break

        cv2.destroyAllWindows()


if __name__ == "__main__":
    blender = MainAlphaBlender()
    blender.display()
