"""Draft 2: an even more cartoonish WINTER picture map of Omice, drawn from data.json.

Usage: python3 tools/draw_winter.py  ->  art/omice-map-winter.svg
Differences from draw_map.py: forests become a few big snowy pines, roads are
drawn far wider than real (houses are pushed off them), sprites are bigger, and
everything is in snow: white roofs, lit windows, chimney smoke, frozen ponds.
"""
import json, math, pathlib, random, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = json.loads((ROOT / 'data.json').read_text())
X0, Y0, VW, VH = 700, 560, 1700, 2360
GC, GR = 10, 14   # guide grid: columns A-J, rows 1-14
def cell_box(c):
    i = 'ABCDEFGHIJ'.index(c[0]); j = int(c[1:]) - 1; cw, ch = VW / GC, VH / GR
    return X0 + i * cw, Y0 + j * ch, X0 + (i + 1) * cw, Y0 + (j + 1) * ch
def in_cell(c, x, y):
    x0, y0, x1, y1 = cell_box(c); return x0 <= x < x1 and y0 <= y < y1
PX = 1.0
rnd = random.Random(23)

# ---------- winter palette ----------
SKY = '#bcdcf0'
SNOW, SNOW2, SNOW_SH = '#f7fbff', '#eaf2f9', '#d3e2ef'
FIELDS = ['#eef4fa', '#e4edf6', '#f2f6fb', '#e8f0f7']
FURROW = '#d9e5f0'
ICE, ICE2, ICE_EDGE = '#bfe4f4', '#e3f4fb', '#ffffff'
STREAM = '#79b5dd'
ROAD, ROAD_EDGE, DASH = '#8f9aa6', '#ffffff', '#f7fbff'
PINE = ['#1f5f45', '#2a7050', '#245a40', '#33805a']
TRUNK = '#7a4f36'
WALLS = ['#f6d7a7', '#f2b8a0', '#cfe3d4', '#f4e2b8', '#d9c8e8', '#f6c98a']
EAVES = ['#b4473a', '#8c3b32', '#2f6b5a', '#5a4a7a', '#b4473a']
WIN_LIT, WIN_DARK = '#ffd66b', '#3b4a5c'
INK = '#3b4a5c'
SHADOW = '#9fb8cf'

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
def simplify(p, eps):
    if len(p) < 3: return p
    (ax, ay), (bx, by) = p[0], p[-1]; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1e-9
    i, dm = 0, 0
    for k in range(1, len(p) - 1):
        d = abs(dy * p[k][0] - dx * p[k][1] + bx * ay - by * ax) / L
        if d > dm: i, dm = k, d
    return simplify(p[:i + 1], eps)[:-1] + simplify(p[i:], eps) if dm > eps else [p[0], p[-1]]
def d_of(p, closed=False): return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in p) + ('Z' if closed else '')
def pip(x, y, p):
    c = False
    for i in range(len(p)):
        x1, y1 = p[i - 1]; x2, y2 = p[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c
def inview(x, y, m=0): return X0 - m <= x <= X0 + VW + m and Y0 - m <= y <= Y0 + VH + m
def scatter(poly, step, jitter):
    xs = [q[0] for q in poly]; ys = [q[1] for q in poly]; out = []; y = min(ys)
    while y < max(ys):
        x = min(xs) + rnd.random() * step
        while x < max(xs):
            px, py = x + rnd.uniform(-jitter, jitter), y + rnd.uniform(-jitter, jitter)
            if pip(px, py, poly) and inview(px, py): out.append((px, py))
            x += step
        y += step * .85
    return out
def along(p, every):
    out = []; carry = 0
    for (ax, ay), (bx, by) in zip(p, p[1:]):
        L = math.hypot(bx - ax, by - ay); t = carry
        while t < L:
            out.append((ax + (bx - ax) * t / L, ay + (by - ay) * t / L, math.atan2(by - ay, bx - ax))); t += every
        carry = t - L
    return out
def area(a): return abs(sum(a[i - 1][0] * a[i][1] - a[i][0] * a[i - 1][1] for i in range(len(a)))) / 2
class Scaled(str):
    """a sprite drawn k times its size about its base point; on the zoomed-in layer it is drawn about half that"""
def scaled(x, y, k, svg):
    s = Scaled(f'<g transform="translate({x:.1f} {y:.1f}) scale({k}) translate({-x:.1f} {-y:.1f})">{svg}</g>')
    s.detail = f'<g transform="translate({x:.1f} {y:.1f}) scale({max(.8, k * .5):.2f}) translate({-x:.1f} {-y:.1f})">{svg}</g>' if k > 1.01 else None
    return s

flat, sprites = [], []
TAG = {}   # id(sprite entry) -> 'o' (overview only) or 'd' (zoomed-in detail only); untagged sprites are in both
def add(y, svg):
    if isinstance(svg, Scaled) and svg.detail:
        o, d = (y, str(svg)), (y, svg.detail); sprites.extend((o, d)); TAG[id(o)] = 'o'; TAG[id(d)] = 'd'
    else: sprites.append((y, svg))
L, H = D['land'], D['hw']

# ---------- ground: snowy fields with faint furrows, no forest fill ----------
for i, f in enumerate(L.get('farm', [])):
    p = chaikin(simplify(pairs(f), 6), 3, True)
    ang = (i * 47) % 180
    flat.append(f'<clipPath id="fc{i}"><path d="{d_of(p, True)}"/></clipPath><path d="{d_of(p, True)}" fill="{FIELDS[i % 4]}"/>'
                f'<g clip-path="url(#fc{i})"><rect x="{X0-800}" y="{Y0-800}" width="{VW+1600}" height="{VH+1600}" fill="url(#fur)" transform="rotate({ang} {X0+VW/2} {Y0+VH/2})"/></g>')
for k in ('meadow', 'grass', 'rec', 'garden', 'allot', 'orchard'):
    for f in L.get(k, []):
        flat.append(f'<path d="{d_of(chaikin(simplify(pairs(f), 5), 3, True), True)}" fill="{SNOW2}"/>')
CEM = []      # (x, y, r) of each cemetery, drawn 1.9x its real size and nudged west, off the oversized road
for f in L.get('cem', []):
    a = pairs(f); ccx, ccy = sum(q[0] for q in a) / len(a), sum(q[1] for q in a) / len(a)
    a = [(ccx - 16 + (x - ccx) * 1.35, ccy + (y - ccy) * 1.35) for x, y in a]; CEM.append((ccx - 16, ccy, 36))
    flat.append(f'<path d="{d_of(chaikin(a, 1, True), True)}" fill="{SNOW2}" stroke="#c9d6e2" stroke-width="6"/>')
    for x, y in scatter(a, 22, 3):
        add(y, scaled(x, y, 1.5, f'<path d="M{x:.1f} {y-13:.1f}v13M{x-5:.1f} {y-9:.1f}h10" stroke="#8a97a6" stroke-width="3"/><path d="M{x-2:.1f} {y-14:.1f}h4" stroke="#fff" stroke-width="2.5" stroke-linecap="round"/>'))
for f in L.get('quarry', []):
    p = chaikin(simplify(pairs(f), 6), 3, True)
    flat.append(f'<path d="{d_of(p, True)}" fill="#e6e0d6"/>')
    for x, y in scatter(pairs(f), 70, 12):
        w = rnd.uniform(44, 64)
        add(y, f'<path d="M{x-w/2:.1f} {y:.1f}L{x-w*.1:.1f} {y-w*.62:.1f}L{x+w*.12:.1f} {y-w*.38:.1f}L{x+w*.24:.1f} {y-w*.5:.1f}L{x+w/2:.1f} {y:.1f}z" fill="#a99f92"/>'
               f'<path d="M{x-w*.1:.1f} {y-w*.62:.1f}L{x+w*.12:.1f} {y-w*.38:.1f}L{x+w*.24:.1f} {y-w*.5:.1f}L{x+w/2:.1f} {y:.1f}H{x+w*.05:.1f}z" fill="#8f8578"/>'
               f'<path d="M{x-w*.26:.1f} {y-w*.32:.1f}L{x-w*.1:.1f} {y-w*.62:.1f}L{x+w*.02:.1f} {y-w*.47:.1f}L{x-w*.06:.1f} {y-w*.4:.1f}z" fill="#fff"/>')
for f in L.get('pitch', []):
    flat.append(f'<path d="{d_of(pairs(f), True)}" fill="#e9eef3" stroke="#c9d6e2" stroke-width="3"/>')

# ---------- water: frozen ponds, half-frozen streams ----------
streams = [chaikin(simplify(pairs(s), 5), 3) for s in D['stream']]
flat.append(''.join(f'<path d="{d_of(s)}" fill="none" stroke="#fff" stroke-width="30" stroke-linecap="round" stroke-linejoin="round"/>' for s in streams))
flat.append(''.join(f'<path d="{d_of(s)}" fill="none" stroke="{STREAM}" stroke-width="20" stroke-linecap="round" stroke-linejoin="round"/>' for s in streams))
ponds = [chaikin(pairs(w), 3, True) for w in D['water']]
flat.append(''.join(f'<path d="{d_of(p, True)}" fill="{ICE}" stroke="{ICE_EDGE}" stroke-width="12"/>' for p in ponds))
for p in ponds:
    xs = [q[0] for q in p]
    if max(xs) - min(xs) < 50: continue
    for x, y in scatter(p, 46, 8):
        if pip(x - 14, y, p) and pip(x + 14, y, p):
            flat.append(f'<path d="M{x-14:.1f} {y+4:.1f}L{x+10:.1f} {y-6:.1f}M{x-4:.1f} {y+7:.1f}L{x+14:.1f} {y:.1f}" stroke="{ICE2}" stroke-width="3" stroke-linecap="round"/>')

# ---------- roads: much wider than real, with snowbanks ----------
def roads(key, eps, it=3): return [chaikin(simplify(pairs(a), eps), it) for a in H.get(key, [])]
lines = lambda ps, attr: ''.join(f'<path d="{d_of(p)}" fill="none" stroke-linejoin="round" {attr if "linecap" in attr else attr + " stroke-linecap=\"round\""}/>' for p in ps)
trk = roads('track', 6)
flat.append(lines(trk, f'stroke="{SNOW_SH}" stroke-width="12" stroke-dasharray="1 16"'))
rail = [chaikin(simplify(pairs(a), 4), 3) for a in D['rail']]
flat.append(lines(rail, 'stroke="#fff" stroke-width="34"') + lines(rail, f'stroke="#7d6a58" stroke-width="24" stroke-dasharray="4 8" stroke-linecap="butt"') + lines(rail, f'stroke="{INK}" stroke-width="5"'))
svc, res, main = roads('svc', 4), roads('res', 5), roads('main', 6)
DOTTED_SVC = {2}  # the lane climbing north from the pub: a small road, drawn dotted
small = [w for i, w in enumerate(svc) if i in DOTTED_SVC]; svc = [w for i, w in enumerate(svc) if i not in DOTTED_SVC]
flat.append(lines(small, f'stroke="{ROAD}" stroke-width="10" stroke-dasharray="1 14"'))
THIN_RES = {0}   # Nádražní, the street through grid cell E11: drawn narrower on request
svc += [w for i, w in enumerate(res) if i in THIN_RES]; res = [w for i, w in enumerate(res) if i not in THIN_RES]
THIN_MAIN = {6}  # the road looping round the sports ground (E9-F10): residential width, so the pitches fit between
res += [w for i, w in enumerate(main) if i in THIN_MAIN]; main = [w for i, w in enumerate(main) if i not in THIN_MAIN]
RW = {'svc': 12, 'res': 26, 'main': 38}
def road_layer(rw, edge):
    return (lines(svc, f'stroke="{ROAD_EDGE}" stroke-width="{rw["svc"]+edge[0]}"') + lines(res, f'stroke="{ROAD_EDGE}" stroke-width="{rw["res"]+edge[1]}"') + lines(main, f'stroke="{ROAD_EDGE}" stroke-width="{rw["main"]+edge[2]}"')
            + lines(svc + res + main, f'stroke="{SNOW_SH}" stroke-width="0"')
            + lines(svc, f'stroke="{ROAD}" stroke-width="{rw["svc"]}"') + lines(res, f'stroke="{ROAD}" stroke-width="{rw["res"]}"') + lines(main, f'stroke="{ROAD}" stroke-width="{rw["main"]}"'))
RW_D = {'svc': 7, 'res': 13, 'main': 19}   # zoomed-in layer: roads about half as wide
flat.append((road_layer(RW, (10, 14, 16)), 'o')); flat.append((road_layer(RW_D, (6, 8, 9)), 'd'))
SEGS = [(p[i], p[i + 1], RW[k] / 2 + 8) for k, ps in (('svc', svc), ('res', res), ('main', main)) for p in ps for i in range(len(p) - 1)]
SEGS_D = [(p[i], p[i + 1], RW_D[k] / 2 + 1) for k, ps in (('svc', svc), ('res', res), ('main', main)) for p in ps for i in range(len(p) - 1)]
def off_road(x, y, need):
    for _ in range(4):
        moved = False
        for (ax, ay), (bx, by), hw in SEGS:
            dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy or 1e-9
            t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / l2)); px, py = ax + dx * t, ay + dy * t
            d = math.hypot(x - px, y - py); m = hw + need
            if d < m:
                nx, ny = ((x - px) / d, (y - py) / d) if d > .1 else (-dy / math.sqrt(l2), dx / math.sqrt(l2))
                x, y = px + nx * m, py + ny * m; moved = True
        if not moved: break
    return x, y
def on_road(x, y, extra=0):
    for (ax, ay), (bx, by), hw in SEGS:
        dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy or 1e-9
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / l2))
        if math.hypot(x - ax - dx * t, y - ay - dy * t) < hw + extra: return True
    return False

