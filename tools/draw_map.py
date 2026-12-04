"""Draws a flat, pictorial cartoon map of Omice as SVG from data.json.

Usage: python3 tools/draw_map.py  ->  art/omice-map.svg
Coordinates are local metres (x east, y south) as produced by tools/prep.py.
"""
import json, math, pathlib, random

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = json.loads((ROOT / 'data.json').read_text())
X0, Y0, VW, VH = 700, 560, 1700, 2360      # crop window in metres
PX = 1.0                                     # output pixels per metre
rnd = random.Random(11)

# ---------- palette (flat, after the reference) ----------
SKY, SKY2 = '#cfe9f0', '#e6f4f4'
GROUND = '#d6e27c'
FIELDS = ['#e4e690', '#cfe07a', '#c2d96c', '#dde7a0']
MEADOW, GARDEN, FOREST_BASE = '#bcd96c', '#c5de78', '#a9d36e'
WATER, WATER2, WATER_EDGE = '#3f7fc2', '#5b9ad6', '#f4f8ef'
ROAD, ROAD_EDGE = '#9c9e99', '#eef2d6'
TREE_DARK, TREE_MID, TREE_LIGHT, TREE_YEL = '#2f7f45', '#46a051', '#8ccb57', '#b6d856'
TRUNK = '#8a5a3a'
ROOFS = ['#2f6b3a', '#3c7d44', '#27583a', '#2f6b3a', '#b4543a']
WALLS = ['#cfe6a6', '#a8d389', '#e9f0c6', '#bde0b0', '#d9ebb5']
WIN = '#2b5a32'

# ---------- geometry helpers ----------
def pairs(a): return [(a[i], a[i + 1]) for i in range(0, len(a), 2)]
def chaikin(p, it=2, closed=False):
    for _ in range(it):
        if len(p) < 3: return p
        q = [] if closed else [p[0]]
        n = len(p) if closed else len(p) - 1
        for i in range(n):
            a, b = p[i], p[(i + 1) % len(p)]
            q += [(a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75)]
        if not closed: q.append(p[-1])
        p = q
    return p
def d_of(p, closed=False):
    s = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in p)
    return s + ('Z' if closed else '')
