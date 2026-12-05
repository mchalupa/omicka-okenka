# Find it in Omice

A hot-and-cold guessing game on a cartoon map of the village of Omice (Brno-venkov), drawn from OpenStreetMap data (© OpenStreetMap contributors, ODbL).

- `template.html` – the game (HTML/CSS/JS), with a `__DATA__` placeholder
- `data.json` – map data in local metres, produced by `tools/prep.py` from an Overpass export
- `index.html` – built page: `python3 tools/build.py`

## Omická okénka – the daily game (winter picture map)

- `tools/draw_winter.py` – draws the winter picture map. Besides `art/omice-map-winter.svg` it writes `art/omice-game-map.svg` (the same map with a second, zoomed-in layer where every numbered house has its own sprite) and `art/houses.json` (those sprites with their house numbers).
- `game.html` – the game page template (`__MAP__`, `__HOUSES__`, `__CFG__` placeholders).
- `python3 tools/build_game.py --house 334 --date 2026-12-05 --okenko 6 --clue 'Dnes bez nápovědy' -o play.html` builds the page for one house: the start says 'Najdi okénko č. 6' and the clue; the house number is shown only at the end. Without `--house` the house is picked from the date (the same date always gives the same house); `--list` prints the possible numbers.

Play: tap where you think the okénko (its house) is. The tap says how warm you are; within 110 m the map zooms in and shows every house. Tap houses until you hit the right one; wrong ones show their number.

Deployment: `.github/workflows/pages.yml` builds the page (now in devel mode, `--dev`) on every push to `master` and each night after midnight Prague time, and puts it on the `gh-pages` branch, which GitHub Pages serves.