# ---------- trees ----------
def pine(x, y, h):
    c = rnd.choice(PINE); w = h * .56
    s = f'<ellipse cx="{x+w*.25:.1f}" cy="{y+1:.1f}" rx="{w*.6:.1f}" ry="{w*.13:.1f}" fill="{SHADOW}" opacity=".5"/><rect x="{x-1.6:.1f}" y="{y-h*.18:.1f}" width="3.2" height="{h*.18:.1f}" fill="{TRUNK}"/>'
    for i, (t, b, ww) in enumerate([(0, .42, .55), (.25, .7, .8), (.5, .95, 1)]):
        yt, yb, hw = y - h + t * h * .85, y - h + b * h * .85, w * ww / 2
        s += f'<path d="M{x:.1f} {yt:.1f}L{x+hw:.1f} {yb:.1f}H{x-hw:.1f}z" fill="{c}"/>'
        s += f'<path d="M{x:.1f} {yt:.1f}L{x+hw*.55:.1f} {yt+(yb-yt)*.55:.1f}q{-hw*.25:.1f} {-3:.1f} {-hw*.45:.1f} 1q{-hw*.3:.1f} {-4:.1f} {-hw*.65:.1f} 0L{x-hw*.55:.1f} {yt+(yb-yt)*.55:.1f}z" fill="#fff"/>' if i == 0 else \
             f'<path d="M{x-hw:.1f} {yb:.1f}q{hw*.5:.1f} {-5:.1f} {hw:.1f} -1q{hw*.5:.1f} {-4:.1f} {hw:.1f} 1" fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round"/>'
    return s
def leaf(x, y, h):
    """Leafless broadleaf tree in winter, drawn as a full frosted crown so woods still read as woods."""
    c = rnd.choice(['#c4a891', '#b99c86', '#cdb5a0', '#b59584']); rx, ry, cy = h * .33, h * .34, y - h * .64
    br = '#8f6e58'
    return (f'<ellipse cx="{x+rx*.45:.1f}" cy="{y+1:.1f}" rx="{rx*1.1:.1f}" ry="{h*.06:.1f}" fill="{SHADOW}" opacity=".5"/>'
            f'<rect x="{x-1.8:.1f}" y="{y-h*.42:.1f}" width="3.6" height="{h*.42:.1f}" fill="{TRUNK}"/>'
            f'<ellipse cx="{x:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{c}"/>'
            f'<path d="M{x:.1f} {y-h*.38:.1f}V{cy-ry*.5:.1f}M{x:.1f} {cy+ry*.2:.1f}L{x-rx*.55:.1f} {cy-ry*.35:.1f}M{x:.1f} {cy:.1f}L{x+rx*.55:.1f} {cy-ry*.45:.1f}M{x-rx*.25:.1f} {cy-ry*.05:.1f}l{-rx*.25:.1f} {ry*.12:.1f}M{x+rx*.28:.1f} {cy-ry*.15:.1f}l{rx*.25:.1f} {ry*.1:.1f}" stroke="{br}" stroke-width="{max(1.6, h*.035):.1f}" stroke-linecap="round" fill="none"/>'
            f'<path d="M{x-rx*.92:.1f} {cy-ry*.18:.1f}A{rx:.1f} {ry:.1f} 0 0 1 {x+rx*.92:.1f} {cy-ry*.18:.1f}q{-rx*.3:.1f} {ry*.2:.1f} {-rx*.6:.1f} {ry*.02:.1f}q{-rx*.32:.1f} {ry*.22:.1f} {-rx*.62:.1f} {-ry*.02:.1f}q{-rx*.3:.1f} {ry*.2:.1f} {-rx*.62:.1f} 0z" fill="#fff"/>')
def bare(x, y, h):
    s = f'<ellipse cx="{x+4:.1f}" cy="{y+1:.1f}" rx="{h*.25:.1f}" ry="{h*.05:.1f}" fill="{SHADOW}" opacity=".45"/>'
    s += f'<path d="M{x:.1f} {y:.1f}V{y-h*.55:.1f}M{x:.1f} {y-h*.35:.1f}L{x-h*.22:.1f} {y-h*.72:.1f}M{x:.1f} {y-h*.45:.1f}L{x+h*.2:.1f} {y-h*.82:.1f}M{x:.1f} {y-h*.55:.1f}L{x-h*.04:.1f} {y-h*.95:.1f}M{x-h*.12:.1f} {y-h*.55:.1f}l{-h*.14:.1f} {-h*.06:.1f}M{x+h*.11:.1f} {y-h*.63:.1f}l{h*.14:.1f} {-h*.04:.1f}" stroke="{TRUNK}" stroke-width="{max(2.2, h*.06):.1f}" stroke-linecap="round" fill="none"/>'
    s += f'<path d="M{x-h*.24:.1f} {y-h*.73:.1f}l{h*.06:.1f} {h*.02:.1f}M{x+h*.18:.1f} {y-h*.83:.1f}l{h*.06:.1f} {h*.01:.1f}M{x-h*.06:.1f} {y-h*.96:.1f}l{h*.05:.1f} 0" stroke="#fff" stroke-width="{max(2.4, h*.06):.1f}" stroke-linecap="round"/>'
    return s
TREES = []
def tree(x, y, h, kind):
    if inview(x, y) and not on_road(x, y, 6): TREES.append((x, y)); sprites.append((y, (kind, x, y, h)))
# forests: just a few trees each, placed on a coarse lattice inside the polygon
for f in L.get('forest', []) + L.get('scrub', []):
    p = pairs(f); pts = scatter(p, 95, 22)
    xs = [q[0] for q in p]; ys = [q[1] for q in p]; want = max(3, min(7, int(area(p) ** .5 / 45))); tries = 0
    while len(pts) < want and tries < 4000:   # narrow woods: rejection-sample a few spots inside
        tries += 1; x, y = rnd.uniform(min(xs), max(xs)), rnd.uniform(min(ys), max(ys))
        if pip(x, y, p) and inview(x, y) and all(math.hypot(x - a, y - b) > 34 for a, b in pts): pts.append((x, y))
    for x, y in pts: tree(x, y, rnd.uniform(48, 62), 'pine' if rnd.random() < .15 else 'leaf')
for s in streams:
    for x, y, a in along(s, 95):
        if rnd.random() < .7:
            side = rnd.choice((-1, 1)); tree(x - math.sin(a) * 32 * side, y + math.cos(a) * 32 * side, rnd.uniform(38, 48), 'bare')
for f in L.get('garden', []) + L.get('orchard', []):
    for x, y in scatter(pairs(f), 70, 14):
        if rnd.random() < .5: tree(x, y, rnd.uniform(36, 46), rnd.choice(('bare', 'leaf', 'leaf', 'bare', 'leaf', 'bare', 'leaf', 'bare', 'leaf', 'pine')))
for a in H.get('track', []):
    for x, y, ang in along(chaikin(pairs(a), 2), 140):
        if rnd.random() < .4: tree(x - math.sin(ang) * 18, y + math.cos(ang) * 18, rnd.uniform(36, 46), 'bare')

# real woods (OSM forest/wood incl. multipolygons, woods.json): planted densely on the left side and above the quarry
WOODS = [pairs(w) for w in json.loads((ROOT / 'woods.json').read_text())]
def in_wood(x, y):
    c = False
    for w in WOODS:
        for (ax, ay), (bx, by) in zip(w, w[1:]):
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay): c = not c
    return c
def seg_dist(x, y, lines_):
    best = 1e9
    for p in lines_:
        for (ax, ay), (bx, by) in zip(p, p[1:]):
            dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy or 1e-9
            t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / l2)); best = min(best, math.hypot(x - ax - dx * t, y - ay - dy * t))
    return best
