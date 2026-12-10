"""!
@file screens.py
@brief Finds the connected screens so each projector window opens on the right one.

On macOS the screens are read from CoreGraphics through ctypes (no extra package needed).
Bounds are in desktop points with the origin at the top-left of the main screen, which is
the same coordinate system cv2.moveWindow() uses.

@attention The Mac must use "Extend" (not "Mirror") for the projector, otherwise there is
           only one screen to put the window on.
"""
import ctypes
import ctypes.util
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Screen:
    """!
    @brief One connected screen.
    """
    ## Top-left corner on the desktop [pt].
    x: int
    y: int
    ## Size [pt].
    width: int
    height: int
    ## True for the screen with the menu bar.
    is_main: bool


class _CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class _CGSize(ctypes.Structure):
    _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]


class _CGRect(ctypes.Structure):
    _fields_ = [("origin", _CGPoint), ("size", _CGSize)]


def list_screens():
    """!
    @brief All active screens, main screen first, then from left to right.

    @return List of Screen; empty if the screens cannot be read (not macOS, or an error).
    """
    if sys.platform != "darwin":
        return []
    try:
        cg = ctypes.CDLL(ctypes.util.find_library("CoreGraphics")
                         or "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cg.CGMainDisplayID.restype = ctypes.c_uint32
        cg.CGGetActiveDisplayList.restype = ctypes.c_int32
        cg.CGGetActiveDisplayList.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32),
                                              ctypes.POINTER(ctypes.c_uint32)]
        cg.CGDisplayBounds.restype = _CGRect
        cg.CGDisplayBounds.argtypes = [ctypes.c_uint32]

        ids = (ctypes.c_uint32 * 16)()
        count = ctypes.c_uint32(0)
        if cg.CGGetActiveDisplayList(16, ids, ctypes.byref(count)) != 0:
            return []
        main_id = cg.CGMainDisplayID()
        screens = []
        for i in range(count.value):
            r = cg.CGDisplayBounds(ids[i])
            screens.append(Screen(int(r.origin.x), int(r.origin.y), int(r.size.width),
                                  int(r.size.height), ids[i] == main_id))
    except (OSError, AttributeError):
        return []
    return sorted(screens, key=lambda s: (not s.is_main, s.x))


def projector_screens(screens=None):
    """!
    @brief The screens to use for projectors: the external ones, left to right.

    @param[in] screens Result of list_screens(); read now if None.
    @return List of Screen (may be empty when only the built-in screen is connected).
    """
    screens = list_screens() if screens is None else screens
    return sorted((s for s in screens if not s.is_main), key=lambda s: s.x)
