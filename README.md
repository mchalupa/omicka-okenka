# Find it in Omice

A hot-and-cold guessing game on a cartoon map of the village of Omice (Brno-venkov), drawn from OpenStreetMap data (© OpenStreetMap contributors, ODbL).

- `template.html` – the game (HTML/CSS/JS), with a `__DATA__` placeholder
- `data.json` – map data in local metres, produced by `tools/prep.py` from an Overpass export
- `index.html` – built page: `python3 tools/build.py`
