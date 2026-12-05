"""Builds the daily page of the game Omická okénka (find the house with the okénko) for one house.

Usage: python3 tools/build_game.py [--house 334] [--date 2026-12-05] [-o play.html] [--okenko 6] [--clue 'Dnes bez nápovědy'] [--dev] [--list]
  --house   the house number to find (č. p. like 334, or ev. č. like ev.74); default: picked from --date
  --date    the day the page is for (default: today); with no --house it also picks the house, the same one every time
  --okenko  the number of the okénko: 'Najdi okénko č. 6' (default 6)
  --clue    the day's clue under it, at the start and in the panel (default 'Dnes bez nápovědy');
            the house number itself is shown only once the game ends
  --dev     devel mode: a panel in the page to switch the house, restart, and show where it is;
            ?house=334 or #house=334 in the URL also sets it
  --list    print the house numbers that can be targets and exit
Needs art/omice-game-map.svg and art/houses.json from tools/draw_winter.py.
"""
import argparse, math, random, datetime, hashlib, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FRAME = (700, 560, 1700, 2360)   # X0, Y0, VW, VH of the winter map (see draw_winter.py)
NEAR = 110                       # a tap this close (map metres) to the house zooms in
SPAN = 300                       # the zoomed-in view shows about this many metres across its shorter side

houses = json.loads((ROOT / 'art' / 'houses.json').read_text())
# a house with several numbers counts for all of them; daily picks are ordinary houses with a č. p.
pool = sorted({n for h in houses if h['kind'] in ('house', 'flats') for n in h['nums'] if not n.startswith('ev.')}, key=lambda n: int(n))
allnums = {n for h in houses for n in h['nums']}

ap = argparse.ArgumentParser()
ap.add_argument('--house'); ap.add_argument('--date'); ap.add_argument('-o', '--out', default=str(ROOT / 'play.html')); ap.add_argument('--list', action='store_true'); ap.add_argument('--dev', action='store_true'); ap.add_argument('--clue'); ap.add_argument('--okenko', default='6')
a = ap.parse_args()
if a.list:
    print(' '.join(pool)); sys.exit()
day = datetime.date.fromisoformat(a.date) if a.date else datetime.date.today()
house = a.house
if house:
    house = house.strip().replace('ev. ', 'ev.').replace('ev ', 'ev.')
    if house not in allnums: sys.exit(f'no house no. {house} on the map; see --list')
else:
    house = pool[int(hashlib.sha256(f'omice-{day.isoformat()}'.encode()).hexdigest(), 16) % len(pool)]

svg = (ROOT / 'art' / 'omice-game-map.svg').read_text()
inner = re.search(r'<svg[^>]*>(.*)</svg>\s*$', svg, re.S).group(1)
# a blur filter is costly on every redraw (and grows with the zoom): fake the soft horizon mist with three pale strokes
inner = re.sub(r'<filter id="soft".*?</filter>', '', inner, flags=re.S)
inner, nsoft = re.subn(r'<path d="([^"]*)" fill="none" stroke="([^"]*)" stroke-width="([\d.]+)" filter="url\(#soft\)"/>',
    lambda m: ''.join(f'<path d="{m[1]}" fill="none" stroke="{m[2]}" stroke-width="{float(m[3]) * k:.0f}" stroke-linecap="round" opacity="{o}"/>' for k, o in ((1.7, .3), (1.2, .45), (.7, .7))), inner)
assert nsoft and 'url(#soft)' not in inner
cfg = {'house': house, 'date': day.isoformat(), 'dateLabel': f'{day.day}. {day.month}. {day.year}', 'frame': FRAME, 'near': NEAR, 'span': SPAN,
       'geo': {'w': 16.428, 'n': 49.183, 'kx': round(111320 * math.cos(math.radians((49.155 + 49.183) / 2)), 3), 'ky': 111200}}   # the projection of tools/prep.py
cfg['okenko'] = a.okenko
if a.clue: cfg['clue'] = a.clue
if a.dev: cfg.update(dev=True, pool=pool)
# snow glints (drawn by the page on a layer of their own over the map): spots on open snow, away from the drawn roads,
# the railway and the streams, and below the forest band at the top; a fixed seed keeps them in place
data = json.loads((ROOT / 'data.json').read_text())
def lines(ls):
    return [((p[i], p[i + 1]), (p[i + 2], p[i + 3])) for p in ls for i in range(0, len(p) - 3, 2)]
KEEP = [(s, 24) for k in ('main', 'res', 'svc', 'platform') for s in lines(data['hw'].get(k, []))] + [(s, 22) for s in lines(data['rail'])] + [(s, 16) for s in lines(data['stream'])]
def seg_d(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; l2 = dx * dx + dy * dy or 1e-9
    t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / l2)); return math.hypot(x - a[0] - dx * t, y - a[1] - dy * t)
rg = random.Random(7); glint = []
while len(glint) < 420:
    x, y = rg.uniform(FRAME[0] + 15, FRAME[0] + FRAME[2] - 15), rg.uniform(FRAME[1] + 300, FRAME[1] + FRAME[3] - 15)
    if all(seg_d(x, y, a, b) > r for (a, b), r in KEEP): glint.append([round(x), round(y)])
cfg['glint'] = glint
hs = [[h['x'], h['y'], h['w'], h['h'], h['kind'], h['nums'], [round(v) for v in h['real']]] for h in houses]
page = (ROOT / 'game.html').read_text()
for k, v in (('__CFG__', json.dumps(cfg, ensure_ascii=False)), ('__HOUSES__', json.dumps(hs, ensure_ascii=False, separators=(',', ':')))):
    assert '</' not in v; page = page.replace(k, v, 1)
page = page.replace('__MAP__', inner, 1)
pathlib.Path(a.out).write_text(page)
print(f'{a.out}: house no. {house} for {day.isoformat()} ({len(page) // 1024} KB){" devel mode" if a.dev else ""}')
