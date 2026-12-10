"""!
@file export_side_videos.py
@brief Cut a video into the two projector videos, already blended (and keystoned).

The result is two files, left.mp4 and right.mp4, each at the projector's resolution.
Each Mac can then play its own file with
  python main.py settings.video.json --side left --prerendered out/left.mp4 --leader <IP>
which needs almost no processing (useful on a slow Mac), or with any video player.

Usage: python tools/export_side_videos.py settings.video.json [--out out] [--no-keystone]
"""
import argparse
import os
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stitcher.pipeline import Pipeline  # noqa: E402
from stitcher.settings import Settings  # noqa: E402
from stitcher.side import Side  # noqa: E402
from stitcher.video_source import VideoSource, is_video_path  # noqa: E402


def export_side_videos(settings, out_dir, keystone=True, progress=None):
    """!
    @brief Write <out_dir>/left.mp4 and <out_dir>/right.mp4.

    @param[in] settings A loaded Settings whose source_path is a video.
    @param[in] out_dir  Output folder (created if needed).
    @param[in] keystone False to leave the keystone out (e.g. corners not set yet).
    @param[in] progress Function called with (done, total) every 30 frames, or None.
    @return Dict side -> path written.
    """
    if not is_video_path(settings.source_path):
        raise ValueError(f"source_path is not a video: {settings.source_path}")
    pipeline = Pipeline(settings)
    source = VideoSource(settings.source_path)
    os.makedirs(out_dir, exist_ok=True)
    paths = {s: os.path.join(out_dir, f"{s.value}.mp4") for s in Side}
    writers = {s: cv2.VideoWriter(paths[s], cv2.VideoWriter_fourcc(*"mp4v"), source.fps,
                                  pipeline.frame_size) for s in Side}
    try:
        for s, w in writers.items():
            if not w.isOpened():
                raise OSError(f"cannot write {paths[s]}")
        for i in range(source.frame_count):
            frame = source.frame_at(i)
            for s, w in writers.items():
                w.write(pipeline.render(frame, s, keystone=keystone))
            if progress and (i % 30 == 0 or i == source.frame_count - 1):
                progress(i + 1, source.frame_count)
    finally:
        for w in writers.values():
            w.release()
        source.close()
    return paths


def main(argv=None):
    a = argparse.ArgumentParser(description="Export the two blended projector videos.")
    a.add_argument("settings")
    a.add_argument("--out", default="out")
    a.add_argument("--no-keystone", action="store_true")
    args = a.parse_args(argv)
    settings = Settings.load(args.settings)
    paths = export_side_videos(settings, args.out, not args.no_keystone,
                               lambda d, t: print(f"\r{d}/{t} frames", end="", flush=True))
    print()
    for s, p in paths.items():
        print(f"{s.value}: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
