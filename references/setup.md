# Setup

Needed once per computer. Ask the user before downloading anything.

On Mac and Linux, use `python3` wherever this says `python`.

| Tool | Check | Install |
|---|---|---|
| Python 3.10+ | `python --version` | Windows: `winget install Python.Python.3.12`. Mac: `brew install python` |
| FFmpeg | `ffmpeg -version` | Windows: `winget install Gyan.FFmpeg`. Mac: `brew install ffmpeg` |
| Python packages | `python -c "import cv2, faster_whisper, yt_dlp"` | `python -m pip install faster-whisper opencv-python-headless yt-dlp` |
| Node.js (YouTube links only) | `node --version` | Windows: `winget install OpenJS.NodeJS.LTS`. Mac: `brew install node` |

The first transcription also downloads the speech model, about 480 MB.

After installing FFmpeg, Python or Node.js on Windows, close and reopen the terminal (or restart Claude Code) so the new commands are found. Finish by checking every row again.

## Common problems

- **YouTube downloads suddenly fail:** YouTube changes often. Update with `python -m pip install -U yt-dlp`.
- **"GPU not usable ... cublas64_12.dll":** harmless; the CPU is used. To use an NVIDIA card, the CUDA 12 cuBLAS and cuDNN libraries must be installed and on PATH. This is a large download and only worth it for people who clip long videos often.
- **Captions show empty boxes:** Lite uses Arial, which lacks some scripts (for example Sinhala). Video Clipper Pro lets you choose the font.
