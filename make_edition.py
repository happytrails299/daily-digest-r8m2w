"""Turn edition.json into episode.mp3: two British hosts talking (Kokoro, runs offline).

    python make_edition.py edition.json out_dir
Adds "minutes" to the JSON and writes out_dir/edition.json and out_dir/episode.mp3.

edition.json shape:
{"date": "Saturday 12 December 2026", "title": "short episode title",
 "hosts": {"A": "bf_emma", "B": "bm_george"},            # optional; these are the defaults
 "segments": [{"name": "The unexplained",
               "lines": [{"who": "A", "say": "..."}, {"who": "B", "say": "..."}],
               "links": [{"label": "source name", "u": "https://..."}]}],   # links optional
 "wrap": {"summary": "two or three sentences recapping the episode",
          "for_michael": ["question just for Michael"], "for_jennifer": ["question just for Jennifer"],
          "starters": ["conversation starter for tonight"]}}       # printed in the episode notes
The closing segment's spoken lines should say the recap, the questions and the starters aloud too.
"""
import json, subprocess, sys, time, urllib.request
from pathlib import Path
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
mdir = Path.home() / ".kokoro"
mdir.mkdir(exist_ok=True)
for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
    if not (mdir / f).exists():
        urllib.request.urlretrieve(BASE + f, mdir / f)
k = Kokoro(str(mdir / "kokoro-v1.0.onnx"), str(mdir / "voices-v1.0.bin"))

d = json.loads(src.read_text())
voices = {"A": "bf_emma", "B": "bm_george", **d.get("hosts", {})}
sr = 24000
gap = lambda s: np.zeros(int(sr * s), dtype=np.float32)

audio, words, prev = [], 0, None
for si, seg in enumerate(d["segments"]):
    if si:
        audio.append(gap(1.1))                       # breath between segments
    for ln in seg["lines"]:
        v = voices[ln["who"]]
        samples, sr = k.create(ln["say"], voice=v, speed=1.0, lang="en-gb" if v[0] == "b" else "en-us")
        if audio and prev is not None:
            audio.append(gap(0.25 if ln["who"] != prev else 0.45))   # quick hand-offs between hosts
        audio.append(samples.astype(np.float32))
        words += len(ln["say"].split()); prev = ln["who"]

wav = out / "episode.wav"
sf.write(wav, np.concatenate(audio), sr)
mp3 = out / "episode.mp3"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-b:a", "64k", str(mp3)], check=True)
wav.unlink()
secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                            capture_output=True, text=True, check=True).stdout)
d["minutes"] = max(1, round(secs / 60))
d["v"] = str(int(time.time()))
(out / "edition.json").write_text(json.dumps(d, indent=1))
print(f"{words} words, {secs/60:.1f} minutes -> {mp3}")
