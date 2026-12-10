"""!
@file test_video.py
@brief Tests for video reading, the playback clock, the player loop and the UDP sync.
"""
import datetime
import json
import math
import threading
import time

import numpy as np
import pytest

from stitcher.clock import PlaybackClock, parse_start_time
from stitcher.player import Output, VideoPlayer
from stitcher.sync import SyncFollower, SyncLeader
from stitcher.video_source import VideoSource, is_video_path
from tools.make_test_video import make_test_video


# ---------- fakes ----------

class FakeSource:
    """Video of `count` frames whose pixel value is the frame number (mod 256)."""

    def __init__(self, fps=30.0, count=300):
        self.fps, self.frame_count = fps, count
        self.reads = []

    def index_at(self, position):
        return int(math.floor(max(0.0, position) * self.fps + 1e-6)) % self.frame_count

    def frame_at(self, index):
        self.reads.append(index)
        return np.full((4, 4, 3), index % 256, np.uint8)


class FakeWindow:
    def __init__(self):
        self.shown = []

    def show(self, frame):
        self.shown.append(int(frame[0, 0, 0]))


class FakeTime:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def sleeping_keys(script=None):
    """key_poll that really waits, and returns scripted keys by call number."""
    calls = {"n": 0}

    def poll(ms):
        calls["n"] += 1
        time.sleep(ms / 1000.0)
        return (script or {}).get(calls["n"], -1)
    return poll


def silent(*_args):
    pass


# ---------- video source ----------

@pytest.fixture(scope="module")
def small_video(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("video") / "t.mp4")
    make_test_video(path, seconds=2.0, fps=20.0, size=(320, 100))
    return path


def test_is_video_path():
    assert is_video_path("a/b.MP4") and is_video_path("x.mov")
    assert not is_video_path("x.png") and not is_video_path(None)


def test_video_source_reads_frames_in_any_order(small_video):
    v = VideoSource(small_video)
    try:
        assert v.fps == 20.0 and v.frame_count == 40 and v.size == (320, 100)
        assert v.duration == pytest.approx(2.0)
        a = v.frame_at(5)
        assert v.frame_at(5) is a                       # same frame is not read again
        later = v.frame_at(30)                          # forward skip with grab()
        back = v.frame_at(5)                            # backward seek
        assert later.shape == (100, 320, 3)
        assert np.abs(back.astype(int) - a.astype(int)).mean() < 2
        with pytest.raises(ValueError):
            v.frame_at(40)
    finally:
        v.close()
        v.close()


def test_index_loops(small_video):
    v = VideoSource(small_video)
    assert v.index_at(0) == 0
    assert v.index_at(0.5) == 10
    assert v.index_at(2.0) == 0          # one loop later
    assert v.index_at(2.55) == 11
    v.close()


def test_missing_video():
    with pytest.raises(FileNotFoundError):
        VideoSource("nope.mp4")


# ---------- clock ----------

def test_clock_start_and_set_position():
    t = FakeTime()
    c = PlaybackClock(t)
    assert not c.started and c.position() == 0.0
    c.start_at(1005.0)
    assert not c.started
    t.t = 1007.5
    assert c.started and c.position() == pytest.approx(2.5)
    c.set_position(10.0)
    assert c.position() == pytest.approx(10.0)


def test_parse_start_time():
    now = datetime.datetime(2027, 1, 7, 9, 0, 0)
    expected = datetime.datetime(2027, 1, 7, 14, 30, 5).timestamp()
    assert parse_start_time("14:30:05", now) == expected
    assert parse_start_time(" 2027-01-07 14:30:05 ", now) == expected
    for bad in ("25:00", "soon", ""):
        with pytest.raises(ValueError):
            parse_start_time(bad, now)


# ---------- player ----------

def test_player_waits_for_space_then_plays_from_zero():
    src, win = FakeSource(), FakeWindow()
    clock = PlaybackClock(time.monotonic)
    keys = sleeping_keys({5: ord(" ")})
    player = VideoPlayer(src, [Output(win, lambda f: f)], clock, max_seconds=0.6,
                         key_poll=keys, log=silent)
    assert player.run() == "time limit"
    assert win.shown[0] == 0
    assert player.stats["shown"] >= 5
    assert win.shown == sorted(win.shown)       # only forward


