"""!
@file display.py
@brief Full-screen window on a chosen screen, cheap enough to update every video frame.
"""
import cv2

## Key codes that close the windows: Esc and q.
QUIT_KEYS = (27, ord("q"))


class ProjectorWindow:
    """!
    @brief One OpenCV window, placed on a screen once and then only redrawn.

    The window is created, moved and made full-screen on the first show(); later calls
    only call imshow(), so a video does not move or flicker the window every frame.
    """

    def __init__(self, name, position=None, fullscreen=True):
        """!
        @param[in] name       Window title (also its identity in OpenCV).
        @param[in] position   (x, y) top-left of the target screen on the desktop [pt],
                              or None to let the system place it.
        @param[in] fullscreen True to fill the screen.
        """
        self.name = name
        self.position = position
        self.fullscreen = fullscreen
        self._open = False

    def show(self, frame):
        """!
        @brief Draw a frame; the first call also opens and places the window.

        @param[in] frame Picture to show (uint8).
        """
        if not self._open:
            cv2.namedWindow(self.name, cv2.WINDOW_NORMAL)
            if self.position is not None:
                # Move before going full-screen: macOS makes the window full-screen on
                # the screen it is currently on.
                cv2.moveWindow(self.name, int(self.position[0]), int(self.position[1]))
            cv2.imshow(self.name, frame)
            cv2.waitKey(1)
            if self.fullscreen:
                cv2.setWindowProperty(self.name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
            self._open = True
        cv2.imshow(self.name, frame)

    def toggle_fullscreen(self):
        """!
        @brief Switch between full-screen and a normal window.
        """
        if not self._open:
            return
        self.fullscreen = not self.fullscreen
        mode = cv2.WINDOW_FULLSCREEN if self.fullscreen else cv2.WINDOW_NORMAL
        cv2.setWindowProperty(self.name, cv2.WND_PROP_FULLSCREEN, mode)

    def close(self):
        """!
        @brief Close the window. Safe to call twice.
        """
        if self._open:
            cv2.destroyWindow(self.name)
            self._open = False


def poll_key(delay_ms=1):
    """!
    @brief Wait up to delay_ms for a key in any OpenCV window.

    @param[in] delay_ms Wait time [ms], at least 1.
    @return Key code (low 8 bits) or -1 for none.
    """
    key = cv2.waitKey(max(1, int(delay_ms)))
    return -1 if key == -1 else key & 0xFF


def is_quit(key):
    """!
    @brief True for q or Esc.
    """
    return key in QUIT_KEYS
