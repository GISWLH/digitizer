"""Pixel-art logo and README banner.

Every pixel is placed on an integer grid: hand-drawn sprites for the mark and the
wordmark, a 5-row caps font, and pixel-perfect curve rasterisation. The same grid
is exported as an SVG of merged crisp rectangles and as a nearest-neighbour PNG,
so both files always match. The figure is schematic: its CSV is read back from
the drawn pixels, and the sample hidden by the masked legend stays empty.

    python design/pixel/build.py            # writes assets/brand/
"""
from pathlib import Path
import argparse
import math

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]

INK = '#142723'
MUTED = '#71817a'
LINE = '#d5ddd7'
SHADOW = '#eef2ef'
GRID = '#e6ece8'
GRAY = '#b8c3bd'
FAINT = '#c9d2cc'
BLUE = '#0089de'
PINK = '#f54a8b'
PINK_MID = '#f9a3c3'
PINK_SOFT = '#fde3ed'
LIME = '#d9f99d'
WHITE = '#ffffff'

# Capture brackets around a curve and the sample being digitized.
MARK = [
    "....................",
    ".kkkkk........kkkkk.",
    ".kkkkk........kkkkk.",
    ".kk..............kk.",
    ".kk..........bbb.kk.",
    ".kk........bb....kk.",
    "..........b.........",
    "..........b.........",
    "........pppp........",
    "........pppp........",
    "........pppp........",
    "........pppp........",
    ".........b..........",
    ".........b..........",
    ".kk....bb........kk.",
    ".kk.bbb..........kk.",
    ".kk..............kk.",
    ".kk..............kk.",
    ".kkkkk........kkkkk.",
    ".kkkkk........kkkkk.",
]
MARK_KEY = {'k': INK, 'b': BLUE, 'p': PINK}

# Wordmark: rows 0-3 ascender, 4-13 x-height, 14-17 descender.
WORDMARK = {
    'd': [".......##", ".......##", ".......##", ".......##",
          ".########", "#########", "##.....##", "##.....##", "##.....##",
          "##.....##", "##.....##", "##.....##", "#########", ".########",
          ".........", ".........", ".........", "........."],
    'i': ["..", "##", "##", "..",
          "##", "##", "##", "##", "##", "##", "##", "##", "##", "##",
          "..", "..", "..", ".."],
    'g': [".........", ".........", ".........", ".........",
          ".########", "#########", "##.....##", "##.....##", "##.....##",
          "##.....##", "##.....##", "##.....##", "#########", ".########",
          ".......##", ".......##", "########.", "#######.."],
    't': ["......", ".##...", ".##...", ".##...",
          "######", "######", ".##...", ".##...", ".##...",
          ".##...", ".##...", ".##...", ".#####", "..####",
          "......", "......", "......", "......"],
    'z': [".........", ".........", ".........", ".........",
          "#########", "#########", "......##.", ".....##..", "....###..",
          "...###...", "..##.....", ".##......", "#########", "#########",
          ".........", ".........", ".........", "........."],
    'e': [".........", ".........", ".........", ".........",
          ".#######.", "#########", "##.....##", "##.....##", "#########",
          "#########", "##.......", "##.......", "#########", ".########",
          ".........", ".........", ".........", "........."],
    'r': [".......", ".......", ".......", ".......",
          "##.####", "#######", "###....", "##.....", "##.....",
          "##.....", "##.....", "##.....", "##.....", "##.....",
          ".......", ".......", ".......", "......."],
    'p': [".........", ".........", ".........", ".........",
          "########.", "#########", "##.....##", "##.....##", "##.....##",
          "##.....##", "##.....##", "##.....##", "#########", "########.",
          "##.......", "##.......", "##.......", "##......."],
    'l': ["##", "##", "##", "##",
          "##", "##", "##", "##", "##", "##", "##", "##", "##", "##",
          "..", "..", "..", ".."],
    'o': [".........", ".........", ".........", ".........",
          ".#######.", "#########", "##.....##", "##.....##", "##.....##",
          "##.....##", "##.....##", "##.....##", "#########", ".#######.",
          ".........", ".........", ".........", "........."],
    'b': ["##.......", "##.......", "##.......", "##.......",
          "########.", "#########", "##.....##", "##.....##", "##.....##",
          "##.....##", "##.....##", "##.....##", "#########", "########.",
          ".........", ".........", ".........", "........."],
    'a': [".........", ".........", ".........", ".........",
          ".#######.", "#########", ".......##", ".......##", ".########",
          "#########", "##.....##", "##.....##", "#########", ".########",
          ".........", ".........", ".........", "........."],
    'c': [".........", ".........", ".........", ".........",
          ".########", "#########", "##.......", "##.......", "##.......",
          "##.......", "##.......", "##.......", "#########", ".########",
          ".........", ".........", ".........", "........."],
    'k': ["##......", "##......", "##......", "##......",
          "##....##", "##...##.", "##..##..", "##.##...", "####....",
          "####....", "##.##...", "##..##..", "##...##.", "##....##",
          "........", "........", "........", "........"],
}

