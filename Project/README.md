# PBL4 G2-1 – Two-Projector Stitching

Shows one picture or video across two projectors, fades the overlap so the join is
invisible, and corrects each projector's perspective (keystone). Videos play on two
Macs, one per projector, kept on the same frame over the network.

## Setup (each Mac)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest                             # 66 tests
```

## Quick try on one computer (no projectors)

```bash
python main.py settings.json --preview                       # picture, simulated wall
python main.py settings.video.json --preview --start-in 0    # video, simulated wall
python main.py settings.json --save out                      # left.png, right.png, wall.png
```

## Pictures

```bash
python main.py settings.json --side left     # this Mac drives the left projector
python main.py settings.json --side right    # ... the right one (on the other Mac)
python main.py settings.json --side both     # one Mac with two projectors plugged in
```

## Video: two Macs, two projectors

Both Macs need this folder, the **same settings file** and the **same video file**.
Only the side differs.

1. Connect the Macs to the same network. University Wi-Fi often blocks traffic between
   devices: an Ethernet/Thunderbolt cable or a phone hotspot is the safe choice.
2. Find the follower's IP: *System Settings → Network* (or `ipconfig getifaddr en0`).
3. **Mac B (right projector)**:
   ```bash
   python main.py settings.video.json --side right --follower
   ```
   The first time, macOS asks *"Allow incoming network connections?"* for Python:
   click **Allow**, otherwise nothing arrives.
4. **Mac A (left projector)**:
   ```bash
   python main.py settings.video.json --side left --leader <IP of Mac B>
   ```
   It prints `sync: follower connected, settings match`. Press **Space** to start, or add
   `--start-in 5`.

The follower waits on the first frame, starts when the leader starts, joins at the right
frame if it is started late, and stops when the leader stops. The leader sends its
position 10× a second; the follower corrects itself when it is more than 1.5 frames off.
The two Macs' clocks do not need to agree.

**Without network:** give both Macs the same time; their clocks must be correct
(automatic time on):
```bash
python main.py settings.video.json --side left  --start-at 14:30:00
python main.py settings.video.json --side right --start-at 14:30:00
```

**"Two videos" mode:** cut the video once into two blended projector videos, then each Mac
plays its own file (almost no processing; also plays in any video player):
```bash
python tools/export_side_videos.py settings.video.json --out out
python main.py settings.video.json --side left  --prerendered out/left.mp4 --leader <IP>
python main.py settings.video.json --side right --prerendered out/right.mp4 --follower
```

In this mode the original video does not have to be on the Macs: each only needs its own file.

Each run prints a **settings fingerprint**. It must be the same on both Macs; if not, w, d,
gamma, curve or the video (size, length, fps) differ and the seam will not line up. The
follower prints a warning when the leader's fingerprint differs. Install the pinned versions
from `requirements.txt` on both Macs.

`assets/test_video.mp4` is in the repository, so both Macs have the identical file.
`python tools/make_test_video.py --force` writes it again.

Video has no sound. If a video does not open, re-encode it as H.264 `.mp4`.

## Keys while running

| Key | Action |
|---|---|
| `t` | test pattern: grid → white → gray → off (go through the normal blend) |
| `b` | blend on/off (shows the seam) |
| `k` | keystone on/off |
| `g` / `h` | projector gamma −/+ 0.1 |
| `c` | blend curve: smoothstep ↔ linear |
| `f` | full-screen on/off |
| `Space` / `Enter` | start the video (no shared start / not a follower) |
| `q` / `Esc` | quit |

**Video with sync:** keys pressed on the **leader** (`t`, `b`, `k`, `g`/`h`, `c`) change both
projectors. **Pictures** have no sync: press the same keys on both Macs.
When you have found the best gamma, write it into the settings file on both Macs.

## Setting up the room

1. Set each Mac's display mode to **Extend** (not Mirror). The program puts the window on
   the external screen by itself; `window_positions` in the settings overrides this.
2. Show the grid on each projector: `python tools/show_test_pattern.py`.
3. Measure **w** (width of one projected picture) and **d** (left edge of the left picture
   to left edge of the right picture) in cm and write them into **both** settings files.
4. Run `main.py` on both Macs and press `t` for the grid. Lines must continue through the
   overlap; adjust the projectors (or w/d) until they do.
5. If a projector is tilted, fix its shape on that Mac:
   `python tools/adjust_keystone.py settings.json --side left` – drag the corners
   (or 1–4 + arrow keys) until the grid is a rectangle lined up with the other projector,
   press Enter to save. Copy the `keystone` value to the video settings file too.
6. Press `t` until **white** and **gray**: no bright or dark band should be visible. If there
   is one, try `g`/`h` (gamma); then write the best gamma into the settings files.

## Settings (`settings.json`, `settings.video.json`)

| Field | Meaning |
|---|---|
| `projector_resolution` | One projector, `[width, height]` px. Room projectors: `[1280, 800]` |
| `image_width_cm` (w) | Width of ONE projected picture on the wall, cm |
| `projector_spacing_cm` (d) | Left edge of left picture → left edge of right picture, cm. Must be < w |
| `source_path` | Picture or video (`.mp4 .mov .m4v .avi .mkv .webm`), relative to the settings file |
| `side` | `left` / `right` (overridden by `--side`) |
| `projector_gamma` | Display gamma, 1.0–3.0, about 2.2. Makes the two halves add up in light |
| `blend_curve` | `smoothstep` (default) or `linear` |
| `scale_mode` | `cover` (fill, cut edges) or `contain` (black bars) |
| `keystone.left/right` | `null`, or 4 corners `[[x,y]…]` (TL, TR, BR, BL) in projector px |
| `window_positions.left/right` | `null`, or `[x, y]` of that projector's screen on the desktop |

> The w/d values in the settings files are placeholders until the room is measured (RES-3).

## How it works

```
source ─► one warp: scale to canvas + cut this side + keystone ─► blend mask ─► window
                                                    (video: same, every frame; sync picks the frame)
