class CropImage:
    """Cuts the picture into the left and right parts."""

    def __init__(self, configReader, image, overlapWidth):
        self.__configReader = configReader
        self.image = image
        self.overlapWidth = overlapWidth
        self.img_left = None
        self.img_right = None

    def crop(self):
        side = self.__configReader.getSide()
        middle = self.image.shape[1] // 2

        # only cut out the parts we are going to show
        if side in ("left", "both"):
            self.img_left = self.image[:, :middle + self.overlapWidth // 2]
        if side in ("right", "both"):
            self.img_right = self.image[:, middle - self.overlapWidth // 2:]