def test_player_quit_key_while_waiting():
    player = VideoPlayer(FakeSource(), [Output(FakeWindow(), lambda f: f)],
                         PlaybackClock(time.monotonic), key_poll=sleeping_keys({2: ord("q")}),
                         log=silent)
    assert player.run() == "quit"


def test_player_late_start_joins_at_right_frame():
    """A Mac started 4 s after the shared start time shows frame ~120, not 0."""
    src, win = FakeSource(), FakeWindow()
    clock = PlaybackClock(time.time)
    clock.start_at(time.time() - 4.0)
    player = VideoPlayer(src, [Output(win, lambda f: f)], clock, max_seconds=0.2,
                         key_poll=sleeping_keys(), log=silent)
    player.run()
    assert 118 <= win.shown[1] <= 128


def test_player_holds_frame_instead_of_small_step_back():
    src = FakeSource()
    clock = PlaybackClock(time.monotonic)
    clock.start_now()
    player = VideoPlayer(src, [Output(FakeWindow(), lambda f: f)], clock, max_seconds=0.15,
                         key_poll=sleeping_keys(), log=silent)
    player._last_index = 20       # pretend we were ahead
    clock.set_position(18 / 30)   # leader pulls us back 2 frames
    player._deadline = time.monotonic() + 0.03
    player._play()
    assert 19 not in src.reads and 18 not in src.reads


# ---------- UDP sync (real sockets on this computer) ----------

def free_port():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_leader_follower_messages():
    port = free_port()
    logs = []
    follower = SyncFollower(port, "abc", log=logs.append, host="127.0.0.1")
    leader = SyncLeader("127.0.0.1", port, "abc", log=logs.append)
    try:
        assert follower.leader_state() == (None, None)
        leader.send("playing", 5.0, force=True)
        deadline = time.monotonic() + 2
        while follower.leader_state()[0] is None and time.monotonic() < deadline:
            time.sleep(0.01)
        state, pos = follower.leader_state()
        assert state == "playing" and 5.0 <= pos < 5.5
        time.sleep(0.05)
        leader.send("playing", 5.1, force=True)   # reads the follower's answer
        assert leader.follower_fp == "abc"
        assert any("follower connected, settings match" in m for m in logs)
    finally:
        leader.close()
        follower.close()


def test_follower_warns_on_settings_mismatch():
    port = free_port()
    logs = []
    follower = SyncFollower(port, "aaa", log=logs.append, host="127.0.0.1")
    leader = SyncLeader("127.0.0.1", port, "bbb", log=silent)
    try:
        leader.send("waiting", 0.0, force=True)
        time.sleep(0.3)
        assert any("settings differ" in m for m in logs)
    finally:
        leader.close()
        follower.close()


def test_ignores_foreign_packets():
    import socket
    port = free_port()
    follower = SyncFollower(port, "x", log=silent, host="127.0.0.1")
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.sendto(b"hello", ("127.0.0.1", port))
        s.sendto(json.dumps({"app": "other", "v": 1, "role": "leader", "state": "playing",
                             "pos": 9}).encode(), ("127.0.0.1", port))
        time.sleep(0.3)
        assert follower.leader_state() == (None, None)
    finally:
        s.close()
        follower.close()


def test_two_players_stay_in_step():
    """Leader and follower players over UDP: the follower starts 1.5 s late with a wrong
    clock and must end on the same frame as the leader (within 2 frames)."""
    port = free_port()
    fps = 30.0
    follower_sync = SyncFollower(port, "fp", log=silent, host="127.0.0.1")
    leader_sync = SyncLeader("127.0.0.1", port, "fp", log=silent)
    leader_src, follower_src = FakeSource(fps), FakeSource(fps)
    leader_win, follower_win = FakeWindow(), FakeWindow()

    leader_clock = PlaybackClock(time.monotonic)
    leader_clock.start_now()
    leader = VideoPlayer(leader_src, [Output(leader_win, lambda f: f)], leader_clock,
                         leader=leader_sync, max_seconds=3.0, key_poll=sleeping_keys(), log=silent)
    result = {}
    t = threading.Thread(target=lambda: result.setdefault("leader", leader.run()))
    t.start()
    time.sleep(1.5)

    # Follower's clock is deliberately 7 s off: only the leader's position counts.
    follower_clock = PlaybackClock(lambda: time.monotonic() + 7.0)
    follower = VideoPlayer(follower_src, [Output(follower_win, lambda f: f)], follower_clock,
                           follower=follower_sync, max_seconds=1.2, key_poll=sleeping_keys(),
                           log=silent)
    end = follower.run()
    follower_last = follower_src.index_at(follower_clock.position())
    leader_now = leader_src.index_at(leader_clock.position())
    t.join()
    follower_sync.close()

    assert end == "time limit"
    assert result["leader"] == "time limit"
    assert follower_win.shown[1] >= 40           # joined mid-video, not at frame 0
    assert abs(follower_last - leader_now) <= 2


