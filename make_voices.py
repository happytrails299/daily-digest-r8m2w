"""Turn edition.json into episode.mp3 with Google's Gemini voices (Emma = Achernar, George = Algieba).

    python make_voices.py edition.json OUT_DIR
Writes OUT_DIR/edition.json and OUT_DIR/episode.mp3, like make_edition.py.
Needs the Google Cloud TTS credential saved on the environment (the proxy adds it). Standard library + ffmpeg only.
Exits non-zero if Google fails, so the caller can fall back to make_edition.py (the old voices).
"""
import base64, json, shutil, subprocess, sys, time, urllib.error, urllib.request, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
MODEL = "gemini-2.5-flash-tts"
VOICES = {"A": ("Emma", "Achernar"), "B": ("George", "Algieba")}
STYLE = ("A warm, relaxed British morning podcast. Emma and George are co-hosts and old friends: she is quick, bright and wry; "
         "he is calm, steady and fond, with a dry sense of humour. They chat naturally, with real warmth, light teasing, little laughs "
         "and a smile in the voice. When the moment is tender, they slow down and soften. Natural conversational pace, not rushed, "
         "never announcer-like.")
PRON = {"Thich Nhat Hanh": "Tick Nyat Hahn", "Beso": "Bay-so", "beso": "bay-so"}  # say-it-right spellings (Jennifer checked)
SR = 24000
LIMIT = 1800  # characters of dialogue per request

def say(t):
    for k, v in PRON.items(): t = t.replace(k, v)
    return t

def synth(turns):
    body = {"input": {"prompt": STYLE, "multiSpeakerMarkup": {"turns": [{"speaker": VOICES[w][0], "text": say(t)} for w, t in turns]}},
            "voice": {"languageCode": "en-GB", "modelName": MODEL, "multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
                {"speakerAlias": n, "speakerId": v} for n, v in VOICES.values()]}},
            "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR}}
    for k in range(6):
        try:
            req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer dummy"})
            raw = base64.b64decode(json.load(urllib.request.urlopen(req, timeout=600))["audioContent"])
            return raw[44:]  # strip the WAV header: 16-bit mono PCM
        except urllib.error.HTTPError as e:
            print("retry", e.code, e.read().decode()[:300], flush=True)
            if e.code in (400, 401, 403): raise
        except Exception as e:
            print("retry", e, flush=True)
        time.sleep(10 * (k + 1))
    raise RuntimeError("Google TTS kept failing")

def chunks(lines):
    out, cur, n = [], [], 0
    for l in lines:
        L = len(l["say"]) + 10
        if cur and n + L > LIMIT: out.append(cur); cur, n = [], 0
        cur.append((l["who"], l["say"])); n += L
    if cur: out.append(cur)
    return out

src, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
d = json.loads(src.read_text())
jobs = [(si, c) for si, seg in enumerate(d["segments"]) for c in chunks(seg["lines"])]
with ThreadPoolExecutor(4) as ex: pcm = list(ex.map(lambda j: synth(j[1]), jobs))
silence = lambda s: b"\0\0" * int(SR * s)
audio, last = [silence(0.6)], None
for (si, _), p in zip(jobs, pcm):
    if last is not None:
        audio.append(silence((3.0 if d["segments"][si]["name"] == "The story" else 1.4) if si != last else 0.35))
    audio.append(p); last = si
audio.append(silence(1.0))
wav = out / "episode.wav"
with wave.open(str(wav), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(b"".join(audio))
mp3 = out / "episode.mp3"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af",
                "highpass=f=70,acompressor=threshold=-22dB:ratio=2:attack=20:release=250,loudnorm=I=-16:TP=-1.5",
                "-ac", "1", "-b:a", "96k", str(mp3)], check=True)
wav.unlink()
secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                            capture_output=True, text=True, check=True).stdout)
d["minutes"] = round(secs / 60, 1)
if src.resolve() != (out / "edition.json").resolve(): (out / "edition.json").write_text(json.dumps(d, indent=1))
print(f"recorded {secs/60:.1f} min in {len(jobs)} chunks")