CAPS = {
    'A': [".##.", "#..#", "####", "#..#", "#..#"], 'B': ["###.", "#..#", "###.", "#..#", "###."],
    'C': [".###", "#...", "#...", "#...", ".###"], 'D': ["###.", "#..#", "#..#", "#..#", "###."],
    'E': ["####", "#...", "###.", "#...", "####"], 'F': ["####", "#...", "###.", "#...", "#..."],
    'G': [".###", "#...", "#.##", "#..#", ".###"], 'H': ["#..#", "#..#", "####", "#..#", "#..#"],
    'I': ["###", ".#.", ".#.", ".#.", "###"], 'J': ["..##", "...#", "...#", "#..#", ".##."],
    'K': ["#..#", "#.#.", "##..", "#.#.", "#..#"], 'L': ["#...", "#...", "#...", "#...", "####"],
    'M': ["#...#", "##.##", "#.#.#", "#...#", "#...#"], 'N': ["#..#", "##.#", "#.##", "#..#", "#..#"],
    'O': [".##.", "#..#", "#..#", "#..#", ".##."], 'P': ["###.", "#..#", "###.", "#...", "#..."],
    'Q': [".##.", "#..#", "#..#", "#.#.", ".#.#"], 'R': ["###.", "#..#", "###.", "#.#.", "#..#"],
    'S': [".###", "#...", ".##.", "...#", "###."], 'T': ["###", ".#.", ".#.", ".#.", ".#."],
    'U': ["#..#", "#..#", "#..#", "#..#", ".##."], 'V': ["#...#", "#...#", ".#.#.", ".#.#.", "..#.."],
    'W': ["#...#", "#...#", "#.#.#", "##.##", "#...#"], 'X': ["#..#", "#..#", ".##.", "#..#", "#..#"],
    'Y': ["#.#", "#.#", ".#.", ".#.", ".#."], 'Z': ["####", "...#", ".##.", "#...", "####"],
    '0': [".#.", "#.#", "#.#", "#.#", ".#."], '1': [".#.", "##.", ".#.", ".#.", "###"],
    '2': ["##.", "..#", ".#.", "#..", "###"], '3': ["##.", "..#", ".#.", "..#", "##."],
    '4': ["#.#", "#.#", "###", "..#", "..#"], '5': ["###", "#..", "##.", "..#", "##."],
    '6': [".##", "#..", "###", "#.#", "###"], '7': ["###", "..#", "..#", ".#.", ".#."],
    '8': ["###", "#.#", "###", "#.#", "###"], '9': ["###", "#.#", "###", "..#", "##."],
    '.': [".", ".", ".", ".", "#"], '-': ["...", "...", "###", "...", "..."],
    ' ': ["..", "..", "..", "..", ".."],
}


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = {}

    def put(self, x, y, col):
        if 0 <= x < self.w and 0 <= y < self.h:
            if col is None:
                self.px.pop((x, y), None)
            else:
                self.px[(x, y)] = col

    def rect(self, x, y, w, h, col):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.put(i, j, col)

    def sprite(self, x, y, rows, key):
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in key:
                    self.put(x + i, y + j, key[ch])

    def glyphs(self, x, y, s, font, col, gap):
        for ch in s:
            self.sprite(x, y, font[ch], {'#': col})
            x += len(font[ch][0]) + gap
        return x

    def round_corners(self, steps=(3, 1, 1)):
        """Stepped transparent corners, so the white card reads on dark pages."""
        for j, n in enumerate(steps):
            for i in range(n):
                for a, b in ((i, j), (j, i)):
                    for x, y in ((a, b), (self.w - 1 - a, b), (a, self.h - 1 - b),
                                 (self.w - 1 - a, self.h - 1 - b)):
                        self.put(x, y, None)

    def _rects(self, colour_at):
        """Merge equal horizontal runs on consecutive rows into rectangles."""
        open_runs, out = {}, []
        for y in range(self.h + 1):
            row, x = {}, 0  # ordered, so rebuilds are byte-identical
            while y < self.h and x < self.w:
                col = colour_at(x, y)
                n = 1
                while x + n < self.w and colour_at(x + n, y) == col:
                    n += 1
                if col is not None:
                    row[(x, n, col)] = True
                x += n
            for run in [r for r in open_runs if r not in row]:
                out.append((run[2], run[0], open_runs.pop(run), run[1], y))
            for run in row:
                open_runs.setdefault(run, y)
        return out

    def svg(self, scale, title):
        # White sits underneath as one base layer; other colours are drawn on top.
        base = self._rects(lambda x, y: WHITE if (x, y) in self.px else None)
        top = self._rects(lambda x, y: None if self.px.get((x, y), WHITE) == WHITE else self.px[(x, y)])
        paths = {}
        for col, x, y0, w, y1 in base + top:
            paths.setdefault(col, []).append(f'M{x} {y0}h{w}v{y1 - y0}h-{w}z')
        body = ''.join(f'<path fill="{c}" d="{"".join(d)}"/>' for c, d in paths.items())
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w * scale}" '
                f'height="{self.h * scale}" viewBox="0 0 {self.w} {self.h}" '
                f'shape-rendering="crispEdges" role="img" aria-label="{title}">'
                f'<title>{title}</title>{body}</svg>\n')

    def png(self, scale):
        img = Image.new('RGBA', (self.w, self.h), (0, 0, 0, 0))
        for (x, y), col in self.px.items():
            img.putpixel((x, y), tuple(int(col[i:i + 2], 16) for i in (1, 3, 5)) + (255,))
        return img.resize((self.w * scale, self.h * scale), Image.NEAREST)


