import cv2


class ImageReadWrite:
    """Loads the picture from disk."""

    def __init__(self, configReader):
        self.img_filename = configReader.getImageName()
        self.image = None

    def getImage(self):
        self.image = cv2.imread(self.img_filename)
        if self.image is None:
            print("can't load " + self.img_filename)
            exit()
        return self.image