BCENT = [(sum(q[0] for q in pairs(b[1:])) / (len(b) // 2), sum(q[1] for q in pairs(b[1:])) / (len(b) // 2)) for b in D['b']]
QUARRY = [chaikin(simplify(pairs(f), 6), 3, True) for f in L.get('quarry', [])]
def wood_zone(x, y):
    return (x < 1460 and y > Y0 + 330) or (1440 < x < 2300 and y > 2300 and not (x > 1800 and y > 2760))
for gy in range(int(Y0 + 300), int(Y0 + VH), 56):
    for gx in range(int(X0), int(X0 + VW), 60):
        x, y = gx + rnd.uniform(-17, 17) + (28 if (gy // 56) % 2 else 0), gy + rnd.uniform(-14, 14)
        if not wood_zone(x, y) or not in_wood(x, y) or on_road(x, y, 14): continue
        if any(pip(x, y, q) for q in QUARRY + ponds) or seg_dist(x, y, rail) < 30 or seg_dist(x, y, streams) < 18: continue
        if min(math.hypot(x - a, y - b) for a, b in BCENT) < 46: continue
        if any(math.hypot(x - a, y - b) < 26 for a, b in TREES): continue
        tree(x, y, rnd.uniform(44, 60), 'pine' if rnd.random() < .15 else ('bare' if rnd.random() < .12 else 'leaf'))

# little groves out in the open snow
for _ in range(40):
    cx_, cy_ = rnd.uniform(X0 + 80, X0 + VW - 80), rnd.uniform(Y0 + 360, Y0 + VH - 120)
    if any(math.hypot(cx_ - b[1], cy_ - b[2]) < 180 for b in D['b']) or on_road(cx_, cy_, 60): continue
    if any(math.hypot(cx_ - a, cy_ - b) < 150 for a, b in TREES): continue
    for _ in range(rnd.randint(2, 4)):
        tree(cx_ + rnd.uniform(-45, 45), cy_ + rnd.uniform(-25, 25), rnd.uniform(44, 58), 'pine' if rnd.random() < .15 else rnd.choice(('leaf', 'leaf', 'bare')))

# ---------- houses with snowy roofs ----------
def snowroof(pts, eave):
    """Snow-covered roof: coloured eave strip, white snow body, soft drips."""
    xs = [p[0] for p in pts]; base = max(p[1] for p in pts); l, r = min(xs), max(xs)
    s = f'<path d="{d_of(pts, True)}" fill="{eave}"/>'
    snow = [(x, y if y < base else base - 3.5) for x, y in pts]
    s += f'<path d="{d_of(snow, True)}" fill="#fff"/>'
    drips = ''.join(f'<path d="M{l+(r-l)*t-2.2:.1f} {base-4:.1f}v{2+(i%3)*1.6:.1f}a2.2 2.2 0 0 0 4.4 0v{-2-(i%3)*1.6:.1f}z" fill="#fff"/>' for i, t in enumerate((.18, .42, .66, .86)))
    return s + drips
def window(x, y, w, h):
    lit = rnd.random() < .7
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="1" fill="{WIN_LIT if lit else WIN_DARK}"/>'
            f'<path d="M{x+w/2:.1f} {y:.1f}v{h:.1f}M{x:.1f} {y+h/2:.1f}h{w:.1f}" stroke="{"#e8a83a" if lit else "#2a3644"}" stroke-width="1.2"/>'
            f'<rect x="{x-1:.1f}" y="{y+h-1:.1f}" width="{w+2:.1f}" height="2.6" rx="1.2" fill="#fff"/>')
SMOKE = True
def smoke(x, y):
    if not SMOKE: return ''
    return ''.join(f'<circle cx="{x+i*4+math.sin(i)*3:.1f}" cy="{y-8-i*9:.1f}" r="{3.4+i*1.6:.1f}" fill="#dbe6f0" opacity="{.95-i*.2:.2f}"/>' for i in range(4))
def house(x, y, w, style):
    wall, eave = rnd.choice(WALLS), rnd.choice(EAVES); h = w * .72
    s = f'<ellipse cx="{x+w*.15:.1f}" cy="{y+1.5:.1f}" rx="{w*.75:.1f}" ry="{w*.13:.1f}" fill="{SHADOW}" opacity=".55"/>'
    if style == 0:
        cx_ = x + w * .22
        s += f'<rect x="{cx_-2.6:.1f}" y="{y-h-w*.55:.1f}" width="5.2" height="{w*.3:.1f}" fill="#9a5a45"/>' + smoke(cx_, y - h - w * .55)
        s += f'<rect x="{x-w/2:.1f}" y="{y-h:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{wall}"/>'
        s += snowroof([(x - w / 2 - 3, y - h + 1), (x, y - h - w * .6), (x + w / 2 + 3, y - h + 1)], eave)
        s += window(x - w * .34, y - h * .72, w * .24, w * .24) + f'<path d="M{x+w*.08:.1f} {y:.1f}v{-h*.6:.1f}h{w*.22:.1f}v{h*.6:.1f}z" fill="{eave}"/>'
    elif style == 1:
        W = w * 1.4
        s += f'<rect x="{x+W*.25-2.6:.1f}" y="{y-h-w*.5:.1f}" width="5.2" height="{w*.3:.1f}" fill="#9a5a45"/>' + smoke(x + W * .25, y - h - w * .5)
        s += f'<rect x="{x-W/2:.1f}" y="{y-h:.1f}" width="{W:.1f}" height="{h:.1f}" fill="{wall}"/>'
        s += snowroof([(x - W / 2 - 3, y - h + 1), (x - W / 2 + w * .3, y - h - w * .45), (x + W / 2 - w * .3, y - h - w * .45), (x + W / 2 + 3, y - h + 1)], eave)
        s += ''.join(window(x - W / 2 + W * (.12 + i * .3), y - h * .7, w * .22, w * .24) for i in range(3))
    else:
        h = w * 1.08
        s += f'<rect x="{x-w/2:.1f}" y="{y-h:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{wall}"/>'
        s += snowroof([(x - w / 2 - 3, y - h + 1), (x - w / 2 + w * .18, y - h - w * .34), (x + w / 2 - w * .18, y - h - w * .34), (x + w / 2 + 3, y - h + 1)], eave)
        s += ''.join(window(x + dx * w, y - h + dy * h, w * .22, w * .2) for dx in (-.36, .12) for dy in (.18, .56))
    s += f'<path d="M{x-w*.75:.1f} {y+1:.1f}q{w*.4:.1f} {-6:.1f} {w*.75:.1f} -1q{w*.35:.1f} {-5:.1f} {w*.75:.1f} 1z" fill="#fff"/>'
    return s
def shed(x, y, w):
    return (f'<ellipse cx="{x+w*.1:.1f}" cy="{y+1:.1f}" rx="{w*.6:.1f}" ry="{w*.1:.1f}" fill="{SHADOW}" opacity=".5"/><rect x="{x-w/2:.1f}" y="{y-w*.45:.1f}" width="{w:.1f}" height="{w*.45:.1f}" fill="#c9b69c"/>'
            f'<path d="M{x-w*.2:.1f} {y:.1f}v{-w*.3:.1f}h{w*.4:.1f}v{w*.3:.1f}z" fill="#9a7a5a"/>'
            + snowroof([(x - w / 2 - 2, y - w * .45 + 1), (x - w / 2 + 3, y - w * .66), (x + w / 2 - 3, y - w * .66), (x + w / 2 + 2, y - w * .45 + 1)], '#7d6a58'))

# ---------- landmarks (snowy versions) ----------
POI = {p[1]: (p[3], p[4]) for p in D['poi']}
def church(x, y):
    return (f'<ellipse cx="{x+8:.1f}" cy="{y+1.5:.1f}" rx="36" ry="5" fill="{SHADOW}" opacity=".55"/>'
            f'<rect x="{x-4:.1f}" y="{y-26:.1f}" width="36" height="26" fill="#f6e7c4"/>' + snowroof([(x - 7, y - 25), (x + 2, y - 38), (x + 27, y - 38), (x + 35, y - 25)], '#b4473a')
            + ''.join(f'<path d="M{x+3+i*9.5:.1f} {y-8:.1f}v-9a2.4 2.4 0 0 1 4.8 0v9z" fill="{WIN_LIT}"/>' for i in range(3))
            + f'<rect x="{x-21:.1f}" y="{y-56:.1f}" width="19" height="56" fill="#fbf3dc"/><rect x="{x-11.5:.1f}" y="{y-56:.1f}" width="9.5" height="56" fill="{SHADOW}" opacity=".25"/>'
            + snowroof([(x - 23, y - 55), (x - 11.5, y - 86), (x, y - 55)], '#1f5f45')
            + f'<path d="M{x-11.5:.1f} {y-86:.1f}v-10M{x-15.5:.1f} {y-92:.1f}h8" stroke="#d9a520" stroke-width="2.4"/>'
            f'<path d="M{x-14:.1f} {y-40:.1f}v-6a2.5 2.5 0 0 1 5 0v6z" fill="{INK}" opacity=".75"/>'
            f'<path d="M{x-15:.1f} {y:.1f}v-13a3.5 3.5 0 0 1 7 0v13z" fill="#7a4f36"/>')
def townhall(x, y):
    """the municipal office: a long one-storey building with the flag"""
    return (f'<ellipse cx="{x+6:.1f}" cy="{y+1.5:.1f}" rx="32" ry="4.5" fill="{SHADOW}" opacity=".55"/>'
            f'<rect x="{x-25:.1f}" y="{y-18:.1f}" width="50" height="18" fill="#f6d7a7"/>' + snowroof([(x - 28, y - 17), (x - 20, y - 28), (x + 20, y - 28), (x + 28, y - 17)], '#b4473a')
            + ''.join(window(x - 21 + i * 10.5 + (6 if i > 1 else 0), y - 14, 5.5, 6) for i in range(4))
            + f'<path d="M{x-4:.1f} {y:.1f}v-11h8v11z" fill="#7a4f36"/><path d="M{x:.1f} {y-28:.1f}v-15" stroke="{INK}" stroke-width="1.5"/>'
            f'<path d="M{x:.1f} {y-43:.1f}h12v3h-12z" fill="#fff"/><path d="M{x:.1f} {y-40:.1f}h12v3h-12z" fill="#d23b33"/><path d="M{x:.1f} {y-43:.1f}l6 3-6 3z" fill="#2c5aa0"/>')
def firestation(x, y):
    """the fire station: one storey with a big red garage door and a siren on the roof"""
    return (f'<ellipse cx="{x+4:.1f}" cy="{y+1.5:.1f}" rx="30" ry="4.5" fill="{SHADOW}" opacity=".55"/>'
            f'<rect x="{x-24:.1f}" y="{y-20:.1f}" width="48" height="20" fill="#f4e2b8"/>' + snowroof([(x - 27, y - 19), (x - 19, y - 29), (x + 19, y - 29), (x + 27, y - 19)], '#8c3b32')
            + f'<rect x="{x-20:.1f}" y="{y-16:.1f}" width="27" height="16" rx="1.5" fill="#d23b33"/>'
            + ''.join(f'<path d="M{x-20:.1f} {y-16+i*3.2:.1f}h27" stroke="#a52d27" stroke-width="1"/>' for i in range(1, 5))
            + window(x + 12, y - 14, 6, 6)
            + f'<path d="M{x+3:.1f} {y-29:.1f}v-4" stroke="{INK}" stroke-width="1.2"/><path d="M{x:.1f} {y-33:.1f}h6l-1-3h-4z" fill="#2c5aa0"/>')
def sokolovna(x, y):
    return (f'<ellipse cx="{x+6:.1f}" cy="{y+1.5:.1f}" rx="38" ry="5" fill="{SHADOW}" opacity=".55"/>'
            f'<rect x="{x-29:.1f}" y="{y-27:.1f}" width="58" height="27" fill="#f4e2b8"/>'
            f'<path d="M{x-32:.1f} {y-26:.1f}Q{x:.1f} {y-52:.1f} {x+32:.1f} {y-26:.1f}z" fill="#2f6b5a"/><path d="M{x-29:.1f} {y-29.5:.1f}Q{x:.1f} {y-53:.1f} {x+29:.1f} {y-29.5:.1f}z" fill="#fff"/>'
            + ''.join(f'<path d="M{x-23+i*11.2:.1f} {y-8:.1f}v-10a2.6 2.6 0 0 1 5.2 0v10z" fill="{WIN_LIT}"/>' for i in range(5))
            + f'<rect x="{x-13:.1f}" y="{y-46:.1f}" width="26" height="8" rx="2" fill="#d23b33"/><text x="{x:.1f}" y="{y-39.8:.1f}" font-size="6.2" text-anchor="middle" fill="#fff" font-family="Fredoka,Nunito,sans-serif" font-weight="700">SOKOL</text>')
def halt(x, y):
    return (f'<rect x="{x-18:.1f}" y="{y-4:.1f}" width="36" height="4" fill="#c9c2b8"/><rect x="{x-11:.1f}" y="{y-19:.1f}" width="2.2" height="15" fill="{INK}"/><rect x="{x+9:.1f}" y="{y-19:.1f}" width="2.2" height="15" fill="{INK}"/>'
            + snowroof([(x - 16, y - 18), (x - 7, y - 26), (x + 16, y - 26), (x + 16, y - 18)], '#2f6b5a')
            + f'<rect x="{x-7:.1f}" y="{y-37:.1f}" width="16" height="8" rx="1.5" fill="#fff" stroke="{INK}" stroke-width=".8"/><text x="{x+1:.1f}" y="{y-31.2:.1f}" font-size="5.6" text-anchor="middle" fill="{INK}" font-family="Fredoka,Nunito,sans-serif" font-weight="700">Omice</text>')
def train(x, y):
    s = ''
    for i, c in enumerate(['#d23b33', '#f2c94c', '#f2c94c']):
        cx = x - 38 + i * 26
        s += (f'<rect x="{cx:.1f}" y="{y-17:.1f}" width="24" height="15" rx="3" fill="{c}"/><rect x="{cx-.5:.1f}" y="{y-19:.1f}" width="25" height="4" rx="2" fill="#fff"/>'
              + ''.join(f'<rect x="{cx+3+j*6.8:.1f}" y="{y-13:.1f}" width="4.2" height="5" rx="1" fill="{WIN_LIT}"/>' for j in range(3))
              + f'<circle cx="{cx+5:.1f}" cy="{y-1.5:.1f}" r="2.5" fill="{INK}"/><circle cx="{cx+19:.1f}" cy="{y-1.5:.1f}" r="2.5" fill="{INK}"/>')
    return s
def kiosk(x, y):
    return (f'<rect x="{x-10:.1f}" y="{y-13:.1f}" width="20" height="13" fill="#f6d7a7"/>' + snowroof([(x - 13, y - 12), (x - 9, y - 19), (x + 9, y - 19), (x + 13, y - 12)], '#d23b33')
            + window(x - 6, y - 10, 12, 5) + f'<path d="M{x+17:.1f} {y:.1f}v-9" stroke="{INK}" stroke-width="1.2"/><circle cx="{x+17:.1f}" cy="{y-11:.1f}" r="3" fill="#d23b33"/><text x="{x+17:.1f}" y="{y-9.6:.1f}" font-size="4" text-anchor="middle" fill="#fff" font-weight="700" font-family="Nunito,sans-serif">☕</text>')
def kindergarten(x, y):
    """the nursery school (MŠ): low cheerful building with a rainbow stripe and a sign"""
    s = (f'<ellipse cx="{x+4:.1f}" cy="{y+1.5:.1f}" rx="22" ry="3.5" fill="{SHADOW}" opacity=".55"/>'
         f'<rect x="{x-17:.1f}" y="{y-19:.1f}" width="34" height="19" fill="#fff1c9"/>'
         + ''.join(f'<rect x="{x-17+i*34/6:.1f}" y="{y-6:.1f}" width="{34/6+.2:.2f}" height="2.6" fill="{c}"/>' for i, c in enumerate(['#e0533d', '#f29a3a', '#f2c94c', '#6cbf6a', '#4a90d9', '#9b6bcc']))
         + snowroof([(x - 20, y - 18), (x - 13, y - 28), (x + 13, y - 28), (x + 20, y - 18)], '#e0533d')
         + ''.join(window(x - 15.5 + i * 6.2, y - 16, 4.4, 6) for i in range(5))
         + f'<rect x="{x-9:.1f}" y="{y-36:.1f}" width="18" height="8" rx="2" fill="#4a90d9"/><text x="{x:.1f}" y="{y-29.8:.1f}" font-size="6.2" text-anchor="middle" fill="#fff" font-family="Fredoka,Nunito,sans-serif" font-weight="700">MŠ</text>')
    return s
def slide(x, y):
    return (f'<path d="M{x-6:.1f} {y:.1f}v-16M{x-2:.1f} {y:.1f}v-16M{x-6:.1f} {y-5:.1f}h4M{x-6:.1f} {y-10:.1f}h4" stroke="#4a90d9" stroke-width="1.6"/>'
            f'<path d="M{x-2:.1f} {y-16:.1f}q6 2 9 10t6 6" fill="none" stroke="#f2c94c" stroke-width="3" stroke-linecap="round"/><rect x="{x-7:.1f}" y="{y-18:.1f}" width="6" height="2.5" rx="1" fill="#fff"/>')
def sandbox(x, y):
    return (f'<path d="M{x-9:.1f} {y:.1f}l3-5h12l3 5z" fill="#d9b98c" stroke="#a8673a" stroke-width="1.2"/><path d="M{x-6:.1f} {y-4:.1f}q6-3 12 0" fill="#fff"/>')
def playground(x, y):
    return (f'<path d="M{x-11:.1f} {y:.1f}L{x-7:.1f} {y-15:.1f}L{x-3:.1f} {y:.1f}M{x+6:.1f} {y:.1f}L{x+10:.1f} {y-15:.1f}L{x+14:.1f} {y:.1f}M{x-8:.1f} {y-15:.1f}h19" stroke="#d23b33" stroke-width="2" fill="none"/>'
            f'<path d="M{x-8:.1f} {y-16.5:.1f}h19" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/><path d="M{x:.1f} {y-15:.1f}v10M{x+4:.1f} {y-15:.1f}v10" stroke="{INK}" stroke-width=".8"/><rect x="{x-1:.1f}" y="{y-5:.1f}" width="6" height="1.8" fill="#2c5aa0"/>')
def shop(x, y):
    """the village grocery (samoobsluha): flat-roofed with a big shop window"""
    return (f'<ellipse cx="{x+4:.1f}" cy="{y+1.5:.1f}" rx="24" ry="4" fill="{SHADOW}" opacity=".55"/>'
            f'<rect x="{x-19:.1f}" y="{y-22:.1f}" width="38" height="22" fill="#f7f0e0"/>'
            f'<rect x="{x-21:.1f}" y="{y-26:.1f}" width="42" height="5" fill="#2f8a5a"/><rect x="{x-20:.1f}" y="{y-29:.1f}" width="40" height="4" rx="2" fill="#fff"/>'
            f'<rect x="{x-16:.1f}" y="{y-17:.1f}" width="20" height="11" fill="{WIN_LIT}"/><path d="M{x-6:.1f} {y-17:.1f}v11" stroke="#e8a83a" stroke-width="1"/>'
            + ''.join(f'<circle cx="{x-13+i*4.5:.1f}" cy="{y-8.5:.1f}" r="1.6" fill="{c}"/>' for i, c in enumerate(['#e0533d', '#f29a3a', '#6cbf6a', '#e0533d']))
            + f'<path d="M{x+7:.1f} {y:.1f}v-14h9v14z" fill="#9fc6e0"/><path d="M{x+11.5:.1f} {y-14:.1f}v14" stroke="#fff" stroke-width=".8"/>'
            f'<rect x="{x-17:.1f}" y="{y-38:.1f}" width="34" height="8" rx="2" fill="#2f8a5a"/><text x="{x:.1f}" y="{y-32:.1f}" font-size="5" text-anchor="middle" fill="#fff" font-family="Fredoka,Nunito,sans-serif" font-weight="700">SAMOOBSLUHA</text>')
def pub(x, y):
    """the village pub (hospoda): green, two storeys, with a beer-mug sign"""
    return (f'<ellipse cx="{x+4:.1f}" cy="{y+1.5:.1f}" rx="24" ry="4" fill="{SHADOW}" opacity=".55"/>'
            f'<rect x="{x-18:.1f}" y="{y-34:.1f}" width="36" height="34" fill="#8fc48a"/><rect x="{x-18:.1f}" y="{y-18:.1f}" width="36" height="1.6" fill="#6fa86c"/>'
            + snowroof([(x - 21, y - 33), (x - 12, y - 46), (x + 12, y - 46), (x + 21, y - 33)], '#8c3b32')
            + window(x - 14, y - 15, 7, 7) + window(x + 7, y - 15, 7, 7)
            + ''.join(window(x - 14 + i * 10.5, y - 30, 6, 7) for i in range(3))
            + f'<path d="M{x-4:.1f} {y:.1f}v-12a4 4 0 0 1 8 0v12z" fill="#7a4f36"/>'
            f'<path d="M{x+18:.1f} {y-24:.1f}h8M{x+24:.1f} {y-24:.1f}v3" stroke="{INK}" stroke-width="1.2"/>'
            f'<rect x="{x+20:.1f}" y="{y-21:.1f}" width="8" height="10" rx="1.5" fill="#f2b632" stroke="{INK}" stroke-width=".8"/><path d="M{x+20:.1f} {y-20:.1f}h8" stroke="#fff" stroke-width="2.4"/>'
            f'<path d="M{x+28:.1f} {y-19:.1f}q3 0 3 3t-3 3" fill="none" stroke="{INK}" stroke-width=".9"/>'
            f'<rect x="{x-14:.1f}" y="{y-54:.1f}" width="28" height="8" rx="2" fill="#2f6b3a"/><text x="{x:.1f}" y="{y-48:.1f}" font-size="5.4" text-anchor="middle" fill="#fff" font-family="Fredoka,Nunito,sans-serif" font-weight="700">HOSPODA</text>')
LANDMARKS = [('Obchod Enapo', shop, (-52, -6)), ('Hospoda Womická', pub, (18, -20)), ('Kostel sv. Jakuba', church, (-70, 16)), ('Obecní úřad', townhall, (-128, -10)), ('Hasičská zbrojnice', firestation, (6, 14)),
             ('Sokolovna', sokolovna, (58, -60)), ('Zastávka Omice', halt, (104, -2)), ('Občerstvení U přejezdu', kiosk, (-6, 12)),
             ]
LK = 2.3
lm_pts = []
LM_D, LM_DK = [], .32   # zoomed-in landmarks: (name, x, y, scale); scale against the overview's
LK_OF = {'Obchod Enapo': 1.9, 'Hospoda Womická': 1.9, 'Obecní úřad': 2.0}
for name, fn, (dx, dy) in LANDMARKS:
    x, y = POI[name]; x += dx; y += dy; k = LK_OF.get(name, LK); svg_ = fn(x, y)
    o = (y, str(scaled(x, y, k, svg_))); sprites.append(o); TAG[id(o)] = 'o'; lm_pts.append((x, y))
    # zoomed-in layer: smaller, and on the real building, so the houses round it can stand where they are
    rx, ry = POI[name]; dk = k * LM_DK
    d = (ry, f'<g transform="translate({rx:.1f} {ry:.1f}) scale({dk:.2f}) translate({-x:.1f} {-y:.1f})">{svg_}</g>'); sprites.append(d); TAG[id(d)] = 'd'
    LM_D.append((name, rx, ry, dk))
# kindergarten: building and its playground on the strip by the road (G7)
KGX, KGY = 1686, 1668
add(KGY, scaled(KGX, KGY, 1.9, kindergarten(KGX, KGY)))
flat.append(f'<path d="M{KGX-48} {KGY+12}h70l-6 50h-62z" fill="{SNOW2}" stroke="#e0b8a0" stroke-width="2.5" stroke-dasharray="4 3"/>')
add(KGY + 52, scaled(KGX - 24, KGY + 52, 1.6, playground(KGX - 24, KGY + 52)))
add(KGY + 40, scaled(KGX + 4, KGY + 40, 1.6, slide(KGX + 4, KGY + 40)))
add(KGY + 30, scaled(KGX - 30, KGY + 30, 1.6, sandbox(KGX - 30, KGY + 30)))
lm_pts += [(KGX, KGY), (KGX - 12, KGY + 45)]
sx, sy = POI['Zastávka Omice']
# footbridge: straddles the track where Nádražní street meets it
_fb = min(((math.hypot(x - 1379, y - 2434), x, y) for r_ in rail for (ax, ay), (bx, by) in zip(r_, r_[1:]) for x, y in [(ax + (bx - ax) * t / 20, ay + (by - ay) * t / 20) for t in range(21)]))
FBX, FBY = _fb[1], _fb[2] + 14
# train: cars laid along the real track (seen from above), each turned to the local rail direction
def polyline_at(p, dist):
    for (ax, ay), (bx, by) in zip(p, p[1:]):
        l = math.hypot(bx - ax, by - ay)
        if dist <= l: return ax + (bx - ax) * dist / l, ay + (by - ay) * dist / l, math.atan2(by - ay, bx - ax)
        dist -= l
    return None
def car_side(p1, p2, colour, loco):
    (ax, ay), (bx, by) = p1, p2
    L = math.hypot(bx - ax, by - ay) or 1; nx, ny = -(by - ay) / L, (bx - ax) / L
    if ny > 0: nx, ny = -nx, -ny                 # roof recedes "up" the picture, side faces the viewer
    Hc, dep, lift = 26, 13, 5                    # side height, roof depth, wheel clearance
    def P(t, h, d=0): return (ax + (bx - ax) * t + nx * d, ay + (by - ay) * t - lift - h + ny * d)
    def quad(*q): return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in q) + 'Z'
    darker = {'#d23b33': '#a52d27', '#f2c94c': '#d9a520'}[colour]
    s = f'<ellipse cx="{(ax+bx)/2+6:.1f}" cy="{(ay+by)/2+2:.1f}" rx="{L*.55:.1f}" ry="9" fill="{SHADOW}" opacity=".55" transform="rotate({math.degrees(math.atan2(by-ay, bx-ax)):.1f} {(ax+bx)/2+6:.1f} {(ay+by)/2+2:.1f})"/>'
    s += f'<path d="{quad(P(0, Hc), P(1, Hc), P(1, Hc, dep), P(0, Hc, dep))}" fill="{darker}"/>'
    s += f'<path d="{quad(P(.02, Hc + 2.5), P(.98, Hc + 2.5), P(.98, Hc + 1, dep - 1), P(.02, Hc + 1, dep - 1))}" fill="#fff"/>'
    s += f'<path d="{quad(P(0, 0), P(1, 0), P(1, Hc), P(0, Hc))}" fill="{colour}"/>'
    s += f'<path d="{quad(P(0, 0), P(1, 0), P(1, 4), P(0, 4))}" fill="{darker}"/>'
    n = 3 if loco else 4
    for k in range(n):
        t0 = (.12 if not loco else .08) + k * (.8 / 4); t1 = t0 + .12
        s += f'<path d="{quad(P(t0, 11), P(t1, 11), P(t1, 20), P(t0, 20))}" fill="{WIN_LIT}"/>'
    if loco:
        s += f'<path d="{quad(P(.82, 9), P(.95, 9), P(.95, 21), P(.82, 21))}" fill="#cfe7f5"/>'
        fx, fy = P(1, 6); s += f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="3" fill="#ffe9a0"/>'
    for t in (.2, .8):
        wx, wy = P(t, 0); s += f'<circle cx="{wx:.1f}" cy="{wy+1:.1f}" r="4.6" fill="{INK}"/><circle cx="{wx:.1f}" cy="{wy+1:.1f}" r="1.6" fill="#9fb0c0"/>'
    return s
def car_box(p1, p2, colour, loco):
    """a railway car as a small 3D box standing on the track: visible sides, a snowy roof, windows and wheels"""
    (ax, ay), (bx, by) = p1, p2
    L = math.hypot(bx - ax, by - ay) or 1; ux, uy = (bx - ax) / L, (by - ay) / L; nx, ny = -uy, ux
    w, Hc, lift = 10, 20, 4
    darker = {'#d23b33': '#a52d27', '#f2c94c': '#d9a520'}[colour]
    foot = [(ax + nx * w, ay + ny * w), (bx + nx * w, by + ny * w), (bx - nx * w, by - ny * w), (ax - nx * w, ay - ny * w)]
    up = lambda q, h: (q[0], q[1] - lift - h)
    def quad(*q): return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in q) + 'Z'
    s = f'<path d="{quad(*[(x + 5, y + 3) for x, y in foot])}" fill="{SHADOW}" opacity=".5"/>'
    cx, cy = (ax + bx) / 2, (ay + by) / 2
    for i in range(4):
        q1, q2 = foot[i], foot[(i + 1) % 4]
        mx, my = (q1[0] + q2[0]) / 2 - cx, (q1[1] + q2[1]) / 2 - cy
        if my <= 0: continue                                   # faces away from the viewer
        long_side = i in (0, 2)
        shade = colour if long_side else darker
        s += f'<path d="{quad(up(q1, 0), up(q2, 0), up(q2, Hc), up(q1, Hc))}" fill="{shade}" stroke="{darker}" stroke-width=".8"/>'
        def at(t, h): return up((q1[0] + (q2[0] - q1[0]) * t, q1[1] + (q2[1] - q1[1]) * t), h)
        s += f'<path d="{quad(at(0, 0), at(1, 0), at(1, 3.5), at(0, 3.5))}" fill="{darker}"/>'
        if long_side:
            n = 3 if loco else 4
            for k in range(n):
                t0 = .1 + k * .8 / n + .03; t1 = t0 + .8 / n - .08
                s += f'<path d="{quad(at(t0, 9), at(t1, 9), at(t1, 16), at(t0, 16))}" fill="{WIN_LIT}"/>'
            for t in (.18, .82):
                wx, wy = at(t, 0); s += f'<circle cx="{wx:.1f}" cy="{wy+1.5:.1f}" r="3.6" fill="{INK}"/>'
        elif loco and (q1, q2) in ((foot[1], foot[2]),):
            s += f'<path d="{quad(at(.15, 10), at(.85, 10), at(.85, 17), at(.15, 17))}" fill="#cfe7f5"/>'
            hx, hy = at(.5, 5); s += f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="2.6" fill="#ffe9a0"/>'
    roof = [up(q, Hc) for q in foot]
    s += f'<path d="{quad(*roof)}" fill="{darker}"/>'
    inset = [up((q[0] * .86 + cx * .14, q[1] * .86 + cy * .14), Hc + 1.5) for q in foot]
    s += f'<path d="{quad(*inset)}" fill="#fff" stroke="#e3edf6" stroke-width=".8" stroke-linejoin="round"/>'
    return s
def footbridge(x, y):
    """the pedestrian bridge at the station: a steel deck over the rails with a flight of stairs at each end"""
    D, Hd, Ls = 34, 34, 30          # half-span, deck height, stair run
    steel, dark = '#6f8798', '#4d6372'
    s = f'<ellipse cx="{x+6:.1f}" cy="{y+2:.1f}" rx="{D+Ls+6}" ry="5" fill="{SHADOW}" opacity=".5"/>'
    for px_ in (x - D + 3, x + D - 3):
        s += f'<rect x="{px_-2.5:.1f}" y="{y-Hd:.1f}" width="5" height="{Hd}" fill="{dark}"/>'
    for sgn in (-1, 1):
        x0, x1 = x + sgn * D, x + sgn * (D + Ls)
        s += f'<path d="M{x0:.1f} {y-Hd:.1f}L{x1:.1f} {y:.1f}L{x1:.1f} {y-5:.1f}L{x0:.1f} {y-Hd-5:.1f}z" fill="{steel}"/>'
        st = ''.join(f'L{x0+sgn*Ls*(i+1)/7:.1f} {y-Hd-5+(Hd)*(i)/7:.1f}L{x0+sgn*Ls*(i+1)/7:.1f} {y-Hd-5+Hd*(i+1)/7:.1f}' for i in range(7))
        s += f'<path d="M{x0:.1f} {y-Hd-5:.1f}{st}" fill="none" stroke="#fff" stroke-width="2.2" stroke-linejoin="round"/>'
        s += f'<path d="M{x0:.1f} {y-Hd-15:.1f}L{x1:.1f} {y-10:.1f}M{x1:.1f} {y-10:.1f}v10" stroke="{dark}" stroke-width="1.6" fill="none"/>'
    s += f'<rect x="{x-D:.1f}" y="{y-Hd-5:.1f}" width="{2*D}" height="6" fill="{steel}"/><rect x="{x-D-1:.1f}" y="{y-Hd-7.5:.1f}" width="{2*D+2}" height="3.5" rx="1.7" fill="#fff"/>'
    s += f'<path d="M{x-D:.1f} {y-Hd-15:.1f}h{2*D}" stroke="{dark}" stroke-width="1.6"/>'
    s += ''.join(f'<path d="M{x-D+i*2*D/8:.1f} {y-Hd-15:.1f}v10" stroke="{dark}" stroke-width="1.1"/>' for i in range(9))
    return s
add(FBY + 14, footbridge(FBX, FBY))
cand = []
for r_ in rail:
    acc = 0
    for (ax, ay), (bx, by) in zip(r_, r_[1:]):
        l = math.hypot(bx - ax, by - ay)
        for t in (0, .5):
            px_, py_ = ax + (bx - ax) * t, ay + (by - ay) * t
            cand.append((math.hypot(px_ - (sx + 120), py_ - (sy + 190)), r_, acc + l * t))   # south of the station, clear of the footbridge
        acc += l
_, line_, s0 = min(cand, key=lambda c: c[0])
total = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(line_, line_[1:]))
step = 60; start = max(0, min(total - 3 * step, s0 - step))
CL = step - 7
for i, col in enumerate(['#f2c94c', '#f2c94c', '#d23b33']):
    q1, q2 = polyline_at(line_, start + i * step - CL / 2), polyline_at(line_, start + i * step + CL / 2)
    if q1 and q2: add(max(q1[1], q2[1]) + 12, car_box(q1[:2], q2[:2], col, i == 2))

# ---------- things placed by grid cell (user's directions) ----------
def free_spot(c, margin=30, pref=None):
    """Point in grid cell c farthest from buildings, roads and landmarks (optionally biased towards pref=(fx, fy) in 0..1)."""
    x0, y0, x1, y1 = cell_box(c); best = None
    for i in range(13):
        for j in range(13):
            x, y = x0 + margin + (x1 - x0 - 2 * margin) * i / 12, y0 + margin + (y1 - y0 - 2 * margin) * j / 12
            if on_road(x, y, 22): continue
            d = min([math.hypot(x - b[1], y - b[2]) for b in D['b']] + [math.hypot(x - a, y - b) + 30 for a, b in lm_pts] + [400])
            if pref: d -= 120 * math.hypot((x - x0) / (x1 - x0) - pref[0], (y - y0) / (y1 - y0) - pref[1])
            if best is None or d > best[0]: best = (d, x, y)
    return best[1], best[2]
KEEP_OUT = []          # (x, y, r): no house icons or trees here
KEEP_OUT.append((POI['Sokolovna'][0] + 58, POI['Sokolovna'][1] - 80, 72)); SOKOL_KO = KEEP_OUT[-1]   # the wide Sokol hall (overview only: the zoomed-in hall has its box)
KEEP_OUT.append((FBX, FBY - 10, 62))   # the station footbridge
def herd(c, kinds, spread=34, pref=None, anchor=None, keep=None):
    cx_, cy_ = anchor or free_spot(c, pref=pref); out = []
    for k, (fn, args, dx, dy) in enumerate(kinds):
        x, y = cx_ + dx * spread, cy_ + dy * spread
        add(y, scaled(x, y, 2.3, fn(x, y, *args))); out.append((x, y))
    KEEP_OUT.append((cx_, cy_, keep or spread * 2.2))
    return out

def road_gap(x, y):
    """distance from (x, y) to the nearest drawn road edge (negative on the road)"""
    best = 1e9
    for (ax, ay), (bx, by), hw in SEGS:
        dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy or 1e-9
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / l2))
        best = min(best, math.hypot(x - ax - dx * t, y - ay - dy * t) - hw)
    return best
