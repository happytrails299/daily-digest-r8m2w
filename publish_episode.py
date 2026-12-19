"""Add an episode of Morning Michael and Jennifer to the podcast feed.

    python publish_episode.py SITE_DIR
SITE_DIR holds edition.json and episode.mp3 (made by make_edition.py).
Copies the audio into episodes/, rewrites feed.xml, and keeps the newest 14 episodes.
"""
import email.utils, html, json, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://happytrails299.github.io/daily-digest-r8m2w/"
KEEP = 14
root = Path(__file__).parent
eps = root / "episodes"
eps.mkdir(exist_ok=True)

site = Path(sys.argv[1])
d = json.loads((site / "edition.json").read_text())
stamp = datetime.now(timezone.utc)
slug = stamp.strftime("%Y-%m-%d-%H%M")
shutil.copy(site / "episode.mp3", eps / f"{slug}.mp3")
secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                             str(eps / f"{slug}.mp3")], capture_output=True, text=True, check=True).stdout)
w = d.get("wrap", {})
notes = [w.get("summary") or "In this episode: " + ", ".join(s["name"] for s in d["segments"]) + "."]
for head, key in (("For Michael", "for_michael"), ("For Jennifer", "for_jennifer"), ("Conversation starters", "starters")):
    if w.get(key): notes += ["", head + ":"] + [f"- {q}" for q in w[key]]
links = [f"- {l['label']}: {l['u']}" for s in d["segments"] for l in s.get("links", [])]
if links: notes += ["", "Sources:"] + links
(eps / f"{slug}.json").write_text(json.dumps({
    "title": f"{d['date']}: {d.get('title') or 'Morning Michael and Jennifer'}",
    "notes": "\n".join(notes), "date": email.utils.format_datetime(stamp), "secs": int(secs),
}, indent=1))

# keep the newest KEEP episodes
items = sorted(eps.glob("*.json"), reverse=True)
for old in items[KEEP:]:
    old.unlink(); old.with_suffix(".mp3").unlink(missing_ok=True)
items = items[:KEEP]

def e(s): return html.escape(s, quote=True)
entries = []
for j in items:
    m = json.loads(j.read_text()); mp3 = j.with_suffix(".mp3")
    url = BASE + "episodes/" + mp3.name
    entries.append(f"""  <item>
   <title>{e(m['title'])}</title>
   <description>{e(m['notes'])}</description>
   <pubDate>{m['date']}</pubDate>
   <guid isPermaLink="false">{e(mp3.stem)}</guid>
   <enclosure url="{url}" length="{mp3.stat().st_size}" type="audio/mpeg"/>
   <itunes:duration>{m['secs']}</itunes:duration>
   <itunes:explicit>false</itunes:explicit>
  </item>""")
(root / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
 <channel>
  <title>Morning Michael and Jennifer</title>
  <link>{BASE}</link>
  <description>A daily show for two people in two cities: love and long distance, parenting, the other side, the unexplained, and something to talk about tonight.</description>
  <language>en-gb</language>
  <itunes:author>Morning Michael and Jennifer</itunes:author>
  <itunes:image href="{BASE}cover.png"/>
  <itunes:explicit>false</itunes:explicit>
  <itunes:category text="Society &amp; Culture"><itunes:category text="Relationships"/></itunes:category>
{chr(10).join(entries)}
 </channel>
</rss>
""")
print(f"published {slug}: {secs/60:.1f} min; {len(items)} episodes in feed")
