"""Today's moon and a tarot card, for the opening of the show.

    python moon_and_card.py
Prints the moon's phase, illumination and zodiac sign (US Central morning), the next new and full moons,
and one genuinely random card from a 78-card tarot deck, upright or reversed.
"""
import math, random
from datetime import datetime, timedelta, timezone
import ephem

SIGNS = "Aries Taurus Gemini Cancer Leo Virgo Libra Scorpio Sagittarius Capricorn Aquarius Pisces".split()
when = ephem.Date(datetime.now(timezone.utc))
moon, sun = ephem.Moon(when), ephem.Sun(when)
mlon = math.degrees(ephem.Ecliptic(moon).lon)
elong = (mlon - math.degrees(ephem.Ecliptic(sun).lon)) % 360
names = ["New moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full moon", "Waning gibbous", "Last quarter", "Waning crescent"]
phase = names[int(((elong + 22.5) % 360) // 45)]
central = lambda d: (ephem.Date(d).datetime() - timedelta(hours=6)).strftime("%A %-d %B")
print(f"Moon: {phase}, {moon.phase:.0f}% lit, in {SIGNS[int(mlon // 30)]}")
print(f"Next new moon: {central(ephem.next_new_moon(when))}; next full moon: {central(ephem.next_full_moon(when))}")

major = ["The Fool", "The Magician", "The High Priestess", "The Empress", "The Emperor", "The Hierophant", "The Lovers",
         "The Chariot", "Strength", "The Hermit", "Wheel of Fortune", "Justice", "The Hanged Man", "Death", "Temperance",
         "The Devil", "The Tower", "The Star", "The Moon", "The Sun", "Judgement", "The World"]
ranks = ["Ace", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Page", "Knight", "Queen", "King"]
deck = major + [f"{r} of {s}" for s in ("Cups", "Pentacles", "Swords", "Wands") for r in ranks]
rng = random.SystemRandom()
print(f"Card: {rng.choice(deck)}{' (reversed)' if rng.random() < 0.3 else ''}")
