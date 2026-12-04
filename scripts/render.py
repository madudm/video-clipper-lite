#!/usr/bin/env python3
# Video Clipper Lite - Copyright (c) 2026 Daishika Madushan. MIT License, see LICENSE.
"""Step 2 (Lite): cut the clips listed in clips.json into vertical 1080x1920 shorts.

Lite does a centre crop and plain white captions, and renders up to 3 clips per video.
Video Clipper Pro adds face tracking that follows the speaker, highlighted key words,
punch-in zooms with sound effects, unlimited clips and more:
https://madushan571.gumroad.com/l/video-clipper

Usage: python render.py <project folder>
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import require_tools, slugify  # noqa: E402

for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8", errors="replace")

OW, OH = 1080, 1920
MAX_CLIPS = 3
PRO_URL = "https://madushan571.gumroad.com/l/video-clipper"


class ClipError(Exception):
    pass


def norm(s):
    return re.sub(r"[^\w]+", "", s.lower())


def find_phrase(words, phrase, near, edge):
    want = [norm(x) for x in phrase.split() if norm(x)]
    if not want:
        raise ClipError(f'"{phrase}" has no words in it to look for')
    best = None
    for i in range(len(words) - len(want) + 1):
        if abs(words[i]["s"] - near) > 25:
            continue
        if all(norm(words[i + k]["w"]) == want[k] for k in range(len(want))):
            j = i if edge == "s" else i + len(want) - 1
            d = abs(words[j][edge] - near)
            if best is None or d < best[0]:
                best = (d, j)
    if best is None:
        around = " ".join(w["w"] for w in words if abs(w["s"] - near) < 6)
        raise ClipError(f'"{phrase}" is not in the transcript near {near}s. Words there: {around}')
    return best[1]


def cut_points(clip, words, duration):
    s, e = float(clip["start"]), float(clip["end"])
    if e <= s:
        raise ClipError("end must be after start")
    i = (find_phrase(words, clip["first_words"], s, "s") if clip.get("first_words")
         else min(range(len(words)), key=lambda k: abs(words[k]["s"] - s)))
    j = (find_phrase(words, clip["last_words"], e, "e") if clip.get("last_words")
         else min(range(len(words)), key=lambda k: abs(words[k]["e"] - e)))
    if j <= i:
        raise ClipError("the last words come before the first words")
    start = max(words[i]["s"] - 0.12, words[i - 1]["e"] if i else 0)
    end = min(words[j]["e"] + 0.45, words[j + 1]["s"] - 0.03 if j + 1 < len(words) else duration, duration)
    start, end = min(start, words[i]["s"]), max(end, words[j]["e"])
    return start, end, [{"w": w["w"], "s": w["s"] - start, "e": w["e"] - start} for w in words[i:j + 1]]


def ass_time(t):
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def captions(words, dur, path):
    groups, cur = [], []
    for i, w in enumerate(words):
        if cur and (len(cur) >= 3 or re.search(r"[.?!,;:…।]$", words[cur[-1]]["w"])
                    or w["s"] - words[cur[-1]]["e"] > 0.4):
            groups.append(cur)
            cur = []
        cur.append(i)
    if cur:
        groups.append(cur)
    out = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {OW}", f"PlayResY: {OH}", "WrapStyle: 2",
           "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
           "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
           "MarginL, MarginR, MarginV, Encoding",
           "Style: C,Arial,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,5,60,60,40,1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for gi, grp in enumerate(groups):
        s = words[grp[0]]["s"]
        nxt = words[groups[gi + 1][0]]["s"] if gi + 1 < len(groups) else dur
        e = nxt if nxt - words[grp[-1]]["e"] < 0.5 else words[grp[-1]]["e"] + 0.25
        text = " ".join(re.sub(r"[{}\\]", "", words[i]["w"]) for i in grp)
        out.append(f"Dialogue: 0,{ass_time(s)},{ass_time(max(e, s + 0.1))},C,,0,0,0,,"
                   f"{{\\an5\\pos({OW // 2},{int(OH * 0.72)})}}{text}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def render(idx, clip, project, words, folder):
    for d in ("clips", "work"):
        (folder / d).mkdir(exist_ok=True)
        for stale in (folder / d).glob(f"{idx:02d}[-.]*"):
            stale.unlink()
    start, end, cw = cut_points(clip, words, project["duration"])
    dur = end - start
    name = f"{idx:02d}-{slugify(clip['title'], 45)}"
    ass = folder / "work" / f"{idx:02d}.ass"
    captions(cw, dur, ass)
    W, H = project["width"], project["height"]
    if W / H > OW / OH:  # wider than 9:16: take a centred vertical slice
        crop = f"crop=trunc(ih*{OW}/{OH}/2)*2:ih"
    else:
        crop = f"crop=iw:trunc(iw*{OH}/{OW}/2)*2"
    vf = f"{crop},scale={OW}:{OH},setsar=1,ass={ass.name}"
    out = folder / "clips" / f"{name}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(project["source"]), "-t", f"{dur:.3f}",
           "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-movflags", "+faststart",
           str(out.resolve())]
    r = subprocess.run(cmd, cwd=folder / "work", capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise ClipError("ffmpeg failed: " + r.stderr[-600:])
    return out, dur


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    a = ap.parse_args()
    folder = Path(a.folder).resolve()
    require_tools()

    def load(name):
        path = folder / name
        if not path.is_file():
            sys.exit(f"{path} is missing. Run prepare.py first, then write clips.json in that folder.")
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            sys.exit(f"{name} is not valid JSON: {e}")
    project, words, plan = load("project.json"), load("words.json"), load("clips.json")
    if not isinstance(plan, dict) or not plan.get("clips"):
        sys.exit('clips.json needs a "clips" list with at least one clip.')
    clips = plan["clips"]
    if len(clips) > MAX_CLIPS:
        print(f"Lite renders the first {MAX_CLIPS} clips. Get unlimited clips with Video Clipper Pro: {PRO_URL}")
        clips = clips[:MAX_CLIPS]
    failed, rows = 0, []
    for i, clip in enumerate(clips, 1):
        try:
            out, dur = render(i, clip, project, words, folder)
            rows.append(f"## {i}. {clip['title']}\n{out.name} ({dur:.0f}s)\n\n{clip.get('caption', '')}\n")
            print(f"Clip {i}: {out.name} ({dur:.0f}s)")
        except (ClipError, KeyError, ValueError, TypeError) as e:
            failed += 1
            print(f"Clip {i} ({clip.get('title')}) FAILED: {e}")
    (folder / "clips.md").write_text(f"# Clips from {project.get('title', '')}\n\n" + "\n".join(rows),
                                     encoding="utf-8")
    print(f"\nClips: {folder / 'clips'}\n"
          f"Want the speaker kept in frame, highlighted words and zooms? Video Clipper Pro: {PRO_URL}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