def oblique(cx, cy, L, W, skew=.2, k=.5, turn=False):
    """pitch coordinates (u along, v across) -> map, seen from the south at an angle; turn: long side going away from us"""
    if turn: return lambda u, v: (cx + v + u * skew, cy + u * k)
    return lambda u, v: (cx + u + v * skew, cy + v * k)
def fits(P, L, W, gap):
    return all(road_gap(*P(u * L / 2, v * W / 2)) > gap for u in (-1, -.5, 0, .5, 1) for v in (-1, 0, 1))
def best_fit(c, L0, W0, gap, step=6, near=None, turn=False, ymax=None):
    """largest pitch (keeping the L:W ratio) that fits in grid cell c between the roads"""
    x0, y0, x1, y1 = cell_box(c)
    for sc in [1 - i * .05 for i in range(14)]:
        L, W = L0 * sc, W0 * sc; cands = []
        for cx in range(int(x0 - 40), int(x1 + 40), step):
            for cy in range(int(y0), int(y1), step):
                P = oblique(cx, cy, L, W, turn=turn)
                if in_cell(c, cx, cy) and (ymax is None or cy <= ymax) and fits(P, L, W, gap): cands.append((road_gap(cx, cy), cx, cy))
        if cands:
            if near: cands = [(-math.hypot(cx - near[0], cy - near[1]), cx, cy) for _, cx, cy in cands]
            _, cx, cy = max(cands); return cx, cy, L, W
    raise SystemExit('nothing fits in ' + c)
