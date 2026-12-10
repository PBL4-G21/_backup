"""!
@file image_source.py
@brief Reads the picture to show.

@todo Video support: add a VideoSource with the same read() interface.
"""
import os

import cv2


class ImageSource:
    """!
    @brief A picture file on disk.
    """

    def __init__(self, path):
        """!
        @param[in] path Path of a picture OpenCV can read (.jpg, .png, ...).
        """
        self.path = path

    def read(self):
        """!
        @brief Load the picture in BGR colour.

        @return Array H x W x 3, uint8.
        @exception FileNotFoundError If the file does not exist.
        @exception ValueError If OpenCV cannot read it.
        """
        if not os.path.isfile(self.path):
            raise FileNotFoundError(f"picture not found: {self.path}")
        image = cv2.imread(self.path, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"cannot read picture (corrupt or unsupported format): {self.path}")
        return image
