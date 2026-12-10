"""!
@file video_source.py
@brief Reads a video file frame by frame, jumping to any frame number on request.

Reading forward is cheap (grab() skips a frame without decoding the picture). Seeking
(CAP_PROP_POS_FRAMES) is slow for H.264 and is only used to go back, for example when
the video loops or the playback is pulled back a long way by the sync.
"""
import math
import os

import cv2

## File extensions treated as video (compared in lower case).
VIDEO_EXTENSIONS = (".mp4", ".m4v", ".mov", ".avi", ".mkv", ".webm")


def is_video_path(path):
    """!
    @brief True if the path has a video file extension (the file is not opened).
    """
    return isinstance(path, str) and os.path.splitext(path)[1].lower() in VIDEO_EXTENSIONS


class VideoSource:
    """!
    @brief One open video file.
    """
    ## Frame rate used if the file does not report a usable one [frames/s].
    DEFAULT_FPS = 30.0
    ## Jump forward by grab() up to this many frames; further than that, seek instead.
    MAX_GRAB_SKIP = 90

    def __init__(self, path):
        """!
        @brief Open the file and read its frame rate, frame count and size.

        @param[in] path Video file.
        @exception FileNotFoundError If the file does not exist.
        @exception ValueError If OpenCV cannot open it or cannot tell its length.
        """
        if not os.path.isfile(path):
            raise FileNotFoundError(f"video not found: {path}")
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            cap.release()
            raise ValueError(f"cannot open video (re-encode it as H.264 .mp4): {path}")
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if count <= 0:
            cap.release()
            raise ValueError(f"cannot tell how many frames the video has: {path}")
        fps = cap.get(cv2.CAP_PROP_FPS)
        self.path = path
        self.fps = float(fps) if fps and math.isfinite(fps) and fps > 0 else self.DEFAULT_FPS
        self.frame_count = count
        self.size = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
        self._cap = cap
        self._next = 0          # index of the frame the next read() returns
        self._last_index = None
        self._last_frame = None

    @property
    def duration(self):
        """!
        @brief Length of one loop [s].
        """
        return self.frame_count / self.fps

    def index_at(self, position):
        """!
        @brief Frame number to show at a playback position; loops at the end.

        @param[in] position Seconds since the start of playback (may be > duration).
        @return Frame index 0..frame_count-1.
        """
        return int(math.floor(max(0.0, position) * self.fps + 1e-6)) % self.frame_count

    def frame_at(self, index):
        """!
        @brief The picture of one frame.

        @param[in] index Frame number 0..frame_count-1.
        @return BGR uint8 array.
        @exception ValueError If the video is closed, the index is outside the video, or the
                   frame cannot be read.
        """
        if self._cap is None:
            raise ValueError("video is closed")
        index = int(index)
        if not 0 <= index < self.frame_count:
            raise ValueError(f"frame {index} is outside 0..{self.frame_count - 1}")
        if index == self._last_index:
            return self._last_frame
        if index < self._next or index - self._next > self.MAX_GRAB_SKIP:
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, index)
            self._next = index
        while self._next < index:
            if not self._cap.grab():
                raise ValueError(f"cannot skip to frame {index} of {self.path}")
            self._next += 1
        ok, frame = self._cap.read()
        if not ok or frame is None:
            # Some files report one or two frames more than they really have.
            if self._last_frame is not None:
                return self._last_frame
            raise ValueError(f"cannot read frame {index} of {self.path}")
        self._next = index + 1
        self._last_index, self._last_frame = index, frame
        return frame

    def close(self):
        """!
        @brief Release the file. Safe to call twice.
        """
        if self._cap is not None:
            self._cap.release()
            self._cap = None