def pitch3d(cx, cy, L, W, goals=True, grass=('#cfe3c8', '#c3dbbb'), lw=3, slab=6, turn=False):
    """a snow-dusted pitch seen from the side: slab edge, mown stripes, lines, upright goals"""
    P = oblique(cx, cy, L, W, turn=turn); q = lambda pts: 'M' + 'L'.join('%.1f %.1f' % P(u, v) for u, v in pts) + 'Z'
    hl, hw_ = L / 2, W / 2
    out = [f'<path d="{q([(-hl-6, -hw_-6), (hl+6, -hw_-6), (hl+6, hw_+6), (-hl-6, hw_+6)])}" fill="#dfeaf3"/>',
           (lambda a, b: '<path d="M%.1f %.1fL%.1f %.1fl0 %d L%.1f %.1fz" fill="#c3d3e2"/>' % (*a, *b, slab, a[0], a[1] + slab))(*((P(hl+6, -hw_-6), P(hl+6, hw_+6)) if turn else (P(-hl-6, hw_+6), P(hl+6, hw_+6)))),
           f'<path d="{q([(-hl, -hw_), (hl, -hw_), (hl, hw_), (-hl, hw_)])}" fill="{grass[0]}"/>']
    n = 8
    out += [f'<path d="{q([(-hl + i * L / n, -hw_), (-hl + (i + .5) * L / n, -hw_), (-hl + (i + .5) * L / n, hw_), (-hl + i * L / n, hw_)])}" fill="{grass[1]}"/>' for i in range(n)]
    ln = f'fill="none" stroke="#fff" stroke-width="{lw}" stroke-linejoin="round"'
    out.append(f'<path d="{q([(-hl, -hw_), (hl, -hw_), (hl, hw_), (-hl, hw_)])}" {ln}/>')
    out.append('<path d="M%.1f %.1fL%.1f %.1f" %s/>' % (*P(0, -hw_), *P(0, hw_), ln))
    if goals:
        r = W * .15
        out.append('<path d="M' + 'L'.join('%.1f %.1f' % P(r * math.cos(t / 12 * math.tau), r * math.sin(t / 12 * math.tau)) for t in range(12)) + f'Z" {ln}/>')
        for sg in (-1, 1):
            bw, bd = W * .24, L * .15
            out.append(f'<path d="{q([(sg * hl, -bw), (sg * (hl - bd), -bw), (sg * (hl - bd), bw), (sg * hl, bw)])}" {ln}/>')
    flat.append(''.join(out))
    return P
def goal3d(P, u, gw, gh, sg):
    """upright goal frame at the end line u, opening towards the pitch centre"""
    (ax, ay), (bx, by) = P(u, -gw / 2), P(u, gw / 2); (cx_, cy_), (dx_, dy_) = P(u + sg * gw * .35, -gw / 2), P(u + sg * gw * .35, gw / 2)
    net = ''.join('<path d="M%.1f %.1fL%.1f %.1f" stroke="#c4d2df" stroke-width=".8"/>' % (ax + (bx - ax) * t, ay + (by - ay) * t - gh, cx_ + (dx_ - cx_) * t, cy_ + (dy_ - cy_) * t) for t in (.2, .4, .6, .8))
    return (f'<path d="M{cx_:.1f} {cy_:.1f}L{ax:.1f} {ay-gh:.1f}L{bx:.1f} {by-gh:.1f}L{dx_:.1f} {dy_:.1f}z" fill="#ffffff" opacity=".55"/>{net}'
            f'<path d="M{ax:.1f} {ay:.1f}V{ay-gh:.1f}L{bx:.1f} {by-gh:.1f}V{by:.1f}" fill="none" stroke="#fff" stroke-width="3.2" stroke-linejoin="round"/>'
            f'<path d="M{ax:.1f} {ay:.1f}V{ay-gh:.1f}L{bx:.1f} {by-gh:.1f}V{by:.1f}" fill="none" stroke="{INK}" stroke-width=".8" opacity=".5"/>')

# football pitch in E9: as big as fits between the roads, seen from the side
PCX, PCY, PL, PW = best_fit('E9', 120, 76, -2, step=3, near=(1462, 1905), ymax=1946)
PL0 = PL; PL, PW = PL * .72, PW * .72   # a bit smaller than fits, so that it leaves the houses beside it free
PP = pitch3d(PCX, PCY, PL, PW)
for sg in (-1, 1):
    gx, gy = PP(sg * PL / 2, 0); add(gy + PW * .1, goal3d(PP, sg * PL / 2, PW * .3, 13, -sg))
for u, v in ((-1, -1), (1, -1), (-1, 1), (1, 1)):     # corner flags
    fx, fy = PP(u * PL / 2, v * PW / 2); add(fy, f'<path d="M{fx:.1f} {fy:.1f}v-10" stroke="{INK}" stroke-width="1"/><path d="M{fx:.1f} {fy-10:.1f}l6 2-6 2z" fill="#f2c94c"/>')
bx_, by_ = PP(PL * .12, PW * .1)
add(by_, scaled(bx_, by_, 1.4, '<circle cx="{0}" cy="{1}" r="3.2" fill="#fff" stroke="{2}" stroke-width="1"/><path d="M{0} {3}l1.6 1.4-.6 2h-2l-.6-2z" fill="{2}"/>'.format(round(bx_, 1), round(by_ - 3, 1), INK, round(by_ - 4.6, 1))))
KEEP_OUT.append((PCX, PCY, PL0 * .64)); PITCH_KO = KEEP_OUT[-1]   # (the overview keeps the old room round it; the zoomed-in houses use the pitch's own size)

# F10: small (tennis) court between the roads, by the real sports ground
CCX, CCY, CL, CW = best_fit('F10', 52, 28, -6, step=2, near=(1582, 2165), turn=True)
CP = pitch3d(CCX, CCY, CL, CW, goals=False, grass=('#d9c2a8', '#d2b99c'), lw=2, slab=4, turn=True)
(n1x, n1y), (n2x, n2y) = CP(0, -CW / 2 - 3), CP(0, CW / 2 + 3)
add(n2y, f'<path d="M{n1x:.1f} {n1y-7:.1f}L{n2x:.1f} {n2y-7:.1f}" stroke="#fff" stroke-width="5" stroke-linecap="round"/><path d="M{n1x:.1f} {n1y:.1f}V{n1y-8:.1f}L{n2x:.1f} {n2y-8:.1f}V{n2y:.1f}" fill="none" stroke="{INK}" stroke-width="1.4"/>'
    f'<path d="M{n1x:.1f} {n1y-6:.1f}L{n2x:.1f} {n2y-6:.1f}M{n1x:.1f} {n1y-3:.1f}L{n2x:.1f} {n2y-3:.1f}" stroke="{INK}" stroke-width=".6" opacity=".6"/>')
KEEP_OUT.append((CCX, CCY, CL * .6))

# playground just left of the cemetery
for cx_, cy_, cr in CEM:
    PX2, PY2 = max(((-math.hypot(x - cx_ + 72, y - cy_ - 10), x, y) for x in range(int(cx_ - 160), int(cx_ - 50), 3) for y in range(int(cy_ - 40), int(cy_ + 41), 3)
                    if min(road_gap(x + dx, y) for dx in (-16, 0, 18)) > 6))[1:]
    add(PY2, scaled(PX2, PY2, 1.9, playground(PX2, PY2))); KEEP_OUT.append((PX2, PY2, 30)); KEEP_OUT.append((cx_, cy_, cr))

# radio transmitter tower in C3, where the tree by the end of the road was
C3_TREES = [t for t in sprites if isinstance(t[1], tuple) and in_cell('C3', t[1][1], t[1][2])]
TX, TY = (C3_TREES[0][1][1], C3_TREES[0][1][2]) if C3_TREES else free_spot('C3')
sprites[:] = [t for t in sprites if t not in C3_TREES]
def tower(x, y):
    H_, w0 = 64, 9   # plain galvanised lattice mast
    s = f'<ellipse cx="{x+10:.1f}" cy="{y+1.5:.1f}" rx="16" ry="3" fill="{SHADOW}" opacity=".6"/>'
    for k in range(8):   # red/white bands of a tapering lattice mast
        t0, t1 = k / 8, (k + 1) / 8; wa, wb = w0 * (1 - t0 * .78), w0 * (1 - t1 * .78)
        ya, yb = y - H_ * t0, y - H_ * t1
        s += f'<path d="M{x-wa:.1f} {ya:.1f}L{x-wb:.1f} {yb:.1f}H{x+wb:.1f}L{x+wa:.1f} {ya:.1f}z" fill="{"#9ba7b3" if k % 2 == 0 else "#c5ced7"}" stroke="{INK}" stroke-width=".8"/>'
        s += f'<path d="M{x-wa:.1f} {ya:.1f}L{x+wb:.1f} {yb:.1f}M{x+wa:.1f} {ya:.1f}L{x-wb:.1f} {yb:.1f}" stroke="{INK}" stroke-width=".6" opacity=".55"/>'
    yt = y - H_
    s += (f'<path d="M{x:.1f} {yt:.1f}v-12" stroke="{INK}" stroke-width="1.6"/><circle cx="{x:.1f}" cy="{yt-13:.1f}" r="1.8" fill="#8995a1"/>'
          f'<rect x="{x-7:.1f}" y="{yt+10:.1f}" width="5" height="9" rx="2" fill="#e6edf3" stroke="{INK}" stroke-width=".8"/><rect x="{x+2:.1f}" y="{yt+20:.1f}" width="5" height="9" rx="2" fill="#e6edf3" stroke="{INK}" stroke-width=".8"/>'
          + ''.join(f'<path d="M{x+side*13:.1f} {yt-4-k*5:.1f}q{side*5:.1f} 5 0 10" fill="none" stroke="#9fb0c0" stroke-width="1.2" stroke-linecap="round"/>' for side in (-1, 1) for k in range(1))
          + f'<rect x="{x-10:.1f}" y="{y-9:.1f}" width="14" height="9" fill="#c9c2b8"/><path d="M{x-11:.1f} {y-9:.1f}h16l-2-3h-12z" fill="#fff"/>')
    return s
