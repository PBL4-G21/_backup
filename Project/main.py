"""!
@file main.py
@brief Command line entry point: pictures and videos, one or two Macs.

Pictures:
  python main.py settings.json --side left            # this Mac drives the left projector
  python main.py settings.json --side both            # one Mac, two projector screens
  python main.py settings.json --preview              # simulated wall in a window
  python main.py settings.json --save out             # write left.png, right.png, wall.png

Video on two Macs (same settings file and video on both):
  Mac B: python main.py settings.video.json --side right --follower
  Mac A: python main.py settings.video.json --side left  --leader <IP of Mac B>
         then press Space (or add --start-in 5)
  Without network: give both the same --start-at 14:30:00 (clocks must be correct).

Pre-rendered "two videos" (tools/export_side_videos.py made left.mp4 / right.mp4):
  python main.py settings.video.json --side left --prerendered out/left.mp4 --leader <IP>

Exit codes: 0 ok, 1 file could not be read, 2 wrong settings or options.
"""
import argparse
import os
import sys
import time

import cv2

from stitcher.clock import PlaybackClock, parse_start_time
from stitcher.controls import HELP, Controls
from stitcher.display import ProjectorWindow, is_quit, poll_key
from stitcher.image_source import ImageSource
from stitcher.pipeline import Pipeline
from stitcher.player import Output, VideoPlayer
from stitcher.screens import projector_screens
from stitcher.settings import Settings, SettingsError
from stitcher.side import Side
from stitcher.sync import DEFAULT_PORT, SyncFollower, SyncLeader
from stitcher.video_source import VideoSource, is_video_path

EXIT_OK, EXIT_READ_ERROR, EXIT_BAD_SETTINGS = 0, 1, 2


def build_parser():
    """!
    @brief Command line options.
    @return argparse.ArgumentParser.
    """
    p = argparse.ArgumentParser(description="Two-projector stitching and edge blending.")
    p.add_argument("settings", help="settings JSON file")
    p.add_argument("--side", choices=["left", "right", "both"], type=str.lower,
                   help="projector(s) to drive; overrides 'side' in the settings")
    p.add_argument("--preview", action="store_true",
                   help="show the simulated wall (both halves added in light) in one window")
    p.add_argument("--save", metavar="DIR", help="pictures: write the frames as PNG to DIR and exit")
    p.add_argument("--no-blend", action="store_true", help="start with the edge fade off")
    p.add_argument("--no-keystone", action="store_true", help="start with the perspective warp off")
    p.add_argument("--windowed", action="store_true", help="normal windows, not full-screen")
    p.add_argument("--screen", type=int, metavar="N",
                   help="use the N-th external screen (0 = leftmost) for a single side")
    v = p.add_argument_group("video")
    v.add_argument("--start-at", metavar="TIME", help="shared start time, e.g. 14:30:05 (local)")
    v.add_argument("--start-in", type=float, metavar="SEC", help="start SEC seconds from now")
    v.add_argument("--leader", metavar="PEER_IP", help="send the playback position to this Mac")
    v.add_argument("--follower", action="store_true", help="follow the leader Mac's position")
    v.add_argument("--port", type=int, default=DEFAULT_PORT, help="UDP port for the sync")
    v.add_argument("--prerendered", metavar="VIDEO",
                   help="play this side's already-blended video as it is")
    v.add_argument("--max-seconds", type=float, help="stop by itself after this many seconds")
    return p


def window_positions(settings, sides, screen_index=None):
    """!
    @brief Where to open each side's window.

    Settings window_positions win; otherwise the external screens are used left to right.

    @return Dict side -> (x, y) or None.
    """
    screens = projector_screens()
    result = {}
    for i, side in enumerate(sides):
        pos = settings.window_positions.get(side.value)
        if pos is None and screens:
            if len(sides) == 1:
                idx = screen_index if screen_index is not None else 0
            else:
                idx = i
            if idx < len(screens):
                pos = (screens[idx].x, screens[idx].y)
        result[side] = pos
    return result