def test_follower_stops_with_leader():
    port = free_port()
    follower_sync = SyncFollower(port, "fp", log=silent, host="127.0.0.1")
    leader_sync = SyncLeader("127.0.0.1", port, "fp", log=silent)
    leader_sync.send("playing", 1.0, force=True)
    follower = VideoPlayer(FakeSource(), [Output(FakeWindow(), lambda f: f)],
                           PlaybackClock(time.monotonic), follower=follower_sync, max_seconds=3,
                           key_poll=sleeping_keys(), log=silent)
    threading.Timer(0.4, lambda: leader_sync.close(2.0)).start()
    try:
        assert follower.run() == "leader stopped"
    finally:
        follower_sync.close()


class RecordingLeader:
    """Records the position sent and the clock reading at that moment."""

    def __init__(self, clock):
        self.clock, self.sent = clock, []

    def send(self, state, position, force=False, live=None):
        if state == "playing":
            self.sent.append((position, self.clock.position()))

    def close(self, position=0.0):
        pass


def test_leader_sends_fresh_position_after_slow_render():
    """Regression: the leader used to send the position read before rendering, so the
    follower locked on behind by the render time."""
    clock = PlaybackClock(time.monotonic)
    clock.start_now()
    leader = RecordingLeader(clock)

    def slow_render(frame):
        time.sleep(0.03)
        return frame
    player = VideoPlayer(FakeSource(), [Output(FakeWindow(), slow_render)], clock, leader=leader,
                         max_seconds=0.4, key_poll=sleeping_keys(), log=silent)
    player.run()
    assert leader.sent
    assert max(now - sent for sent, now in leader.sent) < 0.01


def test_live_settings_follow_the_leader(tmp_path):
    """Keys pressed on the leader (blend off, gamma, test pattern) reach the follower."""
    from stitcher.controls import Controls
    from stitcher.pipeline import Pipeline
    from stitcher.settings import Settings
    import cv2
    cv2.imwrite(str(tmp_path / "s.png"), np.zeros((40, 80, 3), np.uint8))
    (tmp_path / "s.json").write_text(json.dumps({
        "projector_resolution": [64, 40], "image_width_cm": 100, "projector_spacing_cm": 80,
        "source_path": "s.png"}))
    leader_controls = Controls(Pipeline(Settings.load(tmp_path / "s.json")))
    follower_controls = Controls(Pipeline(Settings.load(tmp_path / "s.json")))
    for key in "bht":
        leader_controls.handle(ord(key))

    port = free_port()
    follower_sync = SyncFollower(port, "fp", log=silent, host="127.0.0.1")
    leader_sync = SyncLeader("127.0.0.1", port, "fp", log=silent)
    try:
        leader_sync.send("playing", 1.0, force=True, live=leader_controls.snapshot())
        time.sleep(0.3)
        follower = VideoPlayer(FakeSource(), [Output(FakeWindow(), lambda f: f)],
                               PlaybackClock(time.monotonic), controls=follower_controls,
                               follower=follower_sync, log=silent)
        follower._frame = np.zeros((4, 4, 3), np.uint8)
        follower._follow()
        assert follower_controls.snapshot() == leader_controls.snapshot()
        p = follower_controls.pipeline
        assert not p.blend_enabled and p.gamma == pytest.approx(2.3)
        assert follower_controls.pattern == "grid"
        # Unchanged settings are not applied again, so the follower's own key stays.
        follower_controls.handle(ord("b"))
        follower._follow()
        assert p.blend_enabled
    finally:
        leader_sync.close()
        follower_sync.close()
