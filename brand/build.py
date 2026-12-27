#!/usr/bin/env python3
"""Fabrique le logo, les images de marque et les visuels du site.

    python brand/build.py <rendus de capuche.js> <Anton-Regular.ttf>

Il faut numpy, pillow, fonttools, et Chrome (variable CHROME s'il n'est pas à sa place habituelle).
"""
import math, os, pathlib, subprocess, sys, tempfile
import numpy as np
from PIL import Image
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / 'site' / 'assets'
RED, NIGHT, BONE = '#dc1f3a', '#090909', '#fff3ec'

# ---- The mark. The face is a real hole, so the logo works on any ground.
DROP = 'M91.4 13a10 10 0 0 1 17.2 0L162 104a72 72 0 1 1-124 0Z'
FACE = 'M103 78C128 98 146 116 146 146C146 172 126 190 100 190C74 190 54 172 54 146C54 116 72 98 97 78Q100 75.6 103 78Z'
EYES = 'M67 135h26v10h-26ZM104 140a15 15 0 1 1 30 0a15 15 0 1 1-30 0Z'
# Under 24 px the slit is noise: one larger eye.
FACE_S = 'M104 66C134 90 152 112 152 145C152 172 130 191 100 191C70 191 48 172 48 145C48 112 66 90 96 66Q100 63 104 66Z'
EYE_S = 'M84 140a25 25 0 1 1 50 0a25 25 0 1 1-50 0Z'
BOX = (27, 7, 146, 207)


def mark(small=False):
    return f'<path fill="{RED}" fill-rule="evenodd" d="{DROP}{FACE_S if small else FACE}"/><path fill="{RED}" d="{EYE_S if small else EYES}"/>'


# ---- The word: Anton, its outline pushed by a slow noise, as if stamped with too much ink.
def noise(x, y, seed):
    def h(i, j):
        v = math.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453
        return v - math.floor(v)
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v * 1.0 - 0.5


def push(x, y):
    n = lambda s: 3.4 * noise(x / 26, y / 26, s) + 0.7 * noise(x / 7, y / 7, s + 5)
    return x + n(1), y + n(2)


def simplify(p, tol):
    if len(p) < 3: return p
    a, b = p[0], p[-1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1e-9
    d = [abs((q[0] - a[0]) * dy - (q[1] - a[1]) * dx) / n for q in p] if n > 1e-6 else [math.dist(q, a) for q in p]
    k = max(range(len(p)), key=d.__getitem__)
    return [a, b] if d[k] <= tol else simplify(p[:k + 1], tol)[:-1] + simplify(p[k:], tol)


def word(font, text, height, track=2):
    f = TTFont(font); gs, cm = f.getGlyphSet(), f.getBestCmap()
    s = height / f['OS/2'].sCapHeight if getattr(f['OS/2'], 'sCapHeight', 0) else height / f['head'].unitsPerEm
    x0, out = 0, []
    for ch in text:
        g = gs[cm[ord(ch)]]; pen = DecomposingRecordingPen(gs); g.draw(pen)
        at = lambda p: (x0 + p[0] * s, height - p[1] * s)
        ring, cur = [], None
        def line(a, b):
            n = max(1, round(math.dist(a, b) / 0.8)); ring.extend((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1))
        for op, pts in pen.value:
            pts = [at(p) for p in pts]
            if op == 'moveTo': ring, cur = [pts[0]], pts[0]
            elif op == 'lineTo': line(cur, pts[0]); cur = pts[0]
            elif op == 'qCurveTo':
                for i, c in enumerate(pts[:-1]):
                    e = pts[-1] if i == len(pts) - 2 else ((c[0] + pts[i + 1][0]) / 2, (c[1] + pts[i + 1][1]) / 2)
                    ring.extend(tuple((1 - t) ** 2 * cur[k] + 2 * t * (1 - t) * c[k] + t * t * e[k] for k in (0, 1)) for t in (j / 12 for j in range(1, 13))); cur = e
            elif op == 'curveTo':
                a, b, e = pts
                ring.extend(tuple((1 - t) ** 3 * cur[k] + 3 * t * (1 - t) ** 2 * a[k] + 3 * t * t * (1 - t) * b[k] + t ** 3 * e[k] for k in (0, 1)) for t in (j / 16 for j in range(1, 17))); cur = e
            elif op == 'closePath':
                line(cur, ring[0]); q = [push(*p) for p in ring]; m = len(q) // 2
                q = simplify(q[:m + 1], 0.09)[:-1] + simplify(q[m:], 0.09)[:-1]
                out.append('M' + 'L'.join(f'{a:.1f} {b:.1f}' for a, b in q) + 'Z')
        x0 += g.width * s + track
    return ''.join(out), x0 - track


def svg(body, box, title='Servitor'):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(f"{v:g}" for v in box)}"><title>{title}</title>{body}</svg>\n'


