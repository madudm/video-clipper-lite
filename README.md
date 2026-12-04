# Video Clipper Lite: a free Claude skill that turns long videos into Shorts

Give Claude a YouTube link or a video file. It reads the whole transcript, picks the moments with the strongest hooks, and cuts them into vertical 1080x1920 clips with word-timed captions, ready for YouTube Shorts, TikTok and Instagram Reels.

Everything runs on your own computer with free tools, so there are no per-minute credits.

## What it does

- Downloads a YouTube video or uses a file you already have
- Transcribes it with word-level timing (faster-whisper, runs locally)
- Claude picks up to 3 clips that start on a hook and end on a payoff
- Cuts each clip to the exact word, crops to 9:16 and burns in captions
- Writes a ready-to-post caption with hashtags for every clip

## Lite vs Pro

| | Lite (free) | [Pro](https://madushan571.gumroad.com/l/video-clipper) |
|---|---|---|
| Finds the best moments | ✅ | ✅ |
| Word-timed captions | White | Bold, with key words highlighted in your colour |
| Framing | Centre crop | Face tracking that follows whoever is talking, through camera cuts |
| Punch-in zooms + whoosh sounds | ❌ | ✅ |
| Clips per video | Up to 3 | Unlimited |
| Custom fonts and colours, spelling fixes | ❌ | ✅ |
| Fix framing on any shot ("keep the left person in frame") | ❌ | ✅ |
| Preview contact sheets Claude checks before handing over | ❌ | ✅ |

**[Get Video Clipper Pro →](https://madushan571.gumroad.com/l/video-clipper)**

## Install

You need [Claude Code](https://claude.com/claude-code) and Python 3.10 or newer, on Windows or Mac.

**1. Get the skill.** Pick one way.

From [SkillHQ](https://skillhq.dev/skills/ENTzolto/video-clipper-lite) (needs Node.js 18 or newer and a free SkillHQ account):

```
npm install -g @skill-hq/cli
skillhq auth login
skillhq install ENTzolto/video-clipper-lite
```

Or from [GitHub](https://github.com/madudm/video-clipper-lite):

```
git clone https://github.com/madudm/video-clipper-lite ~/.claude/skills/video-clipper-lite
```

No git? On the GitHub page, click the green **Code** button → **Download ZIP**, then unzip it to `~/.claude/skills/video-clipper-lite` (Windows: `C:\Users\<you>\.claude\skills\video-clipper-lite`) with `SKILL.md` directly inside it.

**2. Set it up.** Open Claude Code in an empty folder and say:

> Set up the video-clipper-lite skill on this computer. Follow its references/setup.md.

Claude installs FFmpeg and the Python packages for you.

## Use

> Clip this video: https://www.youtube.com/watch?v=...

Your clips land in `output/<video>/clips/`, with captions to post in `clips.md`.

Only clip videos you own or have permission to use.

## License

MIT. See [LICENSE](LICENSE). Video Clipper Pro is a separate product with its own license.