def curve(f, x0, x1):
    """Connected one-pixel curve without doubled corner pixels."""
    pts = [(x, round(f(x))) for x in range(x0, x1 + 1)]
    path = [pts[0]]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        s = 1 if yb > ya else -1
        for y in range(ya + s, yb, s):
            path.append((xa if (y - (ya + yb) / 2) * s < 0 else xb, y))
        path.append((xb, yb))
    clean = [path[0]]
    for p, nxt in zip(path[1:-1], path[2:]):
        if abs(clean[-1][0] - nxt[0]) != 1 or abs(clean[-1][1] - nxt[1]) != 1:
            clean.append(p)
    return clean + [path[-1]]


def card(c, x, y, w, h):
    c.rect(x + 2, y + 2, w, h, SHADOW)
    c.rect(x, y, w, h, LINE)
    c.rect(x + 1, y + 1, w - 2, h - 2, WHITE)


def brackets(c, x0, y0, x1, y1, col, arm=2):
    for x, y, dx, dy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        for a in range(arm + 1):
            c.put(x + dx * a, y, col)
            c.put(x, y + dy * a, col)


def logo():
    c = Canvas(32, 32)
    c.rect(0, 0, 32, 32, WHITE)
    c.sprite(6, 6, MARK, MARK_KEY)
    c.round_corners((3, 1, 1))
    return c