# ---- The 3D drop, reduced to six inks by an ordered pattern.
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32
INKS = np.array([[9, 9, 9], [74, 8, 20], [134, 3, 34], [220, 31, 58], [255, 124, 131], [255, 243, 236]], np.uint8)
STEPS = np.array([0, .13, .27, .42, .80, 1.0])


def dither(path, n):
    a = np.asarray(Image.open(path).convert('RGBA').resize((n, n), Image.LANCZOS)).astype(float) / 255
    l = np.clip((a[..., :3] * [.62, .25, .13]).sum(-1), 0, 1)
    i = np.clip(np.searchsorted(STEPS, l, side='right') - 1, 0, 4)
    k = i + ((l - STEPS[i]) / (STEPS[i + 1] - STEPS[i]) > np.tile(BAYER, (n // 4 + 1, n // 4 + 1))[:n, :n])
    return np.where(a[..., 3] > .5, k + 1, 0).astype(np.uint8)


def save(index, path, scale=1):
    im = Image.fromarray(np.kron(index, np.ones((scale, scale), np.uint8)), 'P')
    im.putpalette([0, 0, 0] + INKS.flatten().tolist()); im.save(path, transparency=0, optimize=True)


def shoot(html, path, w, h):
    chrome = os.environ.get('CHROME') or r'C:\Program Files\Google\Chrome\Application\chrome.exe'
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        page = pathlib.Path(t, 'p.html'); page.write_text(f'<meta charset="utf-8"><style>*{{margin:0;box-sizing:border-box}}body{{width:{w}px;height:{h}px;background:{NIGHT};overflow:hidden;position:relative}}svg{{display:block}}img{{image-rendering:pixelated;position:absolute}}</style>{html}', encoding='utf-8')
        subprocess.run([chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--user-data-dir={t}/u', f'--window-size={w},{h}', '--virtual-time-budget=3000', f'--screenshot={path}', page.as_uri()], check=True, capture_output=True)
    Image.open(path).convert('RGB').quantize(128, dither=Image.Dither.NONE).save(path, optimize=True)


def main(frames, font):
    frames = pathlib.Path(frames)
    d, w = word(font, 'SERVITOR', 132)
    logo = f'{mark()}<path fill="{RED}" d="{d}" transform="translate(206 55)"/>'
    logo_box = (27, 7, 206 + w - 27 + 2, 207)
    (HERE / 'mark.svg').write_text(svg(mark(), BOX), encoding='utf-8')
    (HERE / 'logo.svg').write_text(svg(logo, logo_box), encoding='utf-8')
    (ASSETS / 'logo.svg').write_text(svg(logo, logo_box), encoding='utf-8')
    (HERE.parent / 'site' / 'favicon.svg').write_text(svg(f'<rect width="256" height="256" rx="56" fill="{NIGHT}"/><g transform="translate(28 18)">{mark(True)}</g>', (0, 0, 256, 256)), encoding='utf-8')

    save(np.vstack([np.hstack([dither(frames / f'g{p}_{y:02}.png', 128) for y in range(11)]) for p in range(5)]), ASSETS / 'regard.png')
    for n in ('repond', 'travaille', 'demande', 'tait'): save(dither(frames / f'{n}.png', 128), ASSETS / f'{n}.png')
    hero = pathlib.Path(tempfile.gettempdir(), 'servitor-hero.png'); save(dither(frames / 'repond.png', 160), hero)

    def center(body, box, h, x, y): return f'<div style="position:absolute;left:{x}px;top:{y}px;width:{h * box[2] / box[3]:.1f}px;height:{h}px">{svg(body, box)}</div>'
    def card(path, w, h, lh, x, drop, dx, dy): shoot(center(logo, logo_box, lh, x, (h - lh) / 2) + f'<img src="{hero.as_uri()}" style="width:{drop}px;height:{drop}px;left:{dx}px;top:{dy}px">', path, w, h)
    shoot(center(mark(), BOX, 640, 512 - 640 * BOX[2] / BOX[3] / 2, 176), HERE / 'avatar.png', 1024, 1024)
    shoot(center(mark(True), BOX, 128, 90 - 128 * BOX[2] / BOX[3] / 2, 24), ASSETS / 'apple-touch-icon.png', 180, 180)
    card(HERE / 'github.png', 1280, 640, 190, 80, 640, 700, 0)
    card(ASSETS / 'carte.png', 1200, 630, 176, 72, 640, 640, -5)
    card(HERE / 'discord-banniere.png', 1360, 480, 170, 90, 480, 830, 0)


main(*sys.argv[1:])