add(TY, scaled(TX, TY, 2.2, tower(TX, TY)))
KEEP_OUT.append((TX, TY, 30))
g9b = cell_box('G9')      # a second, smaller mast in the top-left corner of G9
T2X, T2Y = min(((math.hypot(x - g9b[0] - 22, y - g9b[1] - 30), x, y) for x in range(int(g9b[0]) + 8, int(g9b[0]) + 90, 3) for y in range(int(g9b[1]) + 14, int(g9b[1]) + 90, 3)
                if road_gap(x, y) > 6 and road_gap(x - 12, y) > 4 and min(math.hypot(x - b[1], y - b[2]) for b in D['b']) > 26))[1:]
add(T2Y, scaled(T2X, T2Y, 1.4, tower(T2X, T2Y)))
KEEP_OUT.append((T2X, T2Y, 22))

# animals
def horse(x, y, body, patch=None, mane='#3b2a20', flip=1):
    p = ''
    ol = f' stroke="#9fb0c0" stroke-width="1.1"' if body.lower() in ('#ffffff', '#f4f6f8') else ''
    if patch:
        p = (f'<path d="M-9-15q4-4 9-1q2 5-3 7q-5 1-6-6z" fill="{patch}"/><path d="M4-16q5-2 8 2q-1 5-6 5z" fill="{patch}"/>'
             f'<path d="M14-22q4-3 6 1l-3 5z" fill="{patch}"/>')
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({flip} 1)"><ellipse cx="0" cy="1" rx="15" ry="2.4" fill="{SHADOW}" opacity=".6"/>'
            f'<path d="M-10-10v10M-6-10v10M7-10v10M11-10v10" stroke="{body}" stroke-width="2.8" stroke-linecap="round"/>'
            f'<path d="M-10 -1v1M-6-1v1M7-1v1M11-1v1" stroke="#3b2a20" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M-14-16q-6 3-5 12" fill="none" stroke="{mane}" stroke-width="3" stroke-linecap="round"/>'
            f'<ellipse cx="0" cy="-14" rx="14" ry="7" fill="{body}"{ol}/>{p}'
            f'<path d="M9-17L15-29q3-4 6-1l4 6q1 3-2 4l-6-1-3 6z" fill="{body}"{ol}/><ellipse cx="0" cy="-14" rx="13.4" ry="6.4" fill="{body}"/>'
            f'<path d="M14-28q-4 4-6 11" fill="none" stroke="{mane}" stroke-width="3" stroke-linecap="round"/><path d="M17-31l1-4 2 4z" fill="{body}"/>'
            f'<circle cx="20" cy="-27" r="1" fill="#2a1d14"/><path d="M14-15h4" stroke="#fff" stroke-width="1.4" opacity=".0"/></g>')
def fallow_deer(x, y, flip=1):
    spots = ''.join(f'<circle cx="{sx}" cy="{sy}" r="1.3" fill="#fff8ec"/>' for sx, sy in [(-8, -15), (-4, -16), (0, -15), (4, -16), (-6, -12), (-1, -12), (3, -12.5)])
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({flip} 1)"><ellipse cx="0" cy="1" rx="13" ry="2.2" fill="{SHADOW}" opacity=".6"/>'
            f'<path d="M-8-9v9M-5-9v9M5-9v9M8-9v9" stroke="#a8673a" stroke-width="2.2" stroke-linecap="round"/>'
            f'<ellipse cx="0" cy="-13" rx="12" ry="6" fill="#b8733f"/><ellipse cx="0" cy="-9.5" rx="9" ry="2.2" fill="#f3e2c8"/>{spots}'
            f'<path d="M-12-15q-3 0-2 4" fill="none" stroke="#fff8ec" stroke-width="2.4" stroke-linecap="round"/><path d="M-12.5-15.5q-1.5 1-1 3.5" stroke="#2a1d14" stroke-width="1"/>'
            f'<path d="M8-16l5-10q2-2 4 0l3 4q0 2-2 2h-4l-3 5z" fill="#b8733f"/><circle cx="16.5" cy="-23.5" r=".9" fill="#2a1d14"/>'
            f'<path d="M13-26q-3-6-1-10M13-31l-4-2M13-34l-3-3" fill="none" stroke="#8a5a3a" stroke-width="1.6" stroke-linecap="round"/>'
            f'<path d="M12-35q-4-4 0-7q3 2 3 6z" fill="#c9a27a"/><path d="M15-26q2-7 6-9M17-31l4 0" fill="none" stroke="#8a5a3a" stroke-width="1.6" stroke-linecap="round"/>'
            f'<path d="M20-35q4-3 6 1q-3 3-6 1z" fill="#c9a27a"/></g>')

def sheep(x, y, flip=1, wool=('#b27c52', '#c48d60', '#d6a275'), face='#3b2a20'):
    w1, w2, w3 = wool
    fluff = ''.join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}"/>' for cx, cy, r, c in
                    [(-6, -10, 6, w1), (0, -13, 6.5, w2), (6, -10, 6, w1), (-3, -7, 6, w2), (4, -7, 6, w2), (-1, -15.5, 4, w3), (-6, -12.5, 2.6, w3)])
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({flip} 1)"><ellipse cx="1" cy="0.5" rx="12" ry="2.2" fill="{SHADOW}" opacity=".6"/>'
            f'<path d="M-6 -3v3M-2 -3v3M3 -3v3M7 -3v3" stroke="#3b2a20" stroke-width="1.8" stroke-linecap="round"/>{fluff}'
            f'<path d="M0-19q-6 1-6 4q3-2 6-2q3 0 6 2q0-3-6-4z" fill="#fff"/>'
            f'<ellipse cx="11" cy="-12" rx="3.6" ry="4.4" fill="{face}"/><ellipse cx="8.4" cy="-14.5" rx="2" ry="1" fill="{face}" transform="rotate(-30 8.4 -14.5)"/>'
            f'<circle cx="12.2" cy="-13" r=".8" fill="#fff"/></g>')
WHITE = ('#e9eef3', '#ffffff', '#ffffff')
def near_road_spot(c, pref, want=14):
    """point in cell c right beside a drawn road, biased towards pref=(fx, fy) and away from houses"""
    x0, y0, x1, y1 = cell_box(c); best = None
    for i in range(25):
        for j in range(25):
            x, y = x0 + 10 + (x1 - x0 - 20) * i / 24, y0 + 10 + (y1 - y0 - 20) * j / 24
            g = road_gap(x, y)
            if g < want: continue
            sc = -abs(g - want - 14) * 2 - 160 * math.hypot((x - x0) / (x1 - x0) - pref[0], (y - y0) / (y1 - y0) - pref[1]) \
                 + min([math.hypot(x - b[1], y - b[2]) for b in D['b']] + [60])
            if best is None or sc > best[0]: best = (sc, x, y)
    return best[1], best[2]
BROWN_H = ('#8b5a35', None, '#3b2a20')
# brown sheep: bottom of H7, all on the lower side of the field path that crosses the cell
herd('H7', [(sheep, (1,), -1.2, -.3), (sheep, (-1,), .3, .5), (sheep, (1,), 1.0, -.2)], anchor=(1912, 1757))
# I8: two horses, one brown and one white, along the left border of the cell
i8x0, i8y0, i8x1, i8y1 = cell_box('I8')
herd('I8', [(horse, BROWN_H + (1,), 0, -.55), (horse, ('#f4f6f8', None, '#c9b9a6', 1), .35, .6)], anchor=(i8x0 + 36, (i8y0 + i8y1) / 2 + 10))
# G9: brown horses on the left of the cell
g9 = cell_box('G9')
herd('G9', [(horse, BROWN_H + (1,), -.3, -.45), (horse, ('#a0663c', None, '#3b2a20', -1), .4, .45)], anchor=(g9[0] - 22, g9[3] - 20))
# white sheep and a fallow deer at the top of G10, beside the road
# white sheep and the fallow deer at the top of G10, above (north of) the field track that crosses the cell
herd('G10', [(sheep, (1, WHITE, '#3b4a5c'), -.8, -.15), (sheep, (-1, WHITE, '#3b4a5c'), .45, -.45), (sheep, (1, WHITE, '#3b4a5c'), -.25, .55),
             (fallow_deer, (-1,), 1.25, 1.55)], spread=34, anchor=(1772, 2128), keep=26)
sprites[:] = [t for t in sprites if not (isinstance(t[1], tuple) and math.hypot(t[1][1] - 1784, t[1][2] - 2140) < 72)]   # no trees through the pasture
sprites[:] = [t for t in sprites if not (isinstance(t[1], tuple) and any(math.hypot(t[1][1] - kx, t[1][2] - ky) < kr for kx, ky, kr in KEEP_OUT))]

# house numbers (OSM addr:housenumber points, see addr.json) for the grid image: each goes to the icon of its building's cluster
ADDR = json.loads((ROOT / 'addr.json').read_text())
bcent = []
for b in D['b']:
    a = pairs(b[1:]); bcent.append((sum(p[0] for p in a) / len(a), sum(p[1] for p in a) / len(a)))
