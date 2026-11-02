# Swish tournaments near me

A read-only, distance-sorted view of the public tournament and league listings on
swishtournaments.com. Built because their web listing has no radius filter and the
mobile app is slow.

- `index.html` — the whole app, no build step, no dependencies
- `data.json` — events pulled from Swish's public listing endpoint
- `scripts/build.py` — regenerates `data.json` (listing scrape + Nominatim geocode, cached)

Data is public listing text: title, city/state, dates, price, player count, and the
link back to the Swish registration page. Nothing is re-hosted. Registration and
payment stay on Swish.

Refresh: `python3 scripts/build.py` (writes `data.json` next to it; copy to root).
