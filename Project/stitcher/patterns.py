"""!
@file patterns.py
@brief Test pictures drawn on the whole combined canvas, for aligning the projectors.

They go through the normal pipeline, so each projector shows its own part and the
overlap is blended exactly like real content.
"""
import cv2
import numpy as np

## Names of the patterns, in the order the live "t" key cycles through them.
PATTERNS = ("grid", "white", "gray")


def make_pattern(name, size, overlap_start=None, overlap_end=None):
    """!
    @brief Draw one test pattern.

    @param[in] name          "grid": lines every 40 px with numbered columns, for alignment;
                             "white" / "gray": flat fields, a seam shows as a band.
    @param[in] size          (width, height) of the canvas [px].
    @param[in] overlap_start First canvas column of the overlap (grid marks it), or None.
    @param[in] overlap_end   Column after the last overlap column, or None.
    @return Picture height x width x 3, uint8.
    """
    width, height = size
    if name == "white":
        return np.full((height, width, 3), 255, np.uint8)
    if name == "gray":
        return np.full((height, width, 3), 128, np.uint8)
    if name != "grid":
        raise ValueError(f"unknown pattern {name!r}")

    img = np.zeros((height, width, 3), np.uint8)
    step = 40
    img[:, ::step] = (90, 90, 90)
    img[::step, :] = (90, 90, 90)
    img[:, ::step * 5] = (255, 255, 255)
    img[::step * 5, :] = (255, 255, 255)
    for x in range(0, width, step * 5):
        cv2.putText(img, str(x), (x + 4, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1,
                    cv2.LINE_AA)
    # Diagonals: any vertical or horizontal mismatch between projectors breaks them.
    cv2.line(img, (0, 0), (width - 1, height - 1), (0, 200, 0), 2, cv2.LINE_AA)
    cv2.line(img, (0, height - 1), (width - 1, 0), (0, 200, 0), 2, cv2.LINE_AA)
    cv2.circle(img, (width // 2, height // 2), min(width, height) // 3, (255, 128, 0), 2,
               cv2.LINE_AA)
    if overlap_start is not None and overlap_end is not None:
        cv2.line(img, (overlap_start, 0), (overlap_start, height), (0, 0, 255), 2)
        cv2.line(img, (overlap_end - 1, 0), (overlap_end - 1, height), (0, 0, 255), 2)
    cv2.rectangle(img, (0, 0), (width - 1, height - 1), (0, 0, 255), 3)
    return img
