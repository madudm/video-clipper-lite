#!/usr/bin/env python3
# Video Clipper Lite - Copyright (c) 2026 Daishika Madushan. MIT License, see LICENSE.
"""Step 1: fetch a video (link or local file) and transcribe it with word timings.

Creates <out>/<slug>/ holding:
  project.json    where the source is, its length, title, suggested accent colour
  words.json      every word with start/end seconds (used for cutting and captions)
  transcript.txt  one sentence per line as [start-end] text (this is what Claude reads)
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ends_sentence, frame_at, probe, require_tools, slugify  # noqa: E402

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8", errors="replace")


def ytdlp(*args):
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        sys.exit("yt-dlp is not installed. Run: python -m pip install yt-dlp  (see references/setup.md)")
    runtime = ["--js-runtimes", "node"] if shutil.which("node") else []  # YouTube needs Node for some videos
    cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", *runtime, *args]
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def download(url, out_root):
    r = ytdlp("--dump-single-json", "--skip-download", url)
    if r.returncode:
        sys.exit("Could not read that link. yt-dlp said:\n" + r.stderr[-1500:])
    info = json.loads(r.stdout)
    folder = out_root / f"{slugify(info.get('title') or 'video')}-{info['id']}"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "source.mp4"
    if not target.exists():
        print("Downloading video (up to 1080p)...", flush=True)
        r = ytdlp("-f", "bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b",
                  "--merge-output-format", "mp4", "--remux-video", "mp4",
                  "-o", str(folder / "source.%(ext)s"), url)
        if r.returncode or not target.exists():
            sys.exit("Download failed. yt-dlp said:\n" + r.stderr[-1500:])
    meta = {"title": info.get("title"), "channel": info.get("channel") or info.get("uploader"),
            "url": url, "language": info.get("language")}
    return folder, target, meta


def transcribe(audio, model_name, language):
    import numpy as np
    try:
        from faster_whisper import BatchedInferencePipeline, WhisperModel
    except ImportError:
        sys.exit("faster-whisper is not installed. Run: python -m pip install faster-whisper  "
                 "(see references/setup.md)")

    # read the samples here: faster-whisper's own loader breaks with newer PyAV versions
    with wave.open(str(audio), "rb") as f:
        samples = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32768

    def run(device, compute):
        model = WhisperModel(model_name, device=device, compute_type=compute)
        segments, _ = BatchedInferencePipeline(model).transcribe(
            samples, language=language, word_timestamps=True, vad_filter=True,
            batch_size=8 if device == "cuda" else 4)
        words, last = [], 0
        for seg in segments:
            for w in seg.words or []:
                if w.word.strip():
                    words.append({"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)})
            if seg.end - last >= 300:
                last = seg.end
                print(f"  transcribed {int(seg.end // 60)} min", flush=True)
        return words

    try:
        words = run("cuda", "int8_float16")
        print("Transcribed on the GPU.")
        return words
    except Exception as e:  # missing CUDA libraries only show up once inference starts
        print(f"GPU not usable ({str(e)[:90]}); using the CPU, which is slower.", flush=True)
        return run("cpu", "int8")


def join_split_words(words):
    """Whisper splits "1.4%" and "89-year-old" into pieces; glue them back so captions read properly."""
    out = []
    for w in words:
        if out and re.match(r"%|[-&]\w|[.,]\d|\.[A-Z]\.", w["w"]) and w["s"] - out[-1]["e"] < 0.5:
            out[-1] = {"w": out[-1]["w"] + w["w"], "s": out[-1]["s"], "e": w["e"]}
        elif re.search(r"\w", w["w"]):
            out.append(w)
    return out


def write_transcript(words, path):
    lines, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 99
        if ends_sentence(w["w"]) or gap > 1.2 or len(cur) >= 45:
            lines.append(f"[{cur[0]['s']:.2f}-{cur[-1]['e']:.2f}] " + " ".join(x["w"] for x in cur))
            cur = []
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines)


def suggest_accent(src, duration):
    """Most common vivid, non-skin hue in the video, brightened for use as caption text."""
    import cv2
    import numpy as np
    hist = np.zeros(36)
    total = 0
    for k in range(16):
        img = frame_at(src, duration * (k + 0.5) / 16, 320)
        if img is None:
            continue
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).reshape(-1, 3)
        total += len(hsv)
        vivid = hsv[(hsv[:, 1] > 130) & (hsv[:, 2] > 110)]
        hist += np.bincount(vivid[:, 0] // 5, minlength=36)[:36]
    hist[0:4] = hist[34:36] = 0  # skin, wood and warm light live here
    if not total or hist.max() / total < 0.004:
        return None
    b, g, r = cv2.cvtColor(np.uint8([[[int(hist.argmax()) * 5 + 2, 200, 255]]]), cv2.COLOR_HSV2BGR)[0, 0]
    return f"#{r:02X}{g:02X}{b:02X}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="video link or path to a local video file")
    ap.add_argument("--out", default="output", help="folder to create the project in (default: ./output)")
    ap.add_argument("--language", help="spoken language code, e.g. en, si, hi. Default: from the link, else English")
    ap.add_argument("--model", help="Whisper model. Default: small.en for English, small otherwise")
    a = ap.parse_args()
    require_tools()
    try:
        import cv2  # noqa: F401
    except ImportError:
        sys.exit("OpenCV is not installed. Run: python -m pip install opencv-python-headless  "
                 "(see references/setup.md)")
    out_root = Path(a.out).resolve()

    if re.match(r"https?://", a.source):
        folder, src, meta = download(a.source, out_root)
    else:
        src = Path(a.source).resolve()
        if not src.is_file():
            sys.exit(f"No such file: {src}")
        folder = out_root / slugify(src.stem)
        folder.mkdir(parents=True, exist_ok=True)
        meta = {"title": src.stem, "channel": None, "url": None, "language": None}

    info = probe(src)
    if not info["has_audio"]:
        sys.exit("This video has no sound, so there is no speech to clip.")
    language = (a.language or meta["language"] or "en").split("-")[0]
    model = a.model or ("small.en" if language == "en" else "small")

    old = folder / "project.json"
    same = False
    if old.exists() and (folder / "words.json").exists():
        p = json.loads(old.read_text(encoding="utf-8"))
        same = (p.get("source"), p.get("model"), p.get("language")) == (str(src), model, language)
    if same:
        print("Already transcribed, reusing it.")
        words = json.loads((folder / "words.json").read_text(encoding="utf-8"))
    else:
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            sys.exit("faster-whisper is not installed. Run: python -m pip install faster-whisper  "
                     "(see references/setup.md)")
        print(f"Transcribing {info['duration'] / 60:.1f} min with {model} ({language})...", flush=True)
        audio = folder / "audio.wav"
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", str(audio)], capture_output=True, text=True, errors="replace")
        if r.returncode:
            sys.exit("Could not read the sound from this video. ffmpeg said:\n" + r.stderr[-800:])
        words = transcribe(audio, model, language)
        audio.unlink()
        if not words:
            sys.exit("No speech was found in this video.")

    words = join_split_words(words)
    (folder / "words.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    n = write_transcript(words, folder / "transcript.txt")
    project = {**meta, "source": str(src), "model": model, "language": language, **info,
               "suggested_accent": suggest_accent(src, info["duration"])}
    old.write_text(json.dumps(project, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nProject: {folder}\nTitle: {project['title']}\nChannel: {project['channel']}\n"
          f"Length: {info['duration'] / 60:.1f} min, {info['width']}x{info['height']}\n"
          f"Suggested accent: {project['suggested_accent']}\nTranscript: {n} lines, {len(words)} words")


if __name__ == "__main__":
    main()
