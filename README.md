# Morning Michael and Jennifer (podcast feed)

A daily show for two: two British hosts talk through love and long distance, parenting, the other side,
the unexplained, and a question to talk about tonight. A scheduled Claude run writes, records and publishes it.

- Feed: https://happytrails299.github.io/daily-digest-r8m2w/feed.xml
- `make_edition.py` records `edition.json` as `episode.mp3` with two Kokoro voices (offline).
- `publish_episode.py` adds it to `episodes/` and rewrites `feed.xml`, keeping the newest 14.

The history is replaced on every publish, so old recordings don't pile up.
- `moon_and_card.py` gives the day's moon phase and sign and draws a tarot card.
- `log.md` lists topics already used, so episodes don't repeat; `serial.md` keeps the Saturday story straight.
