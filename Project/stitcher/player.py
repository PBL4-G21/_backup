"""!
@file player.py
@brief Plays a video on one or more outputs, started by a key, a shared time or the leader.

Every loop:
  1. (follower) pull the playback clock to the leader's position if it drifted;
  2. frame index = position * fps (loops at the end);
  3. if the index changed: read, render and show that frame;
  4. (leader) send the position;
  5. handle keys.
"""
import time

from stitcher.display import is_quit, poll_key

## Keys that start playback when there is no shared start: Space and Enter.
START_KEYS = (ord(" "), 13, 10)


class Output:
    """!
    @brief One window and the function that makes its picture from a video frame.
    """

    def __init__(self, window, render, pattern_render=None):
        """!
        @param[in] window         Object with show(frame).
        @param[in] render         render(frame) -> picture for this window.
        @param[in] pattern_render pattern_render(name) -> test pattern picture, or None.
        """
        self.window = window
        self.render = render
        self.pattern_render = pattern_render


class VideoPlayer:
    """!
    @brief The playback loop. Clock, windows, keys and sync are passed in, so tests can
           run it with fakes.
    """

    def __init__(self, source, outputs, clock, controls=None, leader=None, follower=None,
                 max_seconds=None, key_poll=poll_key, log=print, sync_tolerance_frames=1.5):
        """!
        @param[in] source      VideoSource (fps, frame_count, index_at(), frame_at()).
        @param[in] outputs     List of Output.
        @param[in] clock       PlaybackClock. If its origin is already set (shared start
                               time), no key is needed.
        @param[in] controls    Controls for the live keys, or None.
        @param[in] leader      SyncLeader to send the position to, or None.
        @param[in] follower    SyncFollower to follow, or None.
        @param[in] max_seconds Stop after this many seconds (unattended runs), or None.
        @param[in] key_poll    key_poll(ms) -> key code or -1.
        @param[in] log         Function for status messages.
        @param[in] sync_tolerance_frames Follower corrects when it is off by more than this.
        """
        self.source = source
        self.outputs = outputs
        self.clock = clock
        self.controls = controls
        self.leader = leader
        self.follower = follower
        self.max_seconds = max_seconds
        self.key_poll = key_poll
        self.log = log
        self.tolerance = sync_tolerance_frames / source.fps
        ## Frames shown, frames skipped, sync corrections (printed at the end).
        self.stats = {"shown": 0, "skipped": 0, "corrections": 0}
        self._last_index = None
        self._frame = None
        self._deadline = None

    # ----- helpers -----

    def _draw(self, frame):
        pattern = self.controls.pattern if self.controls else None
        for out in self.outputs:
            if pattern and out.pattern_render:
                out.window.show(out.pattern_render(pattern))
            else:
                out.window.show(out.render(frame))

    def _timed_out(self):
        return self._deadline is not None and time.monotonic() >= self._deadline

    def _keys(self, delay_ms):
        """!
        @return "quit", "start" or None.
        """
        key = self.key_poll(delay_ms)
        if key == -1:
            return None
        if is_quit(key):
            return "quit"
        if key in START_KEYS:
            return "start"
        if self.controls:
            message = self.controls.handle(key)
            if message:
                self.log(message)
                self._draw(self._frame)
        return None

    def _live(self):
        return self.controls.snapshot() if self.controls else None

    def _follow(self):
        """!
        @brief Apply the leader's state and live settings. @return the leader's state or None.
        """
        live = self.follower.new_live_settings()
        if live is not None and self.controls and self.controls.apply(live):
            self.log("sync: " + self.controls.status())
            self._draw(self._frame)
        state, pos = self.follower.leader_state()
        if state == "playing":
            if self.clock.origin is None:
                self.clock.set_position(pos)
                self.log(f"sync: leader is playing, joining at {pos:.2f} s")
            elif abs(self.clock.position() - pos) > self.tolerance:
                self.clock.set_position(pos)
                self.stats["corrections"] += 1
        return state

    # ----- main loop -----

    def run(self):
        """!
        @brief Wait for the start, then play until q/Esc, the leader stops, or max_seconds.

        @return Reason the loop ended: "quit", "leader stopped" or "time limit".
        """
        if self.max_seconds is not None:
            self._deadline = time.monotonic() + self.max_seconds
        self._frame = self.source.frame_at(0)
        self._draw(self._frame)
        try:
            reason = self._wait_for_start()
            if reason is None:
                reason = self._play()
            return reason
        finally:
            if self.leader:
                self.leader.close(self.clock.position())

    def _wait_for_start(self):
        """!
        @return None when playback starts, else the reason to stop.
        """
        if self.follower:
            self.log("waiting for the leader Mac...")
        elif self.clock.origin is None:
            self.log("press Space or Enter to start the video")
        else:
            wait = self.clock.origin - self.clock.clock()
            if wait > 0:
                self.log(f"starting in {wait:.1f} s")
        while True:
            if self.follower and self._follow() == "playing":
                return None
            if not self.follower and self.clock.started:
                return None
            if self.leader:
                self.leader.send("waiting", 0.0, live=self._live())
            action = self._keys(10)
            if action == "quit":
                return "quit"
            if action == "start" and not self.follower:
                self.clock.start_now()
            if self._timed_out():
                return "time limit"

    def _play(self):
        fps = self.source.fps
        hold_limit = max(2, int(fps * 0.5))
        while True:
            if self.follower:
                state = self._follow()
                if state == "stopped":
                    self.log("sync: leader stopped")
                    return "leader stopped"
            position = self.clock.position()
            index = self.source.index_at(position)
            if index != self._last_index:
                last = self._last_index
                # A small step back (the follower was ahead) is waited out on the current
                # frame instead of seeking back, which is slow and looks like a stutter.
                if last is not None and 0 < last - index <= hold_limit:
                    pass
                else:
                    if last is not None and index > last + 1:
                        self.stats["skipped"] += index - last - 1
                    self._frame = self.source.frame_at(index)
                    self._draw(self._frame)
                    self._last_index = index
                    self.stats["shown"] += 1
            if self.leader:
                # Read the clock again: rendering took time since `position` was read, and
                # an old value would make the follower lock on behind the leader.
                self.leader.send("playing", self.clock.position(), live=self._live())
            # Sleep until about when the next frame is due.
            next_due = (int(position * fps) + 1) / fps
            delay_ms = max(1, int((next_due - self.clock.position()) * 1000))
            if self._keys(min(delay_ms, 20)) == "quit":
                return "quit"
            if self._timed_out():
                return "time limit"