def main(argv=None):
    """!
    @brief Parse options, load settings, then show a picture or play a video.
    @param[in] argv Options; None reads sys.argv.
    @return Exit code.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.leader and args.follower:
        parser.error("--leader and --follower cannot be used together")
    if args.follower and (args.start_at or args.start_in is not None):
        parser.error("the follower takes its start from the leader: drop --start-at/--start-in")
    start_epoch = None
    if args.start_at:
        try:
            start_epoch = parse_start_time(args.start_at)
        except ValueError as e:
            parser.error(str(e))
    elif args.start_in is not None:
        start_epoch = time.time() + args.start_in

    try:
        settings = Settings.load(args.settings, check_source=not args.prerendered)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_READ_ERROR
    except (SettingsError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_BAD_SETTINGS

    pipeline = Pipeline(settings)
    pipeline.set_blend(enabled=not args.no_blend)
    pipeline.keystone_enabled = not args.no_keystone
    side_arg = args.side or settings.side.value
    sides = list(Side) if side_arg == "both" else [Side.parse(side_arg)]
    video = args.prerendered or is_video_path(settings.source_path)
    print(f"overlap {pipeline.geometry.overlap_px} px, canvas {pipeline.geometry.canvas_size}")

    try:
        if video:
            return run_video(args, settings, pipeline, sides, start_epoch)
        return run_image(args, settings, pipeline, sides)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_READ_ERROR
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_READ_ERROR
    except OSError as e:
        hint = (" (is another copy of the program still running on this Mac?)"
                if getattr(e, "errno", None) in (48, 98) else "")
        print(f"error: {e}{hint}", file=sys.stderr)
        return EXIT_READ_ERROR


def print_fingerprint(pipeline, source_desc):
    """!
    @brief Print the code that must be the same on both Macs.
    """
    print(f"settings fingerprint {pipeline.fingerprint(source_desc)} (must match on both Macs)")


def run_image(args, settings, pipeline, sides):
    """!
    @brief Show (or save) a picture.
    """
    source = ImageSource(settings.source_path).read()
    print_fingerprint(pipeline, ("image", source.shape[1], source.shape[0]))

    if args.save:
        os.makedirs(args.save, exist_ok=True)
        for s in Side:
            cv2.imwrite(os.path.join(args.save, f"{s.value}.png"), pipeline.render(source, s))
        cv2.imwrite(os.path.join(args.save, "wall.png"), pipeline.render_wall(source))
        print(f"frames written to {args.save}")
        return EXIT_OK

    controls = Controls(pipeline)
    if args.preview:
        window = ProjectorWindow("wall preview", fullscreen=False)

        def draw_all():
            picture = pipeline.pattern_canvas(controls.pattern) if controls.pattern else source
            window.show(pipeline.render_wall(picture))
        windows = [window]
    else:
        positions = window_positions(settings, sides, args.screen)
        side_windows = {s: ProjectorWindow(f"{s.value} projector", positions[s], not args.windowed)
                        for s in sides}

        def draw_all():
            for s, w in side_windows.items():
                w.show(pipeline.render_pattern(controls.pattern, s) if controls.pattern
                       else pipeline.render(source, s))
        windows = list(side_windows.values())

    controls.windows = windows
    draw_all()
    print(HELP)
    deadline = time.monotonic() + args.max_seconds if args.max_seconds else None
    while True:
        key = poll_key(30)
        if is_quit(key) or (deadline and time.monotonic() >= deadline):
            break
        message = controls.handle(key)
        if message:
            print(message)
            draw_all()
    for w in windows:
        w.close()
    return EXIT_OK


def run_video(args, settings, pipeline, sides, start_epoch):
    """!
    @brief Play a video on this Mac's side(s), synced with the other Mac.
    """
    if args.save:
        print("error: --save is for pictures; use tools/export_side_videos.py for video",
              file=sys.stderr)
        return EXIT_BAD_SETTINGS
    if args.prerendered and len(sides) != 1:
        print("error: --prerendered plays one side's video: give --side left or right",
              file=sys.stderr)
        return EXIT_BAD_SETTINGS

    source = VideoSource(args.prerendered or settings.source_path)
    print(f"video {source.size[0]}x{source.size[1]}, {source.fps:g} fps, "
          f"{source.frame_count} frames ({source.duration:.1f} s), no sound")
    source_desc = ("video", source.size[0], source.size[1], source.frame_count, round(source.fps, 3))
    print_fingerprint(pipeline, source_desc)
    controls = Controls(pipeline)

    if args.preview:
        window = ProjectorWindow("wall preview", fullscreen=False)
        outputs = [Output(window, pipeline.render_wall,
                          lambda name: pipeline.render_wall(pipeline.pattern_canvas(name)))]
    else:
        positions = window_positions(settings, sides, args.screen)
        outputs = []
        for s in sides:
            window = ProjectorWindow(f"{s.value} projector", positions[s], not args.windowed)
            if args.prerendered:
                size = pipeline.frame_size

                def render(frame, size=size):
                    if (frame.shape[1], frame.shape[0]) == size:
                        return frame
                    return cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            else:
                def render(frame, s=s):
                    return pipeline.render(frame, s)
            outputs.append(Output(window, render, lambda name, s=s: pipeline.render_pattern(name, s)))
    controls.windows = [o.window for o in outputs]

    # Wall clock for a shared start time; a steady clock otherwise.
    clock = PlaybackClock(time.time if start_epoch is not None else time.monotonic)
    if start_epoch is not None:
        clock.start_at(start_epoch)

    leader = follower = None
    fingerprint = pipeline.fingerprint(source_desc)
    try:
        if args.leader:
            leader = SyncLeader(args.leader, args.port, fingerprint)
            print(f"sync: leader, sending to {args.leader}:{args.port}")
        if args.follower:
            follower = SyncFollower(args.port, fingerprint)
            print(f"sync: follower, listening on UDP port {args.port}")
        print(HELP)
        player = VideoPlayer(source, outputs, clock, controls, leader, follower, args.max_seconds)
        reason = player.run()
        print(f"stopped ({reason}); shown {player.stats['shown']} frames, skipped "
              f"{player.stats['skipped']}, sync corrections {player.stats['corrections']}")
    finally:
        if follower:
            follower.close()
        source.close()
        for o in outputs:
            o.window.close()
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
