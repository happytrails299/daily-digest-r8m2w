"""Turn edition.json into episode.mp3 with Google's Gemini voices (two alternating host pairs: Carmen = Kore and Cole = Schedar, British; Emma = Achernar and George = Algieba, British).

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
# Two host pairs, alternating daily from Sunday 27 Dec 2026 (Jennifer's choice). edition.json "hosts": "mc" or "eg";
# if missing, the date decides: days since 2026-12-27 even -> "mc" (Carmen and Captain Mike), odd -> "eg" (Emma and George).
PAIRS = {
    "mc": {"voices": {"A": ("Carmen", "Kore"), "B": ("Cole", "Schedar")}, "lang": "en-GB",
           "style": ("A warm, relaxed British morning podcast. Carmen and Cole are co-hosts and old friends. Carmen is a bright, warm, energetic woman "
                     "in her forties, a salsa dancer at heart: quick, playful, a little dramatic in the best way, expressive, with a big laugh and real heart. "
                     "Cole is a former army captain in his mid-forties: quiet and even, with a youthful, relaxed warmth, never gruff or old-sounding. He "
                     "doesn't say much, but when he gets going he's thoughtful and sharp. Dry, understated humour, and he laughs easily at himself. When "
                     "they tell a story, it's warm and lyrical, like a fairy tale read aloud by the fire. Natural conversation, never announcer-like.")},
    "tale": {"voices": {"A": ("Narrator", "Erinome"), "B": ("Wolf", "Algenib")}, "lang": "en-GB", "model": "gemini-2.5-pro-tts", "limit": 1000,
             "style": ("A folkloric fantasy legend read aloud. The Narrator speaks in a soft, standard southern English accent (Received Pronunciation), "
                       "like a BBC audiobook narrator, NOT Irish, NOT Scottish: a wise Maya healer of seventy telling a sacred story, low, soft, serious and grounded, "
                       "with great depth and calm, never chipper or bright. Keep a steady, fairly brisk storytelling pace throughout, like a seasoned audiobook narrator: no long pauses, no dragging; ease off only slightly for the most sacred lines. "
                       "The Wolf has a very deep, resonant bass voice, warm and gentle, full of ancient authority and calm, grave and wise with only the faintest quiet amusement, "
                       "never menacing; he speaks at a natural, even conversational pace, never slow or drawn out.")},
    "tale_dog": {"voices": {"A": ("Narrator", "Erinome"), "B": ("Dog", "Leda")}, "lang": "en-GB", "model": "gemini-2.5-pro-tts", "limit": 1000,
             "style": ("A folkloric fantasy legend read aloud. The Narrator speaks in a soft, standard southern English accent (Received Pronunciation), "
                       "like a BBC audiobook narrator, NOT Irish, NOT Scottish: a wise Maya healer of seventy telling a sacred story, low, soft, serious and grounded, "
                       "with great depth and calm, never chipper. Keep a steady, fairly brisk storytelling pace: no long pauses. "
                       "Maya words: say Lu'um smoothly as one soft word, LOO-oom, with only a tiny catch in the middle; Kanan is kah-NAHN; ts'ono'ot is tsoh-NOH-ot; Itzel is eet-SELL; Ixchel is eesh-CHEL. The Dog is a small, devoted little dog speaking mind to mind: a quick, bright, eager voice, adoring and warm but insistent, "
                       "a little breathless and impatient, gently funny, never shrill.")},
    "eg": {"voices": {"A": ("Emma", "Achernar"), "B": ("George", "Algieba")}, "lang": "en-GB",
           "style": ("A warm, relaxed British morning podcast. Emma and George are co-hosts and old friends: she is quick, bright and wry; "
                     "he is calm, steady and fond, with a dry sense of humour. They chat naturally, with real warmth, light teasing, little laughs "
                     "and a smile in the voice. When the moment is tender, they slow down and soften. Natural conversational pace, not rushed, "
                     "never announcer-like.")},
}
VOICES, STYLE, LANG = PAIRS["eg"]["voices"], PAIRS["eg"]["style"], PAIRS["eg"]["lang"]

def pick_pair(d):
    # Emma and George host every day (Jennifer, 27 Dec 2026). The "mc" pair is kept only for an explicit "hosts": "mc".
    h = d.get("hosts")
    return h if h in PAIRS else "eg"
PRON = {"Thich Nhat Hanh": "Tick Nyat Hahn", "Beso": "Bay-so", "beso": "bay-so", "Ek'": "Ek", "cuetlachtli": "kwet-latch-tlee", "Ixchel": "Eesh-chel", "sacbe": "sak-bay"}  # say-it-right spellings
SR = 24000
LIMIT = 1800  # characters of dialogue per request

def say(t):
    for k, v in PRON.items(): t = t.replace(k, v)
    return t

def synth(turns):
    body = {"input": {"prompt": STYLE, "multiSpeakerMarkup": {"turns": [{"speaker": VOICES[w][0], "text": say(t)} for w, t in turns]}},
            "voice": {"languageCode": LANG, "modelName": MODEL, "multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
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
pair = pick_pair(d); d["hosts"] = pair
VOICES, STYLE, LANG = PAIRS[pair]["voices"], PAIRS[pair]["style"], PAIRS[pair]["lang"]
MODEL = PAIRS[pair].get("model", MODEL)
LIMIT = PAIRS[pair].get("limit", LIMIT)
print("hosts:", pair, flush=True)
jobs = [(si, c) for si, seg in enumerate(d["segments"]) for c in chunks(seg["lines"])]
def smooth(p):
    # Trim any noise burst before the first word and fade each chunk in and out, so the joins are clean.
    import array
    a = array.array("h", p)
    thr = 400; i = 0
    while i < len(a) and abs(a[i]) < thr: i += 1
    i = max(0, i - int(SR * 0.08)); a = a[i:]
    f = int(SR * 0.03)
    for k in range(min(f, len(a))):
        a[k] = int(a[k] * k / f); a[-1 - k] = int(a[-1 - k] * k / f)
    return a.tobytes()
def checked(turns):
    # Re-record a chunk if its pace suggests the voice skipped or garbled words (about 2.3 words a second is normal).
    words = sum(len(t.split()) for _, t in turns)
    best = None
    for k in range(4):
        p = synth(turns); wps = words / (len(p) / (2 * SR))
        print(f"chunk {words} words, {len(p)/(2*SR):.0f}s, {wps:.2f} w/s", flush=True)
        if 1.7 <= wps <= 3.2: return smooth(p)
        if best is None or abs(wps - 2.4) < best[0]: best = (abs(wps - 2.4), p)
    print("WARNING: chunk pace still off after retries", flush=True)
    return smooth(best[1])
with ThreadPoolExecutor(4) as ex: pcm = list(ex.map(lambda j: checked(j[1]), jobs))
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