numbers = {}
for num, ax, ay in ADDR:
    d, bx, by = min((math.hypot(ax - x, ay - y), x, y) for x, y in bcent)
    k = (int(bx // 64), int(by // 64))
    if d < 45: numbers.setdefault(k, []).append(num)
def numkey(n): return (n.startswith('ev'), int(''.join(ch for ch in n if ch.isdigit()) or 0))
BOOTHS = {'ev.13'}   # little wooden cottages, not houses
GONE = {'ev.58', 'ev.67'}   # cottages above the sheep pasture: removed on request
APARTMENTS = {'244'}                    # two-storey flat-roofed block of flats
def booth(x, y):
    return (f'<ellipse cx="{x+2:.1f}" cy="{y+1:.1f}" rx="13" ry="2.4" fill="{SHADOW}" opacity=".5"/>'
            f'<rect x="{x-9:.1f}" y="{y-12:.1f}" width="18" height="12" fill="#b07a4a"/>'
            + ''.join(f'<path d="M{x-9:.1f} {y-12+i*3:.1f}h18" stroke="#8c5a32" stroke-width=".8"/>' for i in range(1, 4))
            + snowroof([(x - 12, y - 11), (x, y - 21), (x + 12, y - 11)], '#6b4a2e')
            + f'<path d="M{x+1:.1f} {y:.1f}v-7h5v7z" fill="#6b4a2e"/>' + window(x - 6.5, y - 9, 4.5, 4.5))
def apartments(x, y):
    W, H_ = 66, 34; wall = '#e8d9f0'
    s = f'<ellipse cx="{x+6:.1f}" cy="{y+1.5:.1f}" rx="{W*.62:.1f}" ry="5" fill="{SHADOW}" opacity=".55"/>'
    s += f'<rect x="{x-W/2:.1f}" y="{y-H_:.1f}" width="{W}" height="{H_}" fill="{wall}"/><rect x="{x-W/2:.1f}" y="{y-H_/2-1:.1f}" width="{W}" height="2" fill="#cdbbd9"/>'
    s += ''.join(window(x - W / 2 + 4 + i * (W - 8) / 7, y - H_ + 5 + r * H_ / 2, 5.6, 6.5) for i in range(7) for r in range(2) if not (r == 1 and i == 3))
    s += f'<path d="M{x-3.5:.1f} {y:.1f}v-11h7v11z" fill="#6b5a7a"/>'
    s += f'<rect x="{x-W/2-2:.1f}" y="{y-H_-3:.1f}" width="{W+4}" height="4" fill="#9a8aa8"/><rect x="{x-W/2-1:.1f}" y="{y-H_-6.5:.1f}" width="{W+2}" height="4.5" rx="2.2" fill="#fff"/>'
    return s + f'<path d="M{x-W*.6:.1f} {y+1:.1f}q{W*.3:.1f} -6 {W*.6:.1f} -1q{W*.3:.1f} -5 {W*.6:.1f} 1z" fill="#fff"/>'

# houses: footprints grouped on a coarse grid, then nudged off the (now wide) roads
cells = {}
for b in D['b']:
    a = pairs(b[1:]); cx = sum(p[0] for p in a) / len(a); cy = sum(p[1] for p in a) / len(a)
    if b[0] == 'church' or not inview(cx, cy, 40): continue
    A = area(a); k = (int(cx // 64), int(cy // 64))
    c = cells.setdefault(k, [0, 0, 0, 0, 0]); c[0] += cx * A; c[1] += cy * A; c[2] += A; c[3] += 1; c[4] += (b[0] == 'barn')
placed = []; icon_of = {}
_n_before_houses = len(sprites)
for k, (sx_, sy_, A, n, barns) in sorted(cells.items(), key=lambda kv: -kv[1][2]):
    x, y = sx_ / A, sy_ / A
    if any(math.hypot(x - lx, y - ly) < 80 for lx, ly in lm_pts): continue
    w = max(32, min(44, 22 + A ** .5 * .45))
    x, y = off_road(x, y, w * .45)
    if any(math.hypot(x - lx, y - ly) < 80 for lx, ly in lm_pts): continue   # pushed off the road onto a landmark
    if any(math.hypot(x - kx, y - ky) < kr + w * .5 for kx, ky, kr in KEEP_OUT): continue   # pastures, pitch, tower
    if (in_cell('G10', x, y) or math.hypot(x - 1772, y - 2128) < 100) and 'ev.74' not in numbers.get(k, []): continue   # the sheep pasture
    if any(math.hypot(x - px, y - py) < w * .9 for px, py in placed): continue
    if set(numbers.get(k, [])) & GONE: continue
    placed.append((x, y)); icon_of[k] = (x, y + 4, w); ns = set(numbers.get(k, []))
    if ns & BOOTHS: add(y + 4, scaled(x, y + 4, 1.3, booth(x, y + 4)))
    elif ns & APARTMENTS: add(y + 4, apartments(x, y + 4))
    else: add(y + 4, shed(x, y + 4, min(48, 28 + A ** .5 * .4)) if barns == n else house(x, y + 4, w, rnd.choice([0, 0, 1, 2])))
sprites[_n_before_houses:] = [t for t in sprites[_n_before_houses:] if TAG.get(id(t)) != 'd']   # the detail layer draws its own houses
for t in sprites[_n_before_houses:]: TAG[id(t)] = 'o'

# one white sheep just above the bottom house of C8 (no. 334)
for k, ns in numbers.items():
    if '334' in ns and k in icon_of:
        x334, y334, _ = icon_of[k]
        shx, shy = x334 - 34, y334 - 8
        for _ in range(12):
            if road_gap(shx, shy) > 0: break
            shy -= 2
        add(shy, scaled(shx, shy, 1.8, sheep(shx, shy, 1, WHITE, '#3b4a5c')))
        sprites[:] = [t for t in sprites if not (isinstance(t[1], tuple) and math.hypot(t[1][1] - shx, t[1][2] - shy) < 60)]

NUM_LABELS = []
SHOW_NUMBERS = False   # house-number labels on the grid image: switched off on request
for k, ns in numbers.items():
    if k not in icon_of: continue
    ns = sorted(set(ns), key=numkey); x, y, w = icon_of[k]
    NUM_LABELS.append((x, y + 6, ', '.join(ns[:3]) + (f' +{len(ns) - 3}' if len(ns) > 3 else '')))


# a group of trees just right of cottage no. 74
for k, ns in numbers.items():
    if 'ev.74' in ns and k in icon_of:
        x74, y74, _ = icon_of[k]
        for dx, dy, kind in ((52, -14, 'leaf'), (80, -2, 'pine'), (66, 18, 'leaf'), (100, 12, 'leaf'), (92, -24, 'bare')):
            TREES.append((x74 + dx, y74 + dy)); sprites.append((y74 + dy, (kind, x74 + dx, y74 + dy, rnd.uniform(46, 56))))

# ---------- winter fun: skaters, snowman, snowplough, sledging ----------
def skater(x, y, c, flip=1):
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({flip} 1)"><ellipse cx="2" cy="1" rx="9" ry="1.6" fill="{SHADOW}" opacity=".5"/>'
            f'<path d="M-2 0l3-10M4 0l-1-10" stroke="{INK}" stroke-width="2.2" stroke-linecap="round"/><path d="M-5 0h6M2 0h6" stroke="#9fb0c0" stroke-width="1.2"/>'
            f'<path d="M-3-10h8l-1-11h-6z" fill="{c}"/><path d="M-2-18l-7 5M4-18l7-3" stroke="{c}" stroke-width="2.6" stroke-linecap="round"/>'
            f'<circle cx="1" cy="-24" r="3.8" fill="#f2c9a8"/><path d="M-3-25a4 4 0 0 1 8 0z" fill="#d23b33"/><circle cx="1" cy="-29.5" r="1.6" fill="#fff"/>'
            f'<path d="M-2-20h7" stroke="#fff" stroke-width="2"/></g>')
def snowman(x, y):
    return (f'<ellipse cx="{x+5:.1f}" cy="{y+1:.1f}" rx="13" ry="2.4" fill="{SHADOW}" opacity=".6"/><circle cx="{x:.1f}" cy="{y-9:.1f}" r="10" fill="#fff" stroke="#d3e2ef" stroke-width="1.2"/>'
            f'<circle cx="{x:.1f}" cy="{y-24:.1f}" r="7" fill="#fff" stroke="#d3e2ef" stroke-width="1.2"/><path d="M{x:.1f} {y-24:.1f}l7 1.5-7 1.5z" fill="#f08a3a"/>'
            f'<circle cx="{x-2.5:.1f}" cy="{y-26:.1f}" r="1" fill="{INK}"/><circle cx="{x+2.2:.1f}" cy="{y-26.5:.1f}" r="1" fill="{INK}"/><path d="M{x-6:.1f} {y-30:.1f}h12l-2-8h-8z" fill="{INK}"/>'
            f'<path d="M{x-6:.1f} {y-18.5:.1f}h12" stroke="#d23b33" stroke-width="3" stroke-linecap="round"/><path d="M{x+4:.1f} {y-18:.1f}l2 7" stroke="#d23b33" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M{x-9:.1f} {y-14:.1f}l-9-7M{x+9:.1f} {y-14:.1f}l8-8" stroke="{TRUNK}" stroke-width="1.6" stroke-linecap="round"/><circle cx="{x:.1f}" cy="{y-11:.1f}" r="1.2" fill="{INK}"/><circle cx="{x:.1f}" cy="{y-6:.1f}" r="1.2" fill="{INK}"/>')
def plough(x, y):
    return (f'<ellipse cx="{x:.1f}" cy="{y+1:.1f}" rx="20" ry="2.4" fill="{SHADOW}" opacity=".6"/><path d="M{x-20:.1f} {y-2:.1f}l6-12h4v14z" fill="#9fb0c0"/>'
            f'<rect x="{x-10:.1f}" y="{y-16:.1f}" width="28" height="13" rx="2.5" fill="#f2a33a"/><rect x="{x+4:.1f}" y="{y-26:.1f}" width="13" height="11" rx="2" fill="#f2a33a"/>'
            f'<rect x="{x+6.5:.1f}" y="{y-24:.1f}" width="8" height="6" rx="1" fill="#cfe7f5"/><rect x="{x+8:.1f}" y="{y-29:.1f}" width="5" height="3" rx="1" fill="#d23b33"/>'
            f'<circle cx="{x-4:.1f}" cy="{y-2:.1f}" r="4" fill="{INK}"/><circle cx="{x+12:.1f}" cy="{y-2:.1f}" r="4" fill="{INK}"/><path d="M{x-24:.1f} {y-1:.1f}q-4-6 2-10" stroke="#fff" stroke-width="4" fill="none" stroke-linecap="round"/>')
def sledder(x, y, c):
    return (f'<g transform="translate({x:.1f} {y:.1f}) rotate(14)"><path d="M-12 0h22q4 0 5-4" stroke="#7a4f36" stroke-width="2.2" fill="none"/><rect x="-11" y="-4" width="20" height="3" fill="#b4473a"/>'
            f'<path d="M-6-4v-9h8l3 9z" fill="{c}"/><circle cx="-2" cy="-17" r="3.6" fill="#f2c9a8"/><path d="M-6-18a4 4 0 0 1 8 0z" fill="#2c5aa0"/><path d="M2-11l7 4" stroke="{c}" stroke-width="2.4" stroke-linecap="round"/></g>')
px, py = POI['Velký rybník']
for i, (dx, dy, c, fl) in enumerate([(-38, -8, '#d23b33', 1), (6, 14, '#2c5aa0', -1), (34, -20, '#2f8f6a', 1)]):
    add(py + dy, scaled(px + dx, py + dy, 2.0, skater(px + dx, py + dy, c, fl)))
flat.append(f'<path d="M{px-70:.1f} {py+2:.1f}q30-26 70-6t60-8" fill="none" stroke="#fff" stroke-width="2.5" stroke-dasharray="6 6" opacity=".9"/>')
# (the snowman was removed: its spot by the church is forest)
mpts = sorted([(x, y) for m in main for x, y in m if inview(x, y, -250)], key=lambda p: p[1])
x, y = mpts[int(len(mpts) * .35)]; add(y + 6, scaled(x, y + 6, 2.1, plough(x, y + 6)))

# sledders: removed for now, to be placed where the user says (sledder() is kept above)

def band_edge(x):
    """y of the forest band's lower edge; lifted over C2-D2 so that field stays visible."""
    edge = Y0 + 260; fx0, fx1 = cell_box('C2')[0] + 10, cell_box('D2')[2] - 10
    k = 0 if x < fx0 - 90 or x > fx1 + 90 else 1 if fx0 <= x <= fx1 else (1 - min(abs(x - fx0), abs(x - fx1)) / 90)
    k = k * k * (3 - 2 * k)
    return edge - 118 * k + 14 * math.sin(x / 55)
# map trees hidden behind the old band would now float in the sky: drop those above the band edge
sprites[:] = [t for t in sprites if not (isinstance(t[1], tuple) and t[1][2] < band_edge(t[1][1]) + 20)]

# ---------- zoomed-in detail layer for the game: every building gets its own small sprite ----------
# Houses with a number (addr.json) come first and are the possible targets; other buildings become small sheds.
_rnd_main, rnd = rnd, random.Random(501); SMOKE = False   # house()/window() draw from the global rnd: keep the overview's sequence untouched
bnums = {}
for num, ax, ay in ADDR:
    d, bi = min((math.hypot(ax - x, ay - y), i) for i, (x, y) in enumerate(bcent))
    if d < 45: bnums.setdefault(bi, []).append(num)
# road segments bucketed on a 40 m grid, so the many placement probes stay fast
SEG_GRID = {}
for sg in SEGS_D:
    (ax, ay), (bx, by), hw = sg; m = hw + 40
    for gx in range(int((min(ax, bx) - m) // 40), int((max(ax, bx) + m) // 40) + 1):
        for gy in range(int((min(ay, by) - m) // 40), int((max(ay, by) + m) // 40) + 1): SEG_GRID.setdefault((gx, gy), []).append(sg)
def road_gap_fast(x, y):
    best = 40
    for (ax, ay), (bx, by), hw in SEG_GRID.get((int(x // 40), int(y // 40)), ()):
        dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy or 1e-9
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / l2))
        best = min(best, math.hypot(x - ax - dx * t, y - ay - dy * t) - hw)
    return best
RAIL_PTS = [q for r_ in rail for (ax, ay), (bx, by) in zip(r_, r_[1:]) for q in [(ax + (bx - ax) * k / 4, ay + (by - ay) * k / 4) for k in range(4)]]
STREAM_PTS = [q for s_ in streams for (ax, ay), (bx, by) in zip(s_, s_[1:]) for q in [(ax + (bx - ax) * k / 4, ay + (by - ay) * k / 4) for k in range(4)]]
def near_pts(x, y, pts, r): return any(abs(px_ - x) < r and abs(py_ - y) < r and math.hypot(px_ - x, py_ - y) < r for px_, py_ in pts)
LM_BOX = [(lx - 30, ly - 58, lx + 30, ly + 10) for lx, ly in lm_pts[len(LM_D):]]   # the kindergarten, drawn the same on both layers
LM_BOX += [(lx - 26 * k, ly - 50 * k, lx + 26 * k, ly + 8 * k) for _, lx, ly, k in LM_D]
LM_BOX.append((FBX - 68, FBY - 52, FBX + 68, FBY + 10))   # the station footbridge and its stairs
def off_road_d(x, y, need):
    for _ in range(4):
        moved = False
        for (ax, ay), (bx, by), hw in SEG_GRID.get((int(x // 40), int(y // 40)), ()):
            dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy or 1e-9
            t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / l2)); px, py = ax + dx * t, ay + dy * t
            d = math.hypot(x - px, y - py); m = hw + need
            if d < m:
                nx, ny = ((x - px) / d, (y - py) / d) if d > .1 else (-dy / math.sqrt(l2), dx / math.sqrt(l2))
                x, y = px + nx * m, py + ny * m; moved = True
        if not moved: break
    return x, y
def dbox(x, y, w, style):
    W = w * 1.4 if style == 1 else w
    return (x - W / 2, y - w * 1.25, x + W / 2, y + 5)
def overlap(a, b):
    ix = min(a[2], b[2]) - max(a[0], b[0]); iy = min(a[3], b[3]) - max(a[1], b[1])
    return max(0, ix) * max(0, iy)
def barea(a): return (a[2] - a[0]) * (a[3] - a[1])
DET = []   # dicts: x, y (base), w, style, kind, nums, box
def seg_x(p, q, a, b):
    d = lambda o, s, t: (s[0] - o[0]) * (t[1] - o[1]) - (s[1] - o[1]) * (t[0] - o[0])
    return d(p, q, a) * d(p, q, b) < 0 and d(a, b, p) * d(a, b, q) < 0
def crosses_road(x0, y0, x1, y1):
    """does the way from the real house to its drawn spot cross a road (then the house would be drawn on the wrong side)"""
    cells = {(int((x0 + (x1 - x0) * t) // 40), int((y0 + (y1 - y0) * t) // 40)) for t in (0, .25, .5, .75, 1)}
    return any(seg_x((x0, y0), (x1, y1), a, b) for c in cells for a, b, _ in SEG_GRID.get(c, ()))
def det_ok(x, y, w, style):
    if not inview(x, y, -20) or road_gap_fast(x, y) < w * .3 or road_gap_fast(x - w * .5, y) < 2 or road_gap_fast(x + w * .5, y) < 2: return False
    if near_pts(x, y, RAIL_PTS, 24) or near_pts(x, y, STREAM_PTS, 13) or any(pip(x, y, q) for q in ponds): return False
    if any(math.hypot(x - kx, y - ky) < (PL * .55 if k is PITCH_KO else kr * .7) + w * .3 for k in KEEP_OUT if k is not SOKOL_KO for kx, ky, kr in (k,)): return False
    bx = dbox(x, y, w, style)
    if any(overlap(bx, lb) > 0 for lb in LM_BOX): return False
    return all(overlap(bx, o['box']) < .3 * min(barea(bx), barea(o['box'])) for o in DET)
# a landmark that is a numbered building (the pub is no. 291, ...) stands for that house on the zoomed-in layer
LM_HOUSE = set()
for name, lx, ly, k in LM_D:
    d, bi = min((math.hypot(lx - x, ly - y), i) for i, (x, y) in enumerate(bcent))
    if d < 18 and bnums.get(bi):
        LM_HOUSE.add(bi); w_, h_ = 52 * k, 50 * k
        DET.append({'x': round(lx, 1), 'y': round(ly, 1), 'w': round(w_, 1), 'h': round(h_, 1), 'kind': 'landmark', 'nums': sorted(set(bnums[bi]), key=numkey),
                    'box': (lx - w_ / 2, ly - h_, lx + w_ / 2, ly + 8 * k), 'real': (round(bcent[bi][0]), round(bcent[bi][1]))})
order = []
for i, b in enumerate(D['b']):
    if b[0] == 'church' or i in LM_HOUSE: continue
    cx, cy = bcent[i]
    if not inview(cx, cy, -10): continue
    A = area(pairs(b[1:])); ns = sorted(set(bnums.get(i, [])), key=numkey)
    if set(ns) & GONE: continue
    if not ns and A < 45: continue
    order.append((0 if ns else 1, -A, i, cx, cy, A, ns, b[0]))
RINGS = [(0, 0)] + [(r * math.cos(a * math.tau / 16), r * math.sin(a * math.tau / 16)) for r in range(4, 76, 4) for a in range(16)]
for pri, _, i, cx, cy, A, ns, kind in sorted(order):
    if ns:
        if set(ns) & BOOTHS: kind_d, style, w = 'booth', 0, 18
        elif set(ns) & APARTMENTS: kind_d, style, w = 'flats', 1, 40
        else: kind_d = 'house'; w = max(14, min(22, 7 + A ** .5 * .7)); style = 1 if A > 260 else (rnd.choice([0, 0, 2]))
    else: kind_d, style, w = 'shed', 0, max(14, min(26, 6 + A ** .5 * .7))
    spot = None
    for side in ((True, False) if ns else (False,)):   # a numbered house: across the road only if its own side has no room
        for w_try in ((w, w - 3, 12, 10) if ns else (w,)):
            for dx, dy in RINGS[:len(RINGS) if ns else 1 + 16 * 4]:
                x, y = off_road_d(cx + dx, cy + dy, w_try * .45)
                if math.hypot(x - cx, y - cy) > (80 if ns else 30) or side and crosses_road(cx, cy, x, y): continue
                if det_ok(x, y, w_try, style): spot = (x, y); break
            if spot: break
        if spot: break
    if not spot: continue
    x, y = spot; w = w_try
    if kind_d == 'booth': svg_ = booth(x, y + 4)
    elif kind_d == 'flats': svg_ = scaled(x, y + 4, .6, apartments(x, y + 4))
    elif kind_d == 'shed': svg_ = shed(x, y + 4, w)
    else: svg_ = house(x, y + 4, w, style)
    e = (y + 4, svg_); sprites.append(e); TAG[id(e)] = 'd'
    DET.append({'x': round(x, 1), 'y': round(y + 4, 1), 'w': round(w * (1.4 if style == 1 and kind_d == 'house' else 1) if kind_d != 'flats' else 40, 1),
                'h': round(w * (1.25 if kind_d != 'shed' else .7) if kind_d != 'flats' else 26, 1), 'kind': kind_d, 'nums': ns, 'box': dbox(x, y, w, style), 'real': (round(cx), round(cy))})
rnd = _rnd_main; SMOKE = True
# trees: overview-only, with a smaller twin on the zoomed-in layer unless it would stand on a detail house
for t in list(sprites):
    if isinstance(t[1], tuple) and id(t) not in TAG:
        kind, tx, ty, th = t[1]; TAG[id(t)] = 'o'; h2 = th * .6
        if any(o['box'][0] - 6 < tx < o['box'][2] + 6 and o['box'][1] - 4 < ty < o['box'][3] + h2 * .7 for o in DET): continue
        e = (ty, (kind, tx, ty, h2)); sprites.append(e); TAG[id(e)] = 'd'
miss = [n for n, _, _ in ADDR if n not in {m for o in DET for m in o['nums']}]
print('detail sprites', len(DET), 'numbered', sum(1 for o in DET if o['nums']), 'addresses without a detail house', len(miss))
(ROOT / 'art').mkdir(exist_ok=True)
(ROOT / 'art' / 'houses.json').write_text(json.dumps([{k: v for k, v in o.items() if k != 'box'} for o in DET], ensure_ascii=False))

# ---------- render sprites ----------
out_sprites = []   # (svg, tag)
_rnd_o, _rnd_d = rnd, random.Random(502)
for t in sorted(sprites, key=lambda t: t[0]):
    y, s = t; tg = TAG.get(id(t))
    if isinstance(s, tuple):
        kind, x, yy, h = s
        rnd = _rnd_d if tg == 'd' else _rnd_o
        s = {'pine': pine, 'leaf': leaf}.get(kind, bare)(x, yy, h)
    out_sprites.append((str(s), tg))
rnd = _rnd_o

# ---------- snowy hills band, sky, snowfall ----------
def hills(ridge, amp, n, col, seed, bottom):
    r = random.Random(seed); pts = []; x = X0 - 80
    while x < X0 + VW + 160:
        pts.append((x, ridge - r.uniform(.3, 1) * amp)); x += VW / n * r.uniform(.75, 1.25)
    pts.append((X0 + VW + 200, ridge - .6 * amp))
    d = f'M{pts[0][0]:.0f} {bottom}L{pts[0][0]:.0f} {pts[0][1]:.0f}'
    for (ax, ay), (bx, by) in zip(pts, pts[1:]): d += f'Q{ax:.0f} {ay:.0f} {(ax+bx)/2:.0f} {(ay+by)/2:.0f}'
    return f'<path d="{d}L{pts[-1][0]:.0f} {pts[-1][1]:.0f}L{pts[-1][0]:.0f} {bottom}z" fill="{col}"/>'
def hill_band():
    top, edge = Y0, Y0 + 260
    edge_at = band_edge
    xs_ = [X0 - 80 + i * 20 for i in range(int((VW + 160) / 20) + 1)]
    wave = 'M' + 'L'.join(f'{x:.0f} {edge_at(x):.1f}' for x in xs_)
    s = f'<clipPath id="hb"><path d="{wave}V{top-60}H{X0-80}z"/></clipPath><g clip-path="url(#hb)">'
    s += f'<rect x="{X0-80}" y="{top-60}" width="{VW+160}" height="420" fill="{SKY}"/>'
    s += hills(top + 125, 95, 4, '#dfeaf4', 3, edge + 60) + hills(top + 180, 80, 6, '#edf3f9', 5, edge + 60) + hills(top + 232, 50, 9, SNOW, 8, edge + 60)
    s = s.replace(f'V{top-60}H{X0-80}z"/></clipPath>', f'L{X0+VW+80} {top-60}H{X0-80}z"/></clipPath>', 1)
    # the wooded hills north of the village: three rows of trees, mostly broadleaf, back to front
    r = random.Random(4); rows = []
    for y0, y1, h0, h1, gap in ((top + 118, top + 150, 30, 40, 30), (top + 165, top + 205, 42, 54, 34), (top + 212, top + 262, 52, 66, 40)):
        x = X0 - 40 + r.uniform(0, gap)
        while x < X0 + VW + 40:
            if r.random() < .88: rows.append((r.uniform(y0, y1), x + r.uniform(-8, 8), r.uniform(h0, h1)))
            x += gap * r.uniform(.7, 1.2)
    s += '</g>'
    s += (f'<defs><filter id="soft" x="-5%" y="-50%" width="110%" height="200%"><feGaussianBlur stdDeviation="12"/></filter></defs>'
          f'<path d="{wave}" fill="none" stroke="{SNOW}" stroke-width="46" filter="url(#soft)"/>')
    for y, x, h in sorted(rows):
        if y > edge_at(x) + 4: continue
        s += pine(x, y, h) if r.random() < .15 else leaf(x, y, h * .95)
    return s
def cloud(x, y, s):
    return f'<g transform="translate({x} {y}) scale({s})"><path d="M-30 12a12 12 0 0 1 6-20a16 16 0 0 1 30-6a12 12 0 0 1 22 8a10 10 0 0 1 2 18z" fill="#fff"/><path d="M-30 12h60" stroke="#d3e2ef" stroke-width="2"/></g>'
def birds(x, y):
    return ''.join(f'<path d="M{x+dx} {y+dy}q5-5 10 0q5-5 10 0" fill="none" stroke="{INK}" stroke-width="2.4" stroke-linecap="round"/>' for dx, dy in [(0, 0), (28, -12), (52, 4), (22, 16)])
r = random.Random(77)
flakes = ''.join(f'<circle cx="{X0+r.uniform(0, VW):.0f}" cy="{Y0+r.uniform(0, VH):.0f}" r="{r.choice((2.2, 3, 3.8, 4.6)):.1f}" fill="#fff" stroke="#b7cde0" stroke-width=".8"/>' for _ in range(420))
def flake_icon(x, y, s):
    arms = ''.join(f'<path d="M0 0V-12M0-8l-3-3M0-8l3-3" transform="rotate({a})"/>' for a in range(0, 360, 60))
    return f'<g transform="translate({x} {y}) scale({s})" stroke="#fff" stroke-width="2" stroke-linecap="round" fill="none">{arms}</g>'
def title(x, y):
    return (f'<g transform="translate({x} {y})"><path d="M-160 0h320l-20 32 20 32h-320l20-32z" fill="{SHADOW}" transform="translate(0 7)" opacity=".7"/>'
            f'<path d="M-160 0h320l-20 32 20 32h-320l20-32z" fill="#fff"/><path d="M-126 8h252v48h-252z" fill="#c8373a"/>'
            f'<path d="M-126 8h252v8q-20 6-40 0t-40 2t-40-2t-40 2t-40-2t-52 2z" fill="#fff"/>'
            f'<text y="47" text-anchor="middle" font-size="38" fill="#fff" font-family="Fredoka,Nunito,sans-serif" font-weight="700" letter-spacing="3">OMICE</text>'
            f'{flake_icon(-104, 34, .9)}{flake_icon(104, 34, .9)}</g>')

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="{X0} {Y0} {VW} {VH}" width="{VW*PX:.0f}" height="{VH*PX:.0f}">
<defs>
<style>@import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@700&amp;display=swap');</style>
<pattern id="fur" width="26" height="26" patternUnits="userSpaceOnUse"><rect width="26" height="5" y="10" fill="{FURROW}"/></pattern>
<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="7"/><feColorMatrix values="0 0 0 0 .55  0 0 0 0 .65  0 0 0 0 .8  0 0 0 .5 0"/></filter>
<clipPath id="frame"><rect x="{X0}" y="{Y0}" width="{VW}" height="{VH}"/></clipPath>
</defs>
<g clip-path="url(#frame)">
<rect x="{X0}" y="{Y0}" width="{VW}" height="{VH}" fill="{SNOW}"/>
{''.join(f if isinstance(f, str) else f[0] for f in flat if isinstance(f, str) or f[1] != 'd')}
{hill_band()}
{''.join(s for s, tg in out_sprites if tg != 'd')}
{cloud(X0+150, Y0+65, 2.3)}{cloud(X0+700, Y0+40, 1.6)}{cloud(X0+1500, Y0+70, 2)}
{birds(X0+930, Y0+90)}
{flakes}
<g transform="translate({X0+1390} {Y0+2240}) scale(1.3)">{title(0, 0)}</g>
<rect x="{X0}" y="{Y0}" width="{VW}" height="{VH}" filter="url(#grain)" opacity=".14"/>
</g>
</svg>'''
# ---------- guide grid (separate file): columns A-J, rows 1-14, labels like C7 in each cell ----------
GC, GR = 10, 14
cw, ch = VW / GC, VH / GR
g = '<g id="grid">'
g += ''.join(f'<path d="M{X0+i*cw:.1f} {Y0}V{Y0+VH}" stroke="#1d3347" stroke-width="2.5" opacity=".55"/>' for i in range(1, GC))
g += ''.join(f'<path d="M{X0} {Y0+j*ch:.1f}H{X0+VW}" stroke="#1d3347" stroke-width="2.5" opacity=".55"/>' for j in range(1, GR))
for i in range(GC):
    for j in range(GR):
        lab = f'{"ABCDEFGHIJ"[i]}{j+1}'; x, y = X0 + i * cw + 6, Y0 + j * ch + 6
        g += (f'<rect x="{x:.1f}" y="{y:.1f}" width="{14+len(lab)*12}" height="26" rx="6" fill="#1d3347" opacity=".78"/>'
              f'<text x="{x+7+len(lab)*6:.1f}" y="{y+19:.1f}" text-anchor="middle" font-size="18" fill="#fff" font-family="Nunito,Arial,sans-serif" font-weight="800">{lab}</text>')
for x, y, t in NUM_LABELS if SHOW_NUMBERS else []:
    tw = 6.2 * len(t) + 8
    g += (f'<rect x="{x-tw/2:.1f}" y="{y:.1f}" width="{tw:.1f}" height="14" rx="4" fill="#fff" stroke="#1d3347" stroke-width="1" opacity=".92"/>'
          f'<text x="{x:.1f}" y="{y+10.6:.1f}" text-anchor="middle" font-size="10.5" fill="#1d3347" font-family="Nunito,Arial,sans-serif" font-weight="800">{t}</text>')
g += '</g>'
grid_svg = svg.replace('</g>\n</svg>', g + '</g>\n</svg>')
assert grid_svg != svg
(ROOT / 'art').mkdir(exist_ok=True)
(ROOT / 'art' / 'omice-map-winter.svg').write_text(svg)
(ROOT / 'art' / 'omice-map-winter-grid.svg').write_text(grid_svg)
# the game's map: both layers, overview-only sprites in <g class="o">, zoomed-in ones in <g class="d">; no grain filter, no font import
game_sp = ''.join(s if tg is None else f'<g class="{tg}">{s}</g>' for s, tg in out_sprites)
game_svg = svg.replace(''.join(s for s, tg in out_sprites if tg != 'd'), game_sp, 1)
game_flat = ''.join(f if isinstance(f, str) else f'<g class="{f[1]}">{f[0]}</g>' for f in flat)
game_svg = game_svg.replace(''.join(f if isinstance(f, str) else f[0] for f in flat if isinstance(f, str) or f[1] != 'd'), game_flat, 1)
game_svg = re.sub(r'<rect [^>]*filter="url\(#grain\)"[^>]*/>', '', game_svg)
game_svg = re.sub(r'<style>@import[^<]*</style>', '', game_svg)
assert 'class="d"' in game_svg and 'grain)"' not in game_svg.split('</defs>', 1)[1]
(ROOT / 'art' / 'omice-game-map.svg').write_text(game_svg)
print('grid cell', round(cw), 'x', round(ch), 'm; cell A1 starts at', X0, Y0)
print('sprites', len(sprites), 'houses', len(placed), 'bytes', len(svg))
