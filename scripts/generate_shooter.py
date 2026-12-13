#!/usr/bin/env python3
"""
Retro contribution shooter.

A pixel jet flies under your GitHub contribution graph and shoots every active
cell, LOW contribution level first and HIGH level last, then the board resets
and the raid loops. Output is a single animated SVG (SMIL, works inside <img>).

Usage (add --sprite path/to/ship.png to use your own pixel ship image):
    python scripts/generate_shooter.py --user YOUR_USERNAME --out docs/assets/svg/contrib_shooter.svg
    python scripts/generate_shooter.py --demo --out contrib_shooter.svg      # fake data preview
"""
import argparse
import datetime as dt
import random
import re
import sys
import urllib.request

COLORS = {0: '#161b22', 1: '#4c1d95', 2: '#7c3aed', 3: '#a78bfa', 4: '#22d3ee'}
WAVE = {1: 'WAVE 1 · LOW', 2: 'WAVE 2 · MID', 3: 'WAVE 3 · HIGH', 4: 'WAVE 4 · MAX'}
CELL, GAP = 12, 3
STEP = CELL + GAP
PAD_L = 30
GRID_TOP = 70
FONT = "'Courier New',Consolas,monospace"

# Original pixel-art fighter jet (13 x 11). W body, C cockpit, D shade, R accent.
SPRITE = [
    "......W......",
    ".....WWW.....",
    ".....WCW.....",
    "....WWCWW....",
    "...WWWCWWW...",
    "..WWWWWWWWW..",
    ".DWWWWWWWWWD.",
    "DDWWWRWRWWWDD",
    "DD.WWWWWWW.DD",
    "D..DWWWWWD..D",
    ".....DDD.....",
]
SPRITE_COLORS = {'W': '#cbd5e1', 'C': '#22d3ee', 'D': '#64748b', 'R': '#ec4899'}
PX = 3


def fetch(user):
    url = f'https://github.com/users/{user}/contributions'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    html = urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'ignore')
    days = {}
    for tag in re.findall(r'<td[^>]*data-date="[^"]+"[^>]*>', html):
        d = re.search(r'data-date="([^"]+)"', tag)
        l = re.search(r'data-level="(\d)"', tag)
        if d and l:
            days[d.group(1)] = int(l.group(1))
    if not days:
        raise RuntimeError('no contribution cells found')
    return days


def demo_days():
    rnd = random.Random(42)
    end = dt.date.today()
    days = {}
    for i in range(364, -1, -1):
        d = end - dt.timedelta(days=i)
        r = rnd.random()
        days[d.isoformat()] = 0 if r < 0.45 else 1 if r < 0.7 else 2 if r < 0.85 else 3 if r < 0.95 else 4
    return days


def f(x):
    return f'{x:.5f}'


