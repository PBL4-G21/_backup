"""!
@file test_image_tools.py
@brief Tests for the single-warp render, keystone masks, live controls, keystone editor,
       settings file updates, screens, patterns and the command line.
"""
import json

import cv2
import numpy as np
import pytest

import main as main_module
from stitcher.controls import Controls
from stitcher.keystone_editor import KeystoneEditor
from stitcher.patterns import PATTERNS, make_pattern
from stitcher.pipeline import Pipeline
from stitcher.screens import Screen, projector_screens
from stitcher.settings import Settings
from stitcher.settings_file import update_settings
from stitcher.side import Side


@pytest.fixture
def settings_path(tmp_path):
    rng = np.random.default_rng(1)
    img = rng.integers(0, 255, (900, 2000, 3), dtype=np.uint8)
    img = cv2.GaussianBlur(img, (0, 0), 3)
    cv2.imwrite(str(tmp_path / "src.png"), img)
    data = {"projector_resolution": [640, 400], "image_width_cm": 100.0,
            "projector_spacing_cm": 80.0, "source_path": "src.png",
            "keystone": {"left": None, "right": None}}
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(data))
    return path


@pytest.mark.parametrize("mode", ["cover", "contain"])
@pytest.mark.parametrize("side", list(Side))
def test_single_warp_matches_resize_then_crop(settings_path, mode, side):
    s = Settings.load(settings_path)
    s.scale_mode = mode
    p = Pipeline(s)
    src = cv2.imread(s.source_path)
    old = p.geometry.crop(p.geometry.fit_to_canvas(src, mode), side)
    new = p.render(src, side, blend=False, keystone=False)
    assert new.shape == old.shape
    diff = np.abs(old.astype(int) - new.astype(int))
    assert diff.mean() < 2.0


def test_render_large_source_is_preshrunk(settings_path):
    p = Pipeline(Settings.load(settings_path))
    big = np.full((4000, 8000, 3), 77, np.uint8)
    out = p.render(big, Side.LEFT, blend=False)
    assert out.shape == (400, 640, 3) and abs(int(out[200, 300, 0]) - 77) <= 1


def test_keystone_mask_moves_with_picture(settings_path):
    s = Settings.load(settings_path)
    s.keystone["left"] = [[40, 0], [600, 20], [640, 400], [0, 380]]
    p = Pipeline(s)
    white = np.full((400, 1120, 3), 255, np.uint8)  # canvas size: 2*640 - 160
    out = p.render(white, Side.LEFT)
    assert out[5, 5].max() == 0                      # outside the quad: black
    # Overlap fades to almost black on the right edge of the warped picture.
    row = out[200]
    lit = np.nonzero(row[:, 0] > 0)[0]
    assert row[lit[-1], 0] < 60 and row[200, 0] > 250


def test_fingerprint_changes_with_shared_settings_only(settings_path):
    s = Settings.load(settings_path)
    base = Pipeline(s).fingerprint()
    s.side = Side.RIGHT
    s.keystone["left"] = [[1, 1], [600, 0], [640, 400], [0, 400]]
    assert Pipeline(s).fingerprint() == base
    s.projector_spacing_cm = 81.0
    assert Pipeline(s).fingerprint() != base


def test_controls_change_pipeline(settings_path):
    p = Pipeline(Settings.load(settings_path))
    c = Controls(p)
    gamma = p.gamma
    assert c.handle(ord("b")) and not p.blend_enabled
    c.handle(ord("h"))
    assert p.gamma == pytest.approx(gamma + 0.1)
    c.handle(ord("c"))
    assert p.curve == "linear"
    seen = [c.handle(ord("t")) and c.pattern for _ in range(len(PATTERNS) + 1)]
    assert seen[:3] == list(PATTERNS) and seen[3] is None
    assert c.handle(ord("x")) is None and c.handle(-1) is None


def test_patterns():
    for name in PATTERNS:
        assert make_pattern(name, (300, 100), 120, 180).shape == (100, 300, 3)
    with pytest.raises(ValueError):
        make_pattern("nope", (10, 10))


def test_keystone_editor():
    e = KeystoneEditor((640, 400))
    assert e.to_list() is None
    e.select(e.nearest(630, 10))
    assert e.selected == 1
    e.move(-20, 5)
    assert e.to_list()[1] == [620.0, 5.0]
    e.move(1000, -1000)                    # clamped to the frame = back to full frame
    assert list(e.corners[1]) == [640.0, 0.0] and e.to_list() is None
    e.reset()
    assert e.is_identity()


def test_update_settings_keeps_other_values(settings_path):
    update_settings(settings_path, {("keystone", "left"): [[1, 2], [3, 4], [5, 6], [7, 8]],
                                    "projector_gamma": 2.0})
    data = json.loads(settings_path.read_text())
    assert data["keystone"]["left"][0] == [1, 2] and data["keystone"]["right"] is None
    assert data["projector_gamma"] == 2.0 and data["image_width_cm"] == 100.0
    assert (settings_path.parent / "settings.json.bak").exists()


