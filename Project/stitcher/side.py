"""!
@file side.py
@brief Which projector a frame belongs to.
"""
from enum import Enum


class Side(Enum):
    """!
    @brief Position of a projector in the pair.
    """
    ## Left projector: shows the left part of the picture.
    LEFT = "left"
    ## Right projector: shows the right part of the picture.
    RIGHT = "right"

    @classmethod
    def parse(cls, text):
        """!
        @brief Turn text such as "left" or "RIGHT" into a Side.

        @param[in] text Side name, not case sensitive.
        @return The matching Side.
        @exception ValueError If the text is not left or right.
        """
        if isinstance(text, Side):
            return text
        if isinstance(text, str):
            try:
                return cls(text.strip().lower())
            except ValueError:
                pass
        raise ValueError(f"side must be 'left' or 'right', got {text!r}")
