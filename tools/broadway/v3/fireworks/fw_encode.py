"""Pack the fireworks frames (fw_sim.py) into the game's looping videos with Blender's own FFmpeg (no system ffmpeg here).

The frames go through the sequencer untouched: Standard view transform (not AgX), no dither, sRGB in and out.
Writes frontend/assets/bg/xtreme_fireworks.webm (VP9) and .mp4 (H.264, for browsers without VP9); the poster still is
fw_poster.py's.
Run (repo root):
  <blender.exe> -b --factory-startup --python tools/broadway/v3/fireworks/fw_encode.py -- [--crf-webm 36] [--crf-mp4 26]
      [--preset GOOD] [--only webm]
"""
import argparse, glob, os, sys
import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
FRAMES = os.path.join(ROOT, "art", "fireworks", "frames")
OUT = os.path.join(ROOT, "frontend", "assets", "bg")
NAME = "xtreme_fireworks"


def setenum(obj, prop, *values):
    for v in values:
        try:
            setattr(obj, prop, v)
            return v
        except (TypeError, ValueError):
            pass
    raise RuntimeError(f"none of {values} fit {prop}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--crf-webm", type=int, default=36)
    ap.add_argument("--crf-mp4", type=int, default=26)
    ap.add_argument("--only", choices=["webm", "mp4"])
    ap.add_argument("--preset", default="BEST", help="BEST (final, ~8 min) or GOOD (a quick look)")
    args = ap.parse_args(argv)
    files = sorted(glob.glob(os.path.join(FRAMES, "f_*.png")))
    assert files, "no frames: run fw_sim.py first"
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
    sc.render.fps, sc.render.fps_base = 30, 1.0
    sc.frame_start, sc.frame_end = 1, len(files)
    sc.render.use_sequencer, sc.render.use_compositing = True, False
    sc.render.dither_intensity = 0.0
    setenum(sc.view_settings, "view_transform", "Standard")
    setenum(sc.view_settings, "look", "None")
    sc.view_settings.exposure, sc.view_settings.gamma = 0.0, 1.0
    sc.sequencer_colorspace_settings.name = "sRGB"
    se = sc.sequence_editor_create()
    strips = se.strips if hasattr(se, "strips") else se.sequences     # (an empty collection is falsy)
    st = strips.new_image(name="fw", filepath=files[0], channel=1, frame_start=1)
    for f in files[1:]:
        st.elements.append(os.path.basename(f))
    st.colorspace_settings.name = "sRGB"
    im = sc.render.image_settings
    if hasattr(im, "media_type"):
        setenum(im, "media_type", "VIDEO")
    im.file_format = "FFMPEG"
    im.color_mode = "RGB"
    ff = sc.render.ffmpeg
    jobs = [("webm", "WEBM", "WEBM", args.crf_webm), ("mp4", "MPEG4", "H264", args.crf_mp4)]
    for ext, fmt, codec, crf in jobs:
        if args.only and args.only != ext:
            continue
        ff.format, ff.codec = fmt, codec
        ff.constant_rate_factor = "CUSTOM"
        ff.custom_constant_rate_factor = crf
        ff.ffmpeg_preset = args.preset
        ff.gopsize = 60
        ff.audio_codec = "NONE"
        tmp = os.path.join(OUT, f"_{NAME}_")
        sc.render.filepath = tmp
        bpy.ops.render.render(animation=True)
        made = [p for p in glob.glob(tmp + "*") if p.endswith("." + ext) or p.endswith(".mp4") or p.endswith(".webm")]
        assert made, f"no {ext} written"
        dst = os.path.join(OUT, f"{NAME}.{ext}")
        if os.path.exists(dst):
            os.remove(dst)
        os.replace(made[0], dst)
        print(f"wrote {dst} {os.path.getsize(dst) / 1e6:.2f} MB")


main()