def test_projector_screens_picks_external_left_to_right():
    screens = [Screen(0, 0, 1470, 956, True), Screen(3390, 0, 1280, 800, False),
               Screen(1470, 0, 1280, 800, False)]
    assert [s.x for s in projector_screens(screens)] == [1470, 3390]
    assert projector_screens([Screen(0, 0, 10, 10, True)]) == []


def test_cli_save_writes_frames(settings_path, tmp_path, capsys):
    out = tmp_path / "out"
    assert main_module.main([str(settings_path), "--save", str(out)]) == 0
    for name in ("left", "right", "wall"):
        assert cv2.imread(str(out / f"{name}.png")) is not None
    assert "fingerprint" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [
    ["--leader", "1.2.3.4", "--follower"],
    ["--follower", "--start-in", "5"],
    ["--start-at", "25:99"],
])
def test_cli_rejects_bad_option_combinations(settings_path, argv):
    with pytest.raises(SystemExit) as e:
        main_module.main([str(settings_path)] + argv)
    assert e.value.code == 2


def test_cli_bad_settings_exit_code(settings_path):
    data = json.loads(settings_path.read_text())
    data["projector_spacing_cm"] = 500
    settings_path.write_text(json.dumps(data))
    assert main_module.main([str(settings_path), "--save", "x"]) == 2
    assert main_module.main(["missing.json"]) == 1


class _FakeWindow:
    opened = []

    def __init__(self, name, position=None, fullscreen=True):
        self.name, self.position, self.frames = name, position, []
        _FakeWindow.opened.append(self)

    def show(self, frame):
        self.frames.append(frame.shape)

    def toggle_fullscreen(self):
        pass

    def close(self):
        pass


def test_cli_image_both_sides_opens_two_windows(settings_path, monkeypatch):
    """Regression: --side both used to crash after the windows were created."""
    _FakeWindow.opened = []
    keys = iter([ord("t"), ord("b"), -1, ord("q")])
    monkeypatch.setattr(main_module, "ProjectorWindow", _FakeWindow)
    monkeypatch.setattr(main_module, "poll_key", lambda ms: next(keys, ord("q")))
    monkeypatch.setattr(main_module, "projector_screens", lambda: [])
    assert main_module.main([str(settings_path), "--side", "both"]) == 0
    names = sorted(w.name for w in _FakeWindow.opened)
    assert names == ["left projector", "right projector"]
    assert all(len(w.frames) == 3 and w.frames[0] == (400, 640, 3) for w in _FakeWindow.opened)


def test_wall_tables_match_exact_formula(settings_path):
    p = Pipeline(Settings.load(settings_path))
    src = cv2.imread(p.settings.source_path)
    left = p.render(src, Side.LEFT, keystone=False)
    right = p.render(src, Side.RIGHT, keystone=False)
    wall = p.simulate_wall(left, right)
    g = p.settings.projector_gamma
    r = p.geometry.region(Side.RIGHT)
    exact = (left[:, r.x_start:] / 255.0) ** g + (right[:, :p.geometry.overlap_px] / 255.0) ** g
    exact = np.rint(np.clip(exact, 0, 1) ** (1 / g) * 255)
    assert np.abs(wall[:, r.x_start:640].astype(int) - exact).max() <= 1


def test_fingerprint_uses_content_not_file_bytes(settings_path):
    p = Pipeline(Settings.load(settings_path))
    video = ("video", 2560, 800, 300, 30.0)
    assert p.fingerprint(video) == p.fingerprint(video)
    assert p.fingerprint(video) != p.fingerprint(("video", 2560, 800, 299, 30.0))


def test_prerendered_does_not_need_the_original_video(settings_path):
    data = json.loads(settings_path.read_text())
    data["source_path"] = "not_copied.mp4"
    settings_path.write_text(json.dumps(data))
    from stitcher.settings import SettingsError
    with pytest.raises(SettingsError):
        Settings.load(settings_path)
    assert Settings.load(settings_path, check_source=False).source_path.endswith("not_copied.mp4")


def test_cli_port_in_use_is_a_clear_error(settings_path, tmp_path, capsys):
    import socket
    from tools.make_test_video import make_test_video
    video = tmp_path / "v.mp4"
    make_test_video(str(video), seconds=0.5, fps=10, size=(160, 80))
    data = json.loads(settings_path.read_text())
    data["source_path"] = "v.mp4"
    settings_path.write_text(json.dumps(data))
    busy = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    busy.bind(("", 0))
    try:
        code = main_module.main([str(settings_path), "--follower", "--port",
                                 str(busy.getsockname()[1]), "--windowed"])
    finally:
        busy.close()
    assert code == 1
    assert "another copy of the program" in capsys.readouterr().err
