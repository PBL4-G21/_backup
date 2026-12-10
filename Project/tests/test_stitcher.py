"""!
@file test_stitcher.py
@brief Unit tests for geometry, blending, keystone, settings and the pipeline.
"""
import json

import numpy as np
import pytest

from stitcher.blend_mask import BlendMask
from stitcher.geometry import Geometry
from stitcher.keystone import Keystone
from stitcher.pipeline import Pipeline
from stitcher.settings import Settings, SettingsError
from stitcher.side import Side


# ---------- geometry ----------

def test_overlap_px_from_measurements():
    g = Geometry((1280, 800), 134.0, 108.0)
    # (134 - 108) / 134 * 1280 = 248.36 -> 248
    assert g.overlap_px == 248
    assert g.canvas_size == (2 * 1280 - 248, 800)


def test_regions_cover_canvas_and_share_overlap():
    g = Geometry((1280, 800), 134.0, 108.0)
    left, right = g.region(Side.LEFT), g.region(Side.RIGHT)
    assert left.x_start == 0 and left.width == 1280
    assert right.x_start + right.width == g.canvas_size[0]
    assert left.x_start + left.width - right.x_start == g.overlap_px


@pytest.mark.parametrize("w, d", [(100.0, 100.0), (100.0, 120.0), (100.0, 0.01)])
def test_bad_overlap_rejected(w, d):
    with pytest.raises(ValueError):
        Geometry((1280, 800), w, d)


@pytest.mark.parametrize("mode", ["cover", "contain"])
@pytest.mark.parametrize("src_shape", [(800, 2560, 3), (1080, 1920, 3), (300, 2000, 3)])
def test_fit_to_canvas_exact_size(mode, src_shape):
    g = Geometry((1280, 800), 134.0, 108.0)
    out = g.fit_to_canvas(np.full(src_shape, 200, np.uint8), mode)
    assert out.shape == (800, g.canvas_size[0], 3)


# ---------- blending ----------

@pytest.mark.parametrize("curve", ["linear", "smoothstep"])
@pytest.mark.parametrize("gamma", [1.0, 2.2])
def test_light_adds_up_to_one_in_overlap(curve, gamma):
    width, overlap = 1280, 248
    left = BlendMask(width, overlap, Side.LEFT, gamma, curve).weights
    right = BlendMask(width, overlap, Side.RIGHT, gamma, curve).weights
    light = left[width - overlap:] ** gamma + right[:overlap] ** gamma
    assert np.allclose(light, 1.0, atol=1e-5)


def test_mask_is_one_outside_overlap():
    m = BlendMask(100, 20, Side.LEFT).weights
    assert np.all(m[:80] == 1.0) and np.all(m[80:] < 1.0)
    m = BlendMask(100, 20, Side.RIGHT).weights
    assert np.all(m[20:] == 1.0) and np.all(m[:20] < 1.0)


def test_apply_does_not_change_input():
    frame = np.full((4, 10, 3), 255, np.uint8)
    out = BlendMask(10, 4, Side.LEFT).apply(frame)
    assert frame.min() == 255
    assert out[:, -1].max() < 255 and out[:, 0].min() == 255


# ---------- keystone ----------

def test_keystone_none_is_identity():
    frame = np.random.default_rng(0).integers(0, 255, (80, 128, 3), dtype=np.uint8)
    assert Keystone((128, 80)).apply(frame) is frame


def test_keystone_moves_corner():
    frame = np.full((80, 128, 3), 255, np.uint8)
    out = Keystone((128, 80), [[20, 0], [128, 0], [128, 80], [0, 80]]).apply(frame)
    assert out[2, 2].max() == 0       # top-left pulled in -> black there
    assert out[40, 64].min() == 255   # middle still lit


# ---------- settings + pipeline ----------

@pytest.fixture
def settings_file(tmp_path):
    import cv2
    img = np.zeros((800, 2560, 3), np.uint8)
    img[:, :, 1] = np.linspace(0, 255, 2560, dtype=np.uint8)
    cv2.imwrite(str(tmp_path / "src.png"), img)
    data = {"projector_resolution": [1280, 800], "image_width_cm": 134.0,
            "projector_spacing_cm": 108.0, "source_path": "src.png"}
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(data))
    return path


def test_settings_load_defaults(settings_file):
    s = Settings.load(settings_file)
    assert s.side is Side.LEFT and s.blend_curve == "smoothstep" and s.projector_gamma == 2.2
    assert s.source_path.endswith("src.png")


@pytest.mark.parametrize("key, value", [
    ("projector_spacing_cm", 200.0),
    ("projector_resolution", [1280]),
    ("blend_curve", "wobbly"),
    ("source_path", "missing.png"),
    ("keystone", {"left": [[0, 0]]}),
])
def test_settings_rejects_bad_values(settings_file, key, value):
    data = json.loads(settings_file.read_text())
    data[key] = value
    settings_file.write_text(json.dumps(data))
    with pytest.raises(SettingsError):
        Settings.load(settings_file)


def test_pipeline_wall_has_no_seam(settings_file):
    """A flat grey picture must stay flat across the overlap on the simulated wall."""
    s = Settings.load(settings_file)
    p = Pipeline(s)
    flat = np.full((800, 2560, 3), 128, np.uint8)
    wall = p.simulate_wall(p.render(flat, Side.LEFT), p.render(flat, Side.RIGHT))
    assert wall.shape == (800, p.geometry.canvas_size[0], 3)
    assert np.abs(wall.astype(int) - 128).max() <= 1


def test_pipeline_without_blend_shows_bright_seam(settings_file):
    s = Settings.load(settings_file)
    p = Pipeline(s)
    flat = np.full((800, 2560, 3), 128, np.uint8)
    wall = p.simulate_wall(p.render(flat, Side.LEFT, blend=False),
                           p.render(flat, Side.RIGHT, blend=False))
    assert wall[:, 1280 - 10].max() > 150
