"""!
@file clock.py
@brief Playback position from a clock, and parsing of a shared start time.

The frame to show is always worked out from the clock (position * fps), never by
counting frames. A slow computer therefore skips frames instead of falling behind.
"""
import datetime
import time


class PlaybackClock:
    """!
    @brief Position in the video [s] = now - origin.

    Two ways to start:
      - start_now(): a key press on this computer;
      - start_at(epoch): a shared wall-clock time, the same on both Macs.
    The sync follower moves the origin with set_position() to match the leader.
    """

    def __init__(self, clock=None):
        """!
        @param[in] clock Function giving seconds; default time.time (wall clock, needed so
                         a shared start time means the same moment on both Macs).
        """
        self.clock = clock or time.time
        ## Clock reading at position 0, or None before the start.
        self.origin = None

    @property
    def started(self):
        """!
        @brief True once a start was set and its time has come.
        """
        return self.origin is not None and self.clock() >= self.origin

    def start_now(self):
        """!
        @brief Start playing from position 0 now.
        """
        self.origin = self.clock()

    def start_at(self, epoch):
        """!
        @brief Start at a shared time (seconds since 1970, like time.time()).

        If the time has already passed the position is already > 0, so a computer that
        starts late joins at the right frame.
        """
        self.origin = float(epoch)

    def position(self):
        """!
        @brief Seconds since the start (0 before it).
        """
        if self.origin is None:
            return 0.0
        return max(0.0, self.clock() - self.origin)

    def set_position(self, position):
        """!
        @brief Jump so that position() returns this value now.
        """
        self.origin = self.clock() - float(position)


## Accepted forms of a typed start time.
START_TIME_FORMATS = ("%H:%M:%S", "%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M")


def parse_start_time(text, now=None):
    """!
    @brief Turn "14:30:05" (today, local time) or "2027-01-07 14:30:05" into seconds since 1970.

    @param[in] text Start time typed by a person.
    @param[in] now  Current local datetime (tests only).
    @return Seconds since 1970 (same scale as time.time()).
    @exception ValueError If the text is not in an accepted form.
    """
    now = now or datetime.datetime.now()
    text = str(text).strip()
    for form in START_TIME_FORMATS:
        try:
            parsed = datetime.datetime.strptime(text, form)
        except ValueError:
            continue
        if "%Y" not in form:
            parsed = parsed.replace(year=now.year, month=now.month, day=now.day)
        return parsed.timestamp()
    raise ValueError(f"start time must look like 14:30:05 or 2027-01-07 14:30:05, got {text!r}")