def pip(x, y, p):
    c = False
    for i in range(len(p)):
        x1, y1 = p[i - 1]; x2, y2 = p[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c
def inview(x, y, m=0): return X0 - m <= x <= X0 + VW + m and Y0 - m <= y <= Y0 + VH + m
def scatter(poly, step, jitter):
    xs = [q[0] for q in poly]; ys = [q[1] for q in poly]; out = []
    y = min(ys)
    while y < max(ys):
        x = min(xs) + (rnd.random() * step)
        while x < max(xs):
            px, py = x + rnd.uniform(-jitter, jitter), y + rnd.uniform(-jitter, jitter)
            if pip(px, py, poly) and inview(px, py): out.append((px, py))
            x += step
        y += step * .85
    return out
def polyline_points(p, every):
    out = []; carry = 0
    for (ax, ay), (bx, by) in zip(p, p[1:]):
        L = math.hypot(bx - ax, by - ay); t = carry
        while t < L:
            out.append((ax + (bx - ax) * t / L, ay + (by - ay) * t / L, math.atan2(by - ay, bx - ax))); t += every
        carry = t - L
    return out

flat, sprites = [], []          # flat ground layers; upright things sorted by base y
def add(y, svg): sprites.append((y, svg))

# ---------- ground: fields, meadows, forests, gardens ----------
L = D['land']
for i, f in enumerate(L.get('farm', [])):
    p = chaikin(pairs(f), 2, True)
    flat.append(f'<path d="{d_of(p, True)}" fill="{FIELDS[i % 4]}"/>')
for k, col in [('meadow', MEADOW), ('grass', MEADOW), ('wet', '#b5dcb0'), ('rec', '#b2d66a'), ('orchard', GARDEN),
               ('garden', GARDEN), ('allot', '#cfe08a'), ('forest', FOREST_BASE), ('scrub', FOREST_BASE)]:
    for f in L.get(k, []):
        flat.append(f'<path d="{d_of(chaikin(pairs(f), 2, True), True)}" fill="{col}"/>')
for f in L.get('cem', []):
    p = chaikin(pairs(f), 1, True)
    flat.append(f'<path d="{d_of(p, True)}" fill="#b9d690" stroke="#eef2d6" stroke-width="3"/>')
    for x, y in scatter(pairs(f), 16, 2):
        add(y, f'<path d="M{x:.1f} {y-11:.1f}v11M{x-4:.1f} {y-7.5:.1f}h8" stroke="#7f8f72" stroke-width="2.4"/>')
for f in L.get('quarry', []):
    p = chaikin(pairs(f), 2, True)
    flat.append(f'<path d="{d_of(p, True)}" fill="#e2d2ae"/>')
    for x, y in scatter(pairs(f), 52, 10):
        w = rnd.uniform(30, 46)
        add(y, f'<path d="M{x-w/2:.1f} {y:.1f}l{w*.2:.1f} {-w*.55:.1f}l{w*.25:.1f} {w*.12:.1f}l{w*.2:.1f} {-w*.3:.1f}l{w*.35:.1f} {w*.73:.1f}z" fill="#bda98a"/>'
               f'<path d="M{x:.1f} {y-w*.43:.1f}l{w*.2:.1f} {-w*.3:.1f}l{w*.3:.1f} {w*.73:.1f}h{-w*.3:.1f}z" fill="#a8946f"/>')
for f in L.get('pitch', []):
    p = pairs(f)
    flat.append(f'<path d="{d_of(p, True)}" fill="#d4865a" stroke="#f4f8ef" stroke-width="1.5"/>')
for f in L.get('play', []):
    flat.append(f'<path d="{d_of(pairs(f), True)}" fill="#f2df8a"/>')

# wheat stalks on a few fields
for i, f in enumerate(L.get('farm', [])):
    if i % 3: continue
    for x, y in scatter(pairs(f), 44, 10):
        c = '#c9a64a' if rnd.random() < .6 else '#d9bb5a'
        add(y, f'<g transform="translate({x:.1f} {y:.1f}) scale(2) translate({-x:.1f} {-y:.1f})" stroke="{c}" stroke-width="1.2" fill="{c}"><path d="M{x:.1f} {y:.1f}v-11"/>'
               + ''.join(f'<ellipse cx="{x+s*1.6:.1f}" cy="{y-5-j*2.2:.1f}" rx="1.4" ry=".8" transform="rotate({s*-35} {x+s*1.6:.1f} {y-5-j*2.2:.1f})" stroke="none"/>' for j in range(3) for s in (-1, 1))
               + f'<ellipse cx="{x:.1f}" cy="{y-12:.1f}" rx=".8" ry="1.5" stroke="none"/></g>')

# ---------- water ----------
streams = [chaikin(pairs(s), 3) for s in D['stream']]
flat.append(''.join(f'<path d="{d_of(s)}" fill="none" stroke="{WATER_EDGE}" stroke-width="24" stroke-linecap="round" stroke-linejoin="round"/>' for s in streams))
flat.append(''.join(f'<path d="{d_of(s)}" fill="none" stroke="{WATER}" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"/>' for s in streams))
ponds = [chaikin(pairs(w), 3, True) for w in D['water']]
flat.append(''.join(f'<path d="{d_of(p, True)}" fill="{WATER}" stroke="{WATER_EDGE}" stroke-width="8"/>' for p in ponds))
flat.append(''.join(f'<path d="{d_of(p, True)}" fill="{WATER2}" transform="translate(0 0)" opacity=".0"/>' for p in ponds))
for p in ponds:   # little white wave marks
    xs = [q[0] for q in p]; ys = [q[1] for q in p]
    if max(xs) - min(xs) < 40: continue
    for x, y in scatter(p, 38, 6):
        if pip(x - 8, y, p) and pip(x + 8, y, p):
            flat.append(f'<path d="M{x-8:.1f} {y:.1f}q2-3 4 0t4 0t4 0t4 0" fill="none" stroke="#eaf4fb" stroke-width="1.6" stroke-linecap="round"/>')

# ---------- trees along streams ----------
for s in streams:
    for x, y, a in polyline_points(s, 62):
        side = 1 if rnd.random() < .5 else -1
        tx, ty = x - math.sin(a) * 24 * side, y + math.cos(a) * 24 * side
        if inview(tx, ty): sprites.append((ty, ('tree', tx, ty, rnd.uniform(28, 36))))

# ---------- hedgerows along field tracks, and small tree clumps in open country ----------
for a in D['hw'].get('track', []):
    for x, y, ang in polyline_points(chaikin(pairs(a), 2), 85):
        if rnd.random() < .45:
            tx, ty = x - math.sin(ang) * 12, y + math.cos(ang) * 12
            if inview(tx, ty): sprites.append((ty, ('tree', tx, ty, rnd.uniform(24, 32))))
for _ in range(16):
    cx_, cy_ = rnd.uniform(X0 + 80, X0 + VW - 80), rnd.uniform(Y0 + 320, Y0 + VH - 80)
    if any(math.hypot(cx_ - b[1], cy_ - b[2]) < 160 for b in D['b']): continue
    for _ in range(rnd.randint(3, 6)):
        tx, ty = cx_ + rnd.uniform(-40, 40), cy_ + rnd.uniform(-25, 25)
        sprites.append((ty, ('pine' if rnd.random() < .4 else 'tree', tx, ty, rnd.uniform(28, 38))))

# ---------- roads & rail ----------
H = D['hw']
def roads(key, it=3): return [chaikin(pairs(a), it) for a in H.get(key, [])]
lines = lambda ps, attr: ''.join(f'<path d="{d_of(p)}" fill="none" stroke-linejoin="round" {attr if "linecap" in attr else attr + " stroke-linecap=\"round\""}/>' for p in ps)
trk = roads('track')
flat.append(lines(trk, 'stroke="#efe6b0" stroke-width="8"'))
rail = [chaikin(pairs(a), 3) for a in D['rail']]
flat.append(lines(rail, 'stroke="#eef2d6" stroke-width="22"'))
flat.append(lines(rail, 'stroke="#8a7a66" stroke-width="16" stroke-dasharray="3 6" stroke-linecap="butt"'))
flat.append(lines(rail, 'stroke="#6b5c4c" stroke-width="3.5"'))
svc, res, main = roads('svc'), roads('res'), roads('main')
flat.append(lines(svc, f'stroke="{ROAD_EDGE}" stroke-width="16"') + lines(res, f'stroke="{ROAD_EDGE}" stroke-width="27"') + lines(main, f'stroke="{ROAD_EDGE}" stroke-width="34"'))
flat.append(lines(svc, f'stroke="{ROAD}" stroke-width="10"') + lines(res, f'stroke="{ROAD}" stroke-width="20"') + lines(main, f'stroke="{ROAD}" stroke-width="26"'))
flat.append(lines(res + main, 'stroke="#ffffff" stroke-width="2.4" stroke-dasharray="11 11" stroke-linecap="butt"'))

# ---------- sprites: trees ----------
def tree_svg(x, y, h, kind):
    if kind == 'pine':
        c = rnd.choice([TREE_DARK, TREE_MID, TREE_DARK, '#5a9f3c', TREE_YEL])
        w = h * .5
        return (f'<rect x="{x-.9:.1f}" y="{y-h*.2:.1f}" width="1.8" height="{h*.2:.1f}" fill="{TRUNK}"/>'
                f'<path d="M{x:.1f} {y-h:.1f}L{x+w/2:.1f} {y-h*.18:.1f}H{x-w/2:.1f}z" fill="{c}"/>'
                f'<path d="M{x:.1f} {y-h:.1f}L{x+w/2:.1f} {y-h*.18:.1f}H{x:.1f}z" fill="#000" opacity=".08"/>')
    c = rnd.choice([TREE_LIGHT, '#9dd16a', '#7fc052', TREE_LIGHT])
    r = h * .3
    return (f'<rect x="{x-1:.1f}" y="{y-h*.5:.1f}" width="2" height="{h*.5:.1f}" fill="{TRUNK}"/>'
            f'<circle cx="{x:.1f}" cy="{y-h*.62:.1f}" r="{r:.1f}" fill="{c}"/>'
            f'<path d="M{x:.1f} {y-h*.62-r:.1f}a{r:.1f} {r:.1f} 0 0 1 0 {2*r:.1f}z" fill="#000" opacity=".07"/>')
for x, y, s in D['trees']:
    if inview(x, y) and rnd.random() < .45: sprites.append((y, ('pine', x + rnd.uniform(-6, 6), y, rnd.uniform(32, 44))))
for f in L.get('garden', []) + L.get('orchard', []) + L.get('rec', []):
    for x, y in scatter(pairs(f), 44, 12):
        if rnd.random() < .5: sprites.append((y, ('tree', x, y, rnd.uniform(26, 34))))

# ---------- landmarks ----------
POI = {p[1]: (p[3], p[4]) for p in D['poi']}
def church(x, y):
    return (f'<ellipse cx="{x:.1f}" cy="{y+1:.1f}" rx="30" ry="4" fill="#5d7f2e" opacity=".25"/>'
            f'<rect x="{x-4:.1f}" y="{y-24:.1f}" width="34" height="24" fill="#e9f0c6"/><path d="M{x-6:.1f} {y-24:.1f}L{x+2:.1f} {y-36:.1f}H{x+26:.1f}L{x+32:.1f} {y-24:.1f}z" fill="#b4543a"/>'
            + ''.join(f'<path d="M{x+3+i*9:.1f} {y-8:.1f}v-8a2.2 2.2 0 0 1 4.4 0v8z" fill="{WIN}"/>' for i in range(3))
            + f'<rect x="{x-20:.1f}" y="{y-52:.1f}" width="18" height="52" fill="#f4f6dc"/><rect x="{x-11:.1f}" y="{y-52:.1f}" width="9" height="52" fill="#000" opacity=".06"/>'
            f'<path d="M{x-22:.1f} {y-52:.1f}L{x-11:.1f} {y-80:.1f}L{x:.1f} {y-52:.1f}z" fill="{ROOFS[0]}"/><path d="M{x-11:.1f} {y-80:.1f}v-9M{x-14.5:.1f} {y-85.5:.1f}h7" stroke="#c9a64a" stroke-width="2"/>'
            f'<circle cx="{x-11:.1f}" cy="{y-42:.1f}" r="4" fill="#f2df8a" stroke="{WIN}" stroke-width="1.4"/><path d="M{x-14:.1f} {y:.1f}v-12a3 3 0 0 1 6 0v12z" fill="{WIN}"/>')
def townhall(x, y):
    return (f'<ellipse cx="{x:.1f}" cy="{y+1:.1f}" rx="26" ry="3.5" fill="#5d7f2e" opacity=".25"/>'
            f'<rect x="{x-22:.1f}" y="{y-30:.1f}" width="44" height="30" fill="#f1e6b8"/><path d="M{x-25:.1f} {y-30:.1f}L{x-18:.1f} {y-40:.1f}H{x+18:.1f}L{x+25:.1f} {y-30:.1f}z" fill="#b4543a"/>'
            + ''.join(f'<rect x="{x-17+i*10:.1f}" y="{y-25:.1f}" width="5" height="7" fill="{WIN}"/>' for i in range(4))
            + f'<path d="M{x-4:.1f} {y:.1f}v-11h8v11z" fill="{WIN}"/><path d="M{x:.1f} {y-40:.1f}v-16" stroke="#6b5c4c" stroke-width="1.4"/>'
            f'<path d="M{x:.1f} {y-56:.1f}h11v2.7h-11z" fill="#fff"/><path d="M{x:.1f} {y-53.3:.1f}h11v2.7h-11z" fill="#d23b33"/><path d="M{x:.1f} {y-56:.1f}l5.5 2.7l-5.5 2.7z" fill="#2c5aa0"/>')
def firestation(x, y):
    return (f'<ellipse cx="{x:.1f}" cy="{y+1:.1f}" rx="24" ry="3.5" fill="#5d7f2e" opacity=".25"/>'
            f'<rect x="{x-20:.1f}" y="{y-22:.1f}" width="32" height="22" fill="#e9f0c6"/><path d="M{x-22:.1f} {y-22:.1f}L{x-4:.1f} {y-34:.1f}L{x+14:.1f} {y-22:.1f}z" fill="{ROOFS[2]}"/>'
            f'<path d="M{x-14:.1f} {y:.1f}v-14a6 6 0 0 1 12 0v14z" fill="#d23b33"/><path d="M{x-14:.1f} {y-8:.1f}h12M{x-14:.1f} {y-4:.1f}h12" stroke="#a52d27" stroke-width="1"/>'
            f'<rect x="{x+12:.1f}" y="{y-44:.1f}" width="10" height="44" fill="#cfe6a6"/><path d="M{x+10:.1f} {y-44:.1f}L{x+17:.1f} {y-54:.1f}L{x+24:.1f} {y-44:.1f}z" fill="#d23b33"/>'
            f'<rect x="{x+15:.1f}" y="{y-38:.1f}" width="4" height="6" fill="{WIN}"/>')
def sokolovna(x, y):
    return (f'<ellipse cx="{x:.1f}" cy="{y+1:.1f}" rx="32" ry="4" fill="#5d7f2e" opacity=".25"/>'
            f'<rect x="{x-28:.1f}" y="{y-26:.1f}" width="56" height="26" fill="#f1e6b8"/><path d="M{x-31:.1f} {y-26:.1f}Q{x:.1f} {y-48:.1f} {x+31:.1f} {y-26:.1f}z" fill="{ROOFS[1]}"/>'
            + ''.join(f'<path d="M{x-22+i*11:.1f} {y-8:.1f}v-9a2.5 2.5 0 0 1 5 0v9z" fill="{WIN}"/>' for i in range(5))
            + f'<rect x="{x-12:.1f}" y="{y-40:.1f}" width="24" height="7" rx="2" fill="#d23b33"/><text x="{x:.1f}" y="{y-34.6:.1f}" font-size="5.6" text-anchor="middle" fill="#fff" font-family="Fredoka,Nunito,sans-serif" font-weight="700">SOKOL</text>')
def halt(x, y):
    return (f'<rect x="{x-16:.1f}" y="{y-4:.1f}" width="32" height="4" fill="#cfc6b4"/><rect x="{x-10:.1f}" y="{y-18:.1f}" width="2" height="14" fill="#6b5c4c"/><rect x="{x+8:.1f}" y="{y-18:.1f}" width="2" height="14" fill="#6b5c4c"/>'
            f'<path d="M{x-14:.1f} {y-17:.1f}L{x-6:.1f} {y-24:.1f}H{x+14:.1f}V{y-17:.1f}z" fill="{ROOFS[0]}"/><rect x="{x-6:.1f}" y="{y-34:.1f}" width="14" height="7" rx="1.5" fill="#fff"/><text x="{x+1:.1f}" y="{y-28.8:.1f}" font-size="5.2" text-anchor="middle" fill="{WIN}" font-family="Fredoka,Nunito,sans-serif" font-weight="700">Omice</text>')
def train(x, y):
    cars = ''
    for i, c in enumerate(['#d23b33', '#f2c94c', '#f2c94c']):
        cx = x - 36 + i * 25
        cars += (f'<rect x="{cx:.1f}" y="{y-16:.1f}" width="23" height="14" rx="3" fill="{c}"/>'
                 + ''.join(f'<rect x="{cx+3+j*6.5:.1f}" y="{y-13:.1f}" width="4" height="5" rx="1" fill="#cfe9f0"/>' for j in range(3))
                 + f'<circle cx="{cx+5:.1f}" cy="{y-1.5:.1f}" r="2.3" fill="#3d3a35"/><circle cx="{cx+18:.1f}" cy="{y-1.5:.1f}" r="2.3" fill="#3d3a35"/>')
    return cars + f'<path d="M{x-10:.1f} {y-16:.1f}v-6M{x-14:.1f} {y-22:.1f}h8" stroke="#3d3a35" stroke-width="1.2"/>'
def kiosk(x, y):
    return (f'<rect x="{x-9:.1f}" y="{y-12:.1f}" width="18" height="12" fill="#e9f0c6"/><path d="M{x-12:.1f} {y-12:.1f}h24l-3-5h-18z" fill="#d23b33"/>'
            f'<path d="M{x-12:.1f} {y-12:.1f}h4l-1-5h-0zM{x-4:.1f} {y-12:.1f}h4l-.5-5h-3zM{x+4:.1f} {y-12:.1f}h4l-1-5h-2.6z" fill="#fff"/><rect x="{x-6:.1f}" y="{y-9:.1f}" width="12" height="5" fill="{WIN}"/>'
            f'<path d="M{x+16:.1f} {y:.1f}v-12" stroke="#6b5c4c" stroke-width="1.2"/><path d="M{x+8:.1f} {y-12:.1f}a8 4 0 0 1 16 0z" fill="#f2c94c"/>')
def playground(x, y):
    return (f'<path d="M{x-10:.1f} {y:.1f}L{x-6:.1f} {y-14:.1f}L{x-2:.1f} {y:.1f}M{x+6:.1f} {y:.1f}L{x+10:.1f} {y-14:.1f}L{x+14:.1f} {y:.1f}M{x-7:.1f} {y-14:.1f}h18" stroke="#d23b33" stroke-width="1.8" fill="none"/>'
            f'<path d="M{x:.1f} {y-14:.1f}v9M{x+4:.1f} {y-14:.1f}v9" stroke="#6b5c4c" stroke-width=".8"/><rect x="{x-1:.1f}" y="{y-5:.1f}" width="6" height="1.6" fill="#2c5aa0"/>')
def fish(x, y):
    return (f'<g transform="translate({x:.1f} {y:.1f})"><path d="M-18 0q14-12 30 0q-16 12-30 0z" fill="#b6d856"/><path d="M12 0l9-7v14z" fill="#b6d856"/><path d="M-6-8q4-4 10 0z" fill="#8cb83e"/>'
            f'<circle cx="-11" cy="-1.5" r="1.6" fill="#2b5a32"/><path d="M-4-5q3 5 0 10" stroke="#8cb83e" stroke-width="1.2" fill="none"/></g>')

LANDMARKS = [('Kostel sv. Jakuba', church, (0, 14)), ('Obecní úřad', townhall, (-75, -6)), ('Hasičská zbrojnice', firestation, (0, 8)),
             ('Sokolovna', sokolovna, (0, 10)), ('Zastávka Omice', halt, (8, -2)), ('Občerstvení U přejezdu', kiosk, (0, 6)),
             ('Dětské hřiště', playground, (70, 34))]
lm_pts = []
for name, fn, (dx, dy) in LANDMARKS:
    x, y = POI[name]; x += dx; y += dy
    add(y, f'<g transform="translate({x:.1f} {y:.1f}) scale(1.9) translate({-x:.1f} {-y:.1f})">{fn(x, y)}</g>'); lm_pts.append((x, y))
# train on the line near the halt, side view (like the reference's cars)
sx, sy = POI['Zastávka Omice']
best = min(((math.hypot(px - sx, py - sy), px, py) for r in rail for px, py in r))
tx_, ty_ = best[1] + 55, best[2] + 10
add(ty_, f'<g transform="translate({tx_:.1f} {ty_:.1f}) scale(1.9) translate({-tx_:.1f} {-ty_:.1f})">{train(tx_, ty_)}</g>')
px, py = POI['Velký rybník']
flat.append(f'<g transform="translate({px+10:.1f} {py+4:.1f}) scale(1.8) translate({-px-10:.1f} {-py-4:.1f})">{fish(px + 10, py + 4)}</g>')

# ---------- houses: building footprints grouped into upright house icons ----------
cells = {}
for b in D['b']:
    a = pairs(b[1:]); cx = sum(p[0] for p in a) / len(a); cy = sum(p[1] for p in a) / len(a)
    A = abs(sum(a[i - 1][0] * a[i][1] - a[i][0] * a[i - 1][1] for i in range(len(a)))) / 2
    if b[0] == 'church' or not inview(cx, cy): continue
    k = (int(cx // 52), int(cy // 52))
    c = cells.setdefault(k, [0, 0, 0, 0, 0]); c[0] += cx * A; c[1] += cy * A; c[2] += A; c[3] += 1; c[4] += (b[0] == 'barn')
def house(x, y, w, style, wall, roof):
    h = w * .7
    s = f'<ellipse cx="{x:.1f}" cy="{y+.8:.1f}" rx="{w*.62:.1f}" ry="{w*.1:.1f}" fill="#5d7f2e" opacity=".22"/>'
    if style == 0:      # gable
        s += (f'<rect x="{x-w/2:.1f}" y="{y-h:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{wall}"/>'
              f'<path d="M{x-w/2-1.5:.1f} {y-h:.1f}L{x:.1f} {y-h-w*.55:.1f}L{x+w/2+1.5:.1f} {y-h:.1f}z" fill="{roof}"/>'
              f'<rect x="{x-w*.3:.1f}" y="{y-h*.7:.1f}" width="{w*.22:.1f}" height="{w*.22:.1f}" fill="{WIN}"/><rect x="{x+w*.08:.1f}" y="{y-h*.55:.1f}" width="{w*.2:.1f}" height="{h*.55:.1f}" fill="{WIN}"/>')
    elif style == 1:    # long house, hipped roof
        W = w * 1.35
        s += (f'<rect x="{x-W/2:.1f}" y="{y-h:.1f}" width="{W:.1f}" height="{h:.1f}" fill="{wall}"/>'
              f'<path d="M{x-W/2-1.5:.1f} {y-h:.1f}L{x-W/2+w*.3:.1f} {y-h-w*.42:.1f}H{x+W/2-w*.3:.1f}L{x+W/2+1.5:.1f} {y-h:.1f}z" fill="{roof}"/>'
              + ''.join(f'<rect x="{x-W/2+W*(.14+i*.29):.1f}" y="{y-h*.68:.1f}" width="{w*.2:.1f}" height="{w*.22:.1f}" fill="{WIN}"/>' for i in range(3)))
    else:               # two storeys
        h = w * 1.05
        s += (f'<rect x="{x-w/2:.1f}" y="{y-h:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{wall}"/>'
              f'<path d="M{x-w/2-1.5:.1f} {y-h:.1f}L{x-w/2+w*.15:.1f} {y-h-w*.3:.1f}H{x+w/2-w*.15:.1f}L{x+w/2+1.5:.1f} {y-h:.1f}z" fill="{roof}"/>'
              + ''.join(f'<rect x="{x+dx*w:.1f}" y="{y-h+dy*h:.1f}" width="{w*.2:.1f}" height="{w*.2:.1f}" fill="{WIN}"/>' for dx in (-.32, .12) for dy in (.16, .55)))
    return s
def shed(x, y, w):
    return (f'<rect x="{x-w/2:.1f}" y="{y-w*.45:.1f}" width="{w:.1f}" height="{w*.45:.1f}" fill="#d9dccb"/>'
            f'<path d="M{x-w/2-1:.1f} {y-w*.45:.1f}L{x-w/2+2:.1f} {y-w*.62:.1f}H{x+w/2-2:.1f}L{x+w/2+1:.1f} {y-w*.45:.1f}z" fill="#8f9a8a"/>')
for k, (sx_, sy_, A, n, barns) in cells.items():
    x, y = sx_ / A, sy_ / A
    if any(math.hypot(x - lx, y - ly) < 62 for lx, ly in lm_pts): continue
    if barns == n: add(y + 4, shed(x, y + 4, min(40, 20 + A ** .5 * .5))); continue
    w = max(24, min(34, 16 + A ** .5 * .45))
    add(y + 5, house(x, y + 5, w, rnd.choice([0, 0, 1, 2]), rnd.choice(WALLS), rnd.choice(ROOFS)))

# ---------- a couple of cars on the main road ----------
def car(x, y, c):
    return (f'<ellipse cx="{x:.1f}" cy="{y+.5:.1f}" rx="13" ry="2" fill="#000" opacity=".15"/><path d="M{x-12:.1f} {y-3:.1f}v-5l5-1 4-5h8l5 5 3 1v5z" fill="{c}"/>'
            f'<path d="M{x-2:.1f} {y-13:.1f}l-3.5 4h7v-4zM{x+6:.1f} {y-13:.1f}v4h5l-4-4z" fill="#cfe9f0"/><circle cx="{x-6:.1f}" cy="{y-2.5:.1f}" r="2.8" fill="#333"/><circle cx="{x+7:.1f}" cy="{y-2.5:.1f}" r="2.8" fill="#333"/>')
mpts = [(x, y) for m in main for x, y in m if inview(x, y, -200)]
for i, col in zip([.18, .62], ['#2f6b3a', '#d23b33']):
    x, y = sorted(mpts, key=lambda p: p[1])[int(len(mpts) * i)]
    add(y + 4, f'<g transform="translate({x+4:.1f} {y+4:.1f}) scale(2) translate({-x-4:.1f} {-y-4:.1f})">{car(x + 4, y + 4, col)}</g>')

# ---------- render sprites ----------
out_sprites = []
for y, s in sorted(sprites, key=lambda t: t[0]):
    if isinstance(s, tuple):
        kind, x, yy, h = s
        out_sprites.append(tree_svg(x, yy, h, 'pine' if kind == 'pine' else 'round'))
    else:
        out_sprites.append(s)

# ---------- hills band, sky, clouds, plane, balloon ----------
def hills(ridge, amp, n, col, seed, bottom):
    r = random.Random(seed); pts = []; x = X0 - 80
    while x < X0 + VW + 160:
        pts.append((x, ridge - r.uniform(.3, 1) * amp)); x += VW / n * r.uniform(.75, 1.25)
    pts.append((X0 + VW + 200, ridge - .6 * amp))
    d = f'M{pts[0][0]:.0f} {bottom}L{pts[0][0]:.0f} {pts[0][1]:.0f}'
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        d += f'Q{ax:.0f} {ay:.0f} {(ax+bx)/2:.0f} {(ay+by)/2:.0f}'
    return f'<path d="{d}L{pts[-1][0]:.0f} {pts[-1][1]:.0f}L{pts[-1][0]:.0f} {bottom}z" fill="{col}"/>'
def hill_band():
    top, edge = Y0, Y0 + 250
    wave = f'M{X0-80} {edge}'
    for i in range(12):
        x1 = X0 - 80 + (i + .5) * (VW + 160) / 12; x2 = X0 - 80 + (i + 1) * (VW + 160) / 12
        wave += f'Q{x1:.0f} {edge + (30 if i % 2 else -12)} {x2:.0f} {edge}'
    s = f'<clipPath id="hb"><path d="{wave}V{top-60}H{X0-80}z"/></clipPath><g clip-path="url(#hb)">'
    s += f'<rect x="{X0-80}" y="{top-60}" width="{VW+160}" height="400" fill="{SKY}"/>'
    s += hills(top + 120, 90, 4, '#b9df8e', 3, edge + 60) + hills(top + 175, 80, 6, '#9bd072', 5, edge + 60) + hills(top + 225, 50, 9, '#86c560', 8, edge + 60)
    r = random.Random(9)
    for i in range(26):
        x = X0 + r.uniform(0, VW); y = top + 190 + r.uniform(0, 60)
        s += tree_svg(x, y, r.uniform(34, 46), 'pine')
    s += f'<path d="M{X0+260} {top+118}v-34" stroke="#6b5c4c" stroke-width="2.5"/><path d="M{X0+260} {top+84}l22 7-22 7z" fill="#d23b33"/>'
    s += '</g>' + f'<path d="{wave}" fill="none" stroke="#f4f8ef" stroke-width="6"/>'
    return s
def cloud(x, y, s):
    return (f'<g transform="translate({x} {y}) scale({s})" fill="#fff"><path d="M-30 10a12 12 0 0 1 6-20a16 16 0 0 1 30-6a12 12 0 0 1 22 8a10 10 0 0 1 2 18z"/></g>')
def plane(x, y):
    return (f'<g transform="translate({x} {y})" fill="#2f7f45"><path d="M-34 0q2-8 14-8h34q14 0 18 6q-4 6-18 6h-40z"/><path d="M-34-2l-6-14h8l8 14z"/>'
            f'<rect x="-8" y="-22" width="12" height="40" rx="3"/><rect x="28" y="-12" width="3" height="20" fill="#3d3a35"/><circle cx="14" cy="-3" r="4" fill="#cfe9f0"/></g>')
def balloon(x, y):
    cols = ['#d23b33', '#f2c94c', '#3f7fc2', '#8ccb57', '#e46b9a']
    s = f'<g transform="translate({x} {y})"><clipPath id="bl"><ellipse cx="0" cy="0" rx="26" ry="30"/></clipPath><g clip-path="url(#bl)">'
    s += ''.join(f'<rect x="{-26+i*10.4:.1f}" y="-32" width="10.6" height="64" fill="{c}"/>' for i, c in enumerate(cols))
    s += '</g><path d="M-18 20L-6 40M18 20L6 40" stroke="#6b5c4c" stroke-width="1.2"/><rect x="-7" y="40" width="14" height="10" rx="2" fill="#8a5a3a"/></g>'
    return s

# ---------- title ----------
def title(x, y):
    return (f'<g transform="translate({x} {y})"><path d="M-150 0h300l-18 30 18 30h-300l18-30z" fill="#2f7f45" transform="translate(0 6)" opacity=".35"/>'
            f'<path d="M-150 0h300l-18 30 18 30h-300l18-30z" fill="#f4f6dc"/><path d="M-118 8h236v44h-236z" fill="#2f7f45"/>'
            f'<text y="42" text-anchor="middle" font-size="38" fill="#f4f6dc" font-family="Fredoka,Nunito,sans-serif" font-weight="700" letter-spacing="2">OMICE</text></g>')

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="{X0} {Y0} {VW} {VH}" width="{VW*PX:.0f}" height="{VH*PX:.0f}">
<defs>
<style>@import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@700&amp;display=swap');</style>
<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="4"/><feColorMatrix values="0 0 0 0 .25  0 0 0 0 .3  0 0 0 0 .15  0 0 0 .55 0"/></filter>
<clipPath id="frame"><rect x="{X0}" y="{Y0}" width="{VW}" height="{VH}"/></clipPath>
</defs>
<g clip-path="url(#frame)">
<rect x="{X0}" y="{Y0}" width="{VW}" height="{VH}" fill="{GROUND}"/>
{''.join(flat)}
{''.join(out_sprites)}
{hill_band()}
{cloud(X0+120, Y0+60, 2.2)}{cloud(X0+1180, Y0+80, 1.8)}{cloud(X0+1560, Y0+40, 1.4)}{cloud(X0+620, Y0+110, 1.3)}
{cloud(X0+1450, Y0+760, 1.8)}{cloud(X0+140, Y0+1980, 2)}{cloud(X0+1500, Y0+1640, 1.5)}
<g transform="translate({X0+900} {Y0+70}) scale(1.6)">{plane(0, 0)}</g>
<g transform="translate({X0+1430} {Y0+1250}) scale(1.7)">{balloon(0, 0)}</g>
<g transform="translate({X0+1380} {Y0+2220}) scale(1.25)">{title(0, 0)}</g>
<rect x="{X0}" y="{Y0}" width="{VW}" height="{VH}" filter="url(#grain)" opacity=".18"/>
</g>
</svg>'''
(ROOT / 'art').mkdir(exist_ok=True)
(ROOT / 'art' / 'omice-map.svg').write_text(svg)
print('sprites', len(sprites), 'bytes', len(svg))