def banner():
    c = Canvas(320, 96)
    c.rect(0, 0, c.w, c.h, WHITE)

    # Lockup: the wordmark's x-height is centred on the mark's sample point.
    c.sprite(16, 29, MARK, MARK_KEY)
    c.glyphs(43, 30, 'plotback', WORDMARK, INK, gap=2)
    c.glyphs(17, 60, 'FIGURES IN. EVIDENCE OUT.', CAPS, MUTED, gap=1)

    # Paper figure: target series, a distractor, and a legend over the data.
    fx, fy, fw, fh = 146, 14, 92, 66
    card(c, fx, fy, fw, fh)
    ox, oy, step, ph = fx + 10, fy + 56, 12, 46
    pw = 6 * step + 2
    for gy in range(oy - 9, oy - ph, -9):
        for gx in range(ox + 2, ox + pw, 2):
            c.put(gx, gy, GRID)
    c.rect(ox, oy - ph, 1, ph + 1, INK)
    c.rect(ox, oy, pw + 1, 1, INK)
    for i in range(1, 7):
        c.put(ox + i * step, oy + 1, INK)
    for j in range(1, 6):
        c.put(ox - 1, oy - j * 9, INK)
    lx, ly, lw, lh = ox + 44, fy + 6, 28, 13

    def distractor(x):
        return oy - 13 - 9 * math.sin((x - ox) / 14) - (x - ox) * 0.1

    def target(x):
        return oy - 7 - 33 / (1 + math.exp(-(x - ox - 36) / 8)) + 3.5 * math.sin((x - ox) / 6.5)

    for p in curve(distractor, ox + 2, ox + pw - 1):
        c.put(*p, GRAY)
    for p in curve(target, ox + 2, lx + lw - 2):
        c.put(*p, BLUE)
    samples = [(ox + i * step - 6, round(target(ox + i * step - 6))) for i in range(1, 7)]
    for sx, sy in samples:
        c.rect(sx - 1, sy - 1, 3, 3, BLUE)
    picked = 3
    hx, hy = samples[picked]
    c.rect(hx - 1, hy - 1, 3, 3, PINK)
    brackets(c, hx - 4, hy - 4, hx + 4, hy + 4, INK)

    c.rect(lx, ly, lw, lh, LINE)
    c.rect(lx + 1, ly + 1, lw - 2, lh - 2, WHITE)
    c.rect(lx + 3, ly + 4, 5, 1, BLUE)
    c.rect(lx + 10, ly + 4, 12, 1, GRAY)
    c.rect(lx + 3, ly + 8, 5, 1, GRAY)
    c.rect(lx + 10, ly + 8, 10, 1, GRAY)
    hidden = {k for k, (sx, sy) in enumerate(samples)
              if lx - 2 <= sx <= lx + lw + 1 and ly - 2 <= sy <= ly + lh + 1}
    # Legend mask: dashed outline and hatching.
    for j in range(ly - 2, ly + lh + 2):
        for i in range(lx - 2, lx + lw + 2):
            if j in (ly - 2, ly + lh + 1) or i in (lx - 2, lx + lw + 1):
                c.put(i, j, PINK if (i + j) % 4 < 2 else WHITE)
            elif (i + j) % 4 == 0:
                c.put(i, j, PINK_MID)
            elif c.px.get((i, j)) == WHITE:
                c.put(i, j, PINK_SOFT)

    ax, ay = fx + fw + 6, fy + fh // 2
    c.rect(ax, ay, 8, 1, INK)
    for k in range(4):
        c.rect(ax + 8 - k, ay - k, 1, 2 * k + 1, INK)

    # CSV read back from the drawn samples; the masked one stays empty.
    tx, ty, tw, th = 260, 14, 44, 66
    card(c, tx, ty, tw, th)
    c.rect(tx + 1, ty + 1, tw - 2, 9, LIME)
    c.glyphs(tx + 6, ty + 3, 'X', CAPS, INK, 1)
    c.glyphs(tx + 24, ty + 3, 'Y', CAPS, INK, 1)
    c.rect(tx + 18, ty + 10, 1, th - 11, LINE)
    for r, (sx, sy) in enumerate(samples):
        ry, col = ty + 13 + r * 9, INK
        if r == picked:
            c.rect(tx + 1, ry - 2, tw - 2, 9, PINK_SOFT)
            col = PINK
        c.glyphs(tx + 4, ry, f'{(sx - ox) / step:.1f}', CAPS, col, 1)
        if r in hidden:
            c.glyphs(tx + 23, ry, '-', CAPS, FAINT, 1)
        else:
            c.glyphs(tx + 22, ry, f'{(oy - sy) / 9:.1f}', CAPS, col, 1)

    c.round_corners((3, 1, 1))
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--out', type=Path, default=ROOT / 'assets/brand')
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, canvas, scale, title in (
        ('logo', logo(), 16, 'plotback logo'),
        ('banner', banner(), 4, 'plotback: Figures in. Evidence out.'),
    ):
        (args.out / f'{name}.svg').write_text(canvas.svg(scale, title))
        canvas.png(scale).save(args.out / f'{name}.png', optimize=True)
        print(f'wrote {name}.svg and {name}.png ({canvas.w * scale}x{canvas.h * scale})')


if __name__ == '__main__':
    main()