```

- overlap px = (w − d) / w · resX; canvas width = 2·resX − overlap.
- **Blend:** a light ramp r(t) with r(t) + r(1−t) = 1 is turned into a pixel weight
  r^(1/γ), so the *light* of both projectors adds up to 1 across the overlap.
- **Keystone:** a homography; the blend mask is warped with the picture.
- Scaling, cutting and keystone are combined into one matrix, so a 1080p video frame takes
  about 2 ms (6 ms with keystone) on an M-series Mac.
- **Video timing:** frame = position × fps, from the clock, so a slow Mac skips frames
  instead of falling behind. A follower that is slightly ahead holds its frame instead of
  seeking back.

| Module | Role |
|---|---|
| `stitcher/settings.py` | Load + validate JSON |
| `stitcher/geometry.py` | Overlap, canvas, regions, source → frame matrix |
| `stitcher/blend_mask.py` | Gamma-aware fade |
| `stitcher/keystone.py`, `keystone_editor.py` | Perspective correction and its corner editor |
| `stitcher/pipeline.py` | Rendering, test patterns, wall simulation, fingerprint |
| `stitcher/video_source.py` | Frame-accurate video reading |
| `stitcher/clock.py` | Playback clock, shared start time |
| `stitcher/sync.py` | UDP leader/follower |
| `stitcher/player.py` | Video loop |
| `stitcher/controls.py` | Live keys |
| `stitcher/screens.py`, `display.py` | Find the projector screen, full-screen windows |
| `tools/` | test pattern, keystone adjuster, test video, export side videos |

## Tested so far

- 66 automated tests: geometry, blend (light sums to 1), keystone, settings, the video
  player with fake windows, and a real UDP leader/follower on this computer, including a
  follower that starts 1.5 s late with a 7 s wrong clock, live keys reaching the follower,
  and the leader's position staying current when rendering is slow.
- On one Mac (MacBook, built-in screen, windowed): leader + follower processes over
  localhost played in step (no skipped frames, follower stopped with the leader), also with
  the pre-rendered videos and a late-joining follower. Full-screen on the built-in screen
  opens, toggles with `f` and closes cleanly.
- **Not yet tested on the real hardware:** full-screen on the projectors (external screens),
  two separate Macs over the university network, the macOS firewall prompt, real w/d values
  and keystone. On Wi-Fi with uneven delays the follower may correct itself more often
  (the count is printed at the end); use a cable if it is high.

## References

Ideas were studied from previous PBL4 teams (kept locally in `references/`, not in this
repository): Team 2's settings model (w, d), clock-based frame choice and shared start time;
Team 1's live tuning keys. The code here is our own.
