# Video Clipper Lite - Copyright (c) 2026 Daishika Madushan. MIT License, see LICENSE.
"""Helpers shared by prepare.py and render.py."""
import json
import re
import shutil
import subprocess


def require_tools():
    missing = [t for t in ("ffmpeg", "ffprobe") if shutil.which(t) is None]
    if missing:
        raise SystemExit(f"{' and '.join(missing)} not found. Install FFmpeg first (see references/setup.md), "
                         "then open a new terminal so it is on PATH.")


def slugify(text, n=50):
    s = re.sub(r"[^\w]+", "-", text.lower()).strip("-_")[:n].strip("-_")
    return s or "video"


def ends_sentence(w):
    return bool(re.search(r"[.?!…।]$", w)) and not re.fullmatch(r"(Mr|Mrs|Ms|Dr|St|vs|Prof)\.", w, re.I)


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(f"Could not read {path} as a video. ffprobe said:\n{r.stderr[-800:]}")
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if v is None:
        raise SystemExit("That file has no video in it.")
    w, h = v["width"], v["height"]
    rotation = next((abs(int(float(x["rotation"]))) for x in v.get("side_data_list", []) if "rotation" in x),
                    abs(int(float(v.get("tags", {}).get("rotate", 0) or 0))))
    if rotation % 180 == 90:  # phone footage: ffmpeg turns it upright when decoding
        w, h = h, w
    try:
        num, den = (int(x) for x in v.get("avg_frame_rate", "0/0").split("/"))
    except ValueError:
        num = den = 0
    fps = num / den if num and den else 30.0
    duration = d["format"].get("duration") or v.get("duration")
    if not duration:
        raise SystemExit("Could not tell how long this video is. Try re-saving it as an MP4.")
    return {"width": w, "height": h, "fps": round(fps, 3), "duration": float(duration),
            "has_audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def frame_at(path, t, width):
    import cv2
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                        "-vf", f"scale={width}:-2", "-f", "image2pipe", "-c:v", "bmp", "-"], capture_output=True)
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None