def build(days, user, sprite_path=None):
    dates = sorted(dt.date.fromisoformat(d) for d in days)
    first = dates[0]
    start = first - dt.timedelta(days=(first.weekday() + 1) % 7)  # back to Sunday
    cells = []
    for d in dates:
        off = (d - start).days
        cells.append((off // 7, off % 7, days[d.isoformat()]))
    cols = max(c for c, _, _ in cells) + 1

    grid_w = cols * STEP - GAP
    W = max(900, grid_w + 2 * PAD_L)
    x0 = (W - grid_w) / 2
    grid_bottom = GRID_TOP + 7 * STEP - GAP
    jet_top = grid_bottom + 42
    sprite_b64 = None
    if sprite_path:
        import base64, struct
        data = open(sprite_path, 'rb').read()
        sw, sh = struct.unpack('>II', data[16:24])
        SC = 2
        jet_w, jet_h = sw * SC, sh * SC
        sprite_b64 = base64.b64encode(data).decode()
    else:
        jet_w, jet_h = len(SPRITE[0]) * PX, len(SPRITE) * PX
    H = jet_top + jet_h + PX * 2 + 44

    # shooting order: low level -> high level, then left -> right
    shots = sorted([c for c in cells if c[2] > 0], key=lambda c: (c[2], c[0], c[1]))
    n = len(shots)
    lead, tail = 1.2, 3.2
    slot = min(0.25, max(0.05, 38.0 / n)) if n else 0.2
    T = lead + n * slot + tail
    fire = {id(s): lead + (i + 1) * slot for i, s in enumerate(shots)}
    shot_index = {(s[0], s[1]): i for i, s in enumerate(shots)}

    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" shape-rendering="crispEdges">')
    o.append('<defs><pattern id="sl" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="2" fill="#000" opacity="0.2"/></pattern>'
             f'<linearGradient id="bd" x1="0" x2="1"><stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#22d3ee"/></linearGradient>'
             f'<clipPath id="clip"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>')
    o.append(f'<rect width="{W}" height="{H}" rx="14" fill="#0b0f14"/>')

    # twinkling stars
    rnd = random.Random(3)
    o.append('<g clip-path="url(#clip)">')
    for _ in range(55):
        sx, sy = rnd.randint(8, W - 8), rnd.randint(44, H - 8)
        d = 1.2 + rnd.random() * 2.5
        o.append(f'<rect x="{sx}" y="{sy}" width="2" height="2" fill="#e2e8f0" opacity="0.5">'
                 f'<animate attributeName="opacity" values="0.15;0.9;0.15" dur="{d:.2f}s" repeatCount="indefinite"/></rect>')
    o.append('</g>')

    # HUD
    o.append(f'<text x="{PAD_L}" y="32" font-family="{FONT}" font-size="18" font-weight="700" fill="url(#bd)" letter-spacing="2">CONTRIBUTION RAID</text>')
    present = sorted({s[2] for s in shots})
    idx = 0
    for lvl in present:
        cnt = sum(1 for s in shots if s[2] == lvl)
        ts, te = lead + idx * slot, lead + (idx + cnt) * slot
        o.append(f'<text x="{W/2}" y="32" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="{COLORS[lvl]}" opacity="0" letter-spacing="2">{WAVE[lvl]}'
                 f'<animate attributeName="opacity" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" values="0;1;0" keyTimes="0;{f(ts/T)};{f(te/T)}"/></text>')
        idx += cnt
    bar_w = 200
    bx = W - PAD_L - bar_w
    o.append(f'<rect x="{bx}" y="21" width="{bar_w}" height="12" fill="#1e293b" stroke="#475569"/>')
    t_end_shots = lead + n * slot
    o.append(f'<rect x="{bx}" y="21" width="0" height="12" fill="url(#bd)">'
             f'<animate attributeName="width" dur="{T:.2f}s" repeatCount="indefinite" values="0;0;{bar_w};{bar_w};0" '
             f'keyTimes="0;{f(lead/T)};{f(t_end_shots/T)};{f((T-0.4)/T)};1"/></rect>')

    # cells
    for col, row, lvl in cells:
        cx, cy = x0 + col * STEP, GRID_TOP + row * STEP
        base = COLORS[lvl]
        if lvl == 0:
            o.append(f'<rect x="{cx:.1f}" y="{cy}" width="{CELL}" height="{CELL}" fill="{base}"/>')
            continue
        ft = fire[id(next(s for s in shots if s[0] == col and s[1] == row))]
        kt = [0, ft, ft + 0.05, ft + 0.12, T - 0.4]
        vals = [base, '#ffffff', '#ff9f1c', COLORS[0], base]
        o.append(f'<rect x="{cx:.1f}" y="{cy}" width="{CELL}" height="{CELL}" fill="{base}">'
                 f'<animate attributeName="fill" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" '
                 f'values="{";".join(vals)}" keyTimes="{";".join(f(k/T) for k in kt)}"/></rect>')

    # lasers
    for s in shots:
        col, row, _ = s
        ft = fire[id(s)]
        cx = x0 + col * STEP + CELL / 2
        cy = GRID_TOP + row * STEP + CELL
        o.append(f'<rect x="{cx-1.5:.1f}" y="{cy}" width="3" height="{jet_top - cy}" fill="#f43f5e" opacity="0">'
                 f'<animate attributeName="opacity" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" '
                 f'values="0;1;0" keyTimes="0;{f((ft-0.04)/T)};{f((ft+0.05)/T)}"/></rect>')

    # jet
    half = jet_w / 2
    sx0 = W / 2 - half
    pts, kts = [f'{sx0:.1f},{jet_top}'], [0.0]
    for s in shots:
        ft = fire[id(s)]
        px = x0 + s[0] * STEP + CELL / 2 - half
        pts.append(f'{px:.1f},{jet_top}')
        kts.append((ft - 0.03) / T)
    pts.append(f'{sx0:.1f},{jet_top}')
    kts.append(1.0)
    o.append(f'<g transform="translate({sx0:.1f},{jet_top})">')
    if n:
        o.append(f'<animateTransform attributeName="transform" type="translate" dur="{T:.2f}s" repeatCount="indefinite" '
                 f'values="{";".join(pts)}" keyTimes="{";".join(f(k) for k in kts)}"/>')
    if sprite_b64:
        o.append(f'<image width="{jet_w}" height="{jet_h}" image-rendering="pixelated" style="image-rendering:pixelated" href="data:image/png;base64,{sprite_b64}"/>')
        fy = jet_h
        cxm = jet_w / 2
        o.append(f'<rect x="{cxm-9}" y="{fy-2}" width="18" height="{PX}" fill="#ff9f1c"><animate attributeName="opacity" values="1;0.3;1" dur="0.15s" repeatCount="indefinite"/></rect>')
        o.append(f'<rect x="{cxm-3}" y="{fy+1}" width="6" height="{PX}" fill="#facc15"><animate attributeName="opacity" values="0.2;1;0.2" dur="0.12s" repeatCount="indefinite"/></rect>')
    else:
        for r, line in enumerate(SPRITE):
            for c, ch in enumerate(line):
                if ch != '.':
                    o.append(f'<rect x="{c*PX}" y="{r*PX}" width="{PX}" height="{PX}" fill="{SPRITE_COLORS[ch]}"/>')
        fy = len(SPRITE) * PX
        o.append(f'<rect x="{5*PX}" y="{fy}" width="{3*PX}" height="{PX}" fill="#ff9f1c"><animate attributeName="opacity" values="1;0.3;1" dur="0.15s" repeatCount="indefinite"/></rect>')
        o.append(f'<rect x="{6*PX}" y="{fy+PX}" width="{PX}" height="{PX}" fill="#facc15"><animate attributeName="opacity" values="0.2;1;0.2" dur="0.12s" repeatCount="indefinite"/></rect>')
    o.append('</g>')

    # stage clear
    if n:
        o.append(f'<text x="{W/2}" y="{GRID_TOP + 58}" text-anchor="middle" font-family="{FONT}" font-size="30" font-weight="700" fill="#22d3ee" opacity="0" letter-spacing="4">STAGE CLEAR!'
                 f'<animate attributeName="opacity" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" values="0;1;0" keyTimes="0;{f((t_end_shots+0.3)/T)};{f((T-0.4)/T)}"/></text>')

    # legend + footer
    ly = H - 16
    o.append(f'<text x="{PAD_L}" y="{ly}" font-family="{FONT}" font-size="13" fill="#94a3b8">LOW</text>')
    for i in range(1, 5):
        o.append(f'<rect x="{PAD_L + 40 + (i-1)*18}" y="{ly-11}" width="12" height="12" fill="{COLORS[i]}"/>')
    o.append(f'<text x="{PAD_L + 40 + 4*18 + 4}" y="{ly}" font-family="{FONT}" font-size="13" fill="#94a3b8">HIGH</text>')
    o.append(f'<text x="{W-PAD_L}" y="{ly}" text-anchor="end" font-family="{FONT}" font-size="13" fill="#94a3b8">PLAYER 1: {user}   '
             f'<tspan fill="#f59e0b">INSERT COIN<animate attributeName="opacity" values="1;0;1" dur="1.2s" repeatCount="indefinite"/></tspan></text>')

    o.append(f'<rect width="{W}" height="{H}" rx="14" fill="url(#sl)" pointer-events="none"/>')
    o.append(f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14" fill="none" stroke="url(#bd)" stroke-width="2"/>')
    o.append('</svg>')
    return ''.join(o), n, T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--user', default='player')
    ap.add_argument('--out', default='contrib_shooter.svg')
    ap.add_argument('--demo', action='store_true')
    ap.add_argument('--sprite', default=None, help='optional PNG used as the jet')
    a = ap.parse_args()
    days = demo_days() if a.demo else fetch(a.user)
    svg, n, T = build(days, a.user, a.sprite)
    with open(a.out, 'w', encoding='utf-8') as fh:
        fh.write(svg)
    print(f'wrote {a.out}: {n} shots, loop {T:.1f}s, source={"demo" if a.demo else "live"}')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print('error:', e, file=sys.stderr)
        sys.exit(1)
