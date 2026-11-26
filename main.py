#!/usr/bin/env python3
"""THE WORLD TODAY -- 25 November 2026 (v3)
A 1024x1024 newspaper front page, drawn with the standard library only.
No network access. Deterministic: repeated runs are byte-identical.
Run:  python3 main.py
Output: /output/entry.png when /output exists (or MAKEFUN_OUTPUT_DIR),
        otherwise entry.png beside this file.
"""
import os
import struct
import zlib

W, H = 1024, 1024
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
PAPER = (252, 250, 244)

# ---------------------------------------------------------------- font
# Hand-defined 5x7 bitmap font. Each glyph is 7 rows of 5 cells,
# '1' = ink, '0' = paper. Only the characters used by this page are
# defined; anything else renders as a blank of the same width.
def _g(*rows):
    return rows

FONT = {
    'A': _g("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': _g("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': _g("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': _g("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': _g("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': _g("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': _g("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': _g("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': _g("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': _g("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': _g("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': _g("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': _g("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': _g("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': _g("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': _g("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': _g("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': _g("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': _g("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': _g("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': _g("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': _g("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': _g("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': _g("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': _g("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': _g("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': _g("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': _g("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': _g("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': _g("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': _g("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': _g("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': _g("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': _g("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': _g("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': _g("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ' ': _g("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': _g("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': _g("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    "'": _g("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': _g("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    ':': _g("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    '/': _g("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '!': _g("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': _g("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    '(': _g("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': _g("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '%': _g("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '+': _g("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
}

BLANK = _g("00000", "00000", "00000", "00000", "00000", "00000", "00000")
CHAR_ADV = 6  # 5 glyph cells + 1 blank column, in font units


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def fill_rect(self, x, y, w, h, color):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, color)

    def rect(self, x, y, w, h, color, t=1):
        for k in range(t):
            for xx in range(x, x + w):
                self.set(xx, y + k, color)
                self.set(xx, y + h - 1 - k, color)
            for yy in range(y, y + h):
                self.set(x + k, yy, color)
                self.set(x + w - 1 - k, yy, color)

    def hline(self, x, y, w, color, t=1):
        self.fill_rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.fill_rect(x, y, t, h, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0
        while True:
            for a in range(t):
                for b in range(t):
                    self.set(x + a, y + b, color)
            if x == x1 and y == y1:
                return
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, color, t=2, fill=False):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d2 = (xx - cx) ** 2 + (yy - cy) ** 2
                if fill:
                    if d2 <= r * r:
                        self.set(xx, yy, color)
                else:
                    if abs(d2 - r * r) <= r * t:
                        self.set(xx, yy, color)

    def triangle(self, pts, color, fill=False):
        (x0, y0), (x1, y1), (x2, y2) = pts
        if fill:
            minx, maxx = min(x0, x1, x2), max(x0, x1, x2)
            miny, maxy = min(y0, y1, y2), max(y0, y1, y2)
            for yy in range(miny, maxy + 1):
                for xx in range(minx, maxx + 1):
                    d = (y1 - y2) * (xx - x2) + (x2 - x1) * (yy - y2)
                    a = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
                    b = (y2 - y0) * (xx - x2) + (x0 - x2) * (yy - y2)
                    c = (y2 - y0) * (x1 - x2) + (x0 - x2) * (y1 - y2)
                    if (d >= 0) == (a >= 0) and (b >= 0) == (a >= 0) and (c >= 0) == (a >= 0):
                        self.set(xx, yy, color)
            return
        self.line(x0, y0, x1, y1, color, 2)
        self.line(x1, y1, x2, y2, color, 2)
        self.line(x2, y2, x0, y0, color, 2)


def text_w(s, scale):
    return len(s) * CHAR_ADV * scale - scale


def draw_text(cv, x, y, s, scale, color=BLACK):
    s = s.upper()
    cx = x
    for ch in s:
        glyph = FONT.get(ch, BLANK)
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == '1':
                    cv.fill_rect(cx + col * scale, y + row * scale,
                                 scale, scale, color)
        cx += CHAR_ADV * scale
    return cx


def draw_text_centered(cv, cx, y, s, scale, color=BLACK):
    draw_text(cv, cx - text_w(s, scale) // 2, y, s, scale, color)


def wrap(s, max_chars):
    words, lines, cur = s.split(' '), [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if len(trial) <= max_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- pictograms
def pic_scales(cv, x, y, s):
    # Scales of justice: pole, beam, two pans.
    cv.vline(x + s // 2, y + 6, s - 16, BLACK, 3)
    cv.hline(x + 4, y + 14, s - 8, BLACK, 3)
    cv.fill_rect(x + s // 2 - 8, y + 2, 16, 4, BLACK)
    for px in (x + 6, x + s - 22):
        cv.line(px + 8, y + 16, px, y + 44, BLACK, 2)
        cv.line(px + 8, y + 16, px + 16, y + 44, BLACK, 2)
        cv.line(px, y + 44, px + 16, y + 44, BLACK, 3)
    cv.hline(x + 10, y + s - 8, s - 20, BLACK, 4)


def pic_plane(cv, x, y, s):
    # Plane silhouette inside a no-fly circle with a slash.
    cx, cy = x + s // 2, y + s // 2
    cv.triangle([(cx + 34, cy - 4), (cx - 26, cy + 6), (cx - 26, cy - 10)],
                BLACK, fill=True)
    cv.line(cx - 6, cy - 2, cx - 22, cy - 24, BLACK, 4)
    cv.line(cx - 6, cy + 2, cx - 22, cy + 22, BLACK, 4)
    cv.line(cx - 26, cy - 2, cx - 34, cy - 14, BLACK, 4)
    cv.circle(cx, cy, 44, BLACK, 3)
    cv.line(cx - 31, cy + 31, cx + 31, cy - 31, BLACK, 4)


def pic_flame(cv, x, y, s):
    cx = x + s // 2
    # Flame outline: pointed top, wide belly, rounded base.
    pts = [(cx, y + 4), (cx - 20, y + 36), (cx - 24, y + 60),
           (cx, y + 80), (cx + 24, y + 60), (cx + 20, y + 36)]
    for a, b in zip(pts, pts[1:] + [pts[0]]):
        cv.line(a[0], a[1], b[0], b[1], BLACK, 3)
    # Inner flame, filled.
    cv.triangle([(cx, y + 42), (cx - 10, y + 70), (cx + 10, y + 70)],
                BLACK, fill=True)
    cv.circle(cx, y + 66, 9, BLACK, fill=True)
    cv.fill_rect(x + 8, y + s - 12, s - 16, 5, BLACK)


def pic_shield(cv, x, y, s):
    cx = x + s // 2
    # Shield outline + padlock.
    cv.line(cx - 30, y + 10, cx + 30, y + 10, BLACK, 3)
    cv.line(cx - 30, y + 10, cx - 30, y + 52, BLACK, 3)
    cv.line(cx + 30, y + 10, cx + 30, y + 52, BLACK, 3)
    cv.line(cx - 30, y + 52, cx, y + 84, BLACK, 3)
    cv.line(cx + 30, y + 52, cx, y + 84, BLACK, 3)
    cv.rect(cx - 14, y + 44, 28, 24, BLACK, 3)
    cv.circle(cx, y + 40, 9, BLACK, 3)
    cv.fill_rect(cx - 2, y + 54, 5, 10, BLACK)


def pic_drone(cv, x, y, s):
    cx, cy = x + s // 2, y + s // 2 - 4
    cv.fill_rect(cx - 16, cy - 10, 32, 20, BLACK)
    cv.fill_rect(cx - 4, cy - 4, 8, 8, PAPER)
    for dx, dy in ((-34, -26), (34, -26), (-34, 26), (34, 26)):
        cv.line(cx, cy, cx + dx, cy + dy, BLACK, 3)
        cv.circle(cx + dx, cy + dy, 11, BLACK, 3)
        cv.hline(cx + dx - 14, cy + dy, 28, BLACK, 2)
    cv.fill_rect(x + 10, y + s - 10, s - 20, 4, BLACK)


def pic_court(cv, x, y, s):
    cx = x + s // 2
    cv.triangle([(cx - 38, y + 30), (cx + 38, y + 30), (cx, y + 6)],
                BLACK, fill=True)
    cv.fill_rect(cx - 3, y + 12, 6, 8, PAPER)
    for dx in (-28, 0, 28):
        cv.fill_rect(cx + dx - 5, y + 36, 10, 40, BLACK)
    cv.fill_rect(x + 8, y + 32, s - 16, 4, BLACK)
    cv.fill_rect(x + 8, y + 78, s - 16, 5, BLACK)
    cv.fill_rect(x + 14, y + 86, s - 28, 4, BLACK)


PICTOGRAMS = [pic_scales, pic_plane, pic_flame, pic_shield, pic_drone, pic_court]

# ---------------------------------------------------------------- content
STORIES = [
    ("NETANYAHU CASE TO BE DROPPED",
     "Israeli judges recommend prosecutors drop the most serious bribery case against caretaker PM Benjamin Netanyahu.",
     "DAILYSUMMARYOF.COM"),
    ("POLAND NO-FLY ZONE",
     "Poland will create a no-fly zone near its Ukraine border after airspace incursions it blamed on Russia.",
     "DAILYSUMMARYOF.COM"),
    ("CAIRO FUEL FIRE KILLS 30",
     "A fuel vehicle overturned and caught fire on a Cairo ring road. At least 30 people killed.",
     "DAILYSUMMARYOF.COM"),
    ("CIA BREACH",
     "US intelligence agencies CIA and ODNI suffer a cybersecurity breach affecting some unclassified information.",
     "REUTERS"),
    ("RSF DRONES KILL 19 IN SUDAN",
     "RSF drone attacks kill 19 people in Sudan's Blue Nile state.",
     "DAILYSUMMARYOF.COM"),
    ("IRAQ COURT BACKS BAGHDAD",
     "Iraq's top court rules the federal government can deploy troops to international borders and oversee oil and gas fields.",
     "DAILYSUMMARYOF.COM"),
]


def draw_page():
    cv = Canvas(W, H, PAPER)
    cv.rect(14, 14, W - 28, H - 28, BLACK, 3)
    cv.rect(20, 20, W - 40, H - 40, BLACK, 1)

    # Masthead
    draw_text_centered(cv, W // 2, 36, "THE WORLD TODAY", 8)
    cv.hline(48, 108, W - 96, BLACK, 4)
    cv.hline(48, 116, W - 96, BLACK, 2)
    draw_text_centered(cv, W // 2, 132, "WEDNESDAY 25 NOVEMBER 2026", 3)
    draw_text_centered(cv, W // 2, 158, "SIX STORIES FROM AROUND THE WORLD - IN ONE PAGE", 2)

    # Grid: 2 columns x 3 rows
    gx, gy = 32, 184
    pw, ph, gap = 472, 252, 16
    for i, (headline, summary, source) in enumerate(STORIES):
        px = gx + (i % 2) * (pw + gap)
        py = gy + (i // 2) * (ph + gap)
        cv.rect(px, py, pw, ph, BLACK, 2)
        # Number tag
        cv.fill_rect(px, py, 34, 26, BLACK)
        draw_text(cv, px + 11, py + 6, str(i + 1), 2, PAPER)
        # Headline, wrapped to panel width
        hlines = wrap(headline, 36)
        hy = py + 12
        for ln in hlines[:2]:
            draw_text(cv, px + 46, hy, ln, 2)
            hy += 20
        cv.hline(px + 14, py + 58, pw - 28, BLACK, 2)
        # Pictogram box (left) + summary (right)
        pic_x, pic_y = px + 14, py + 72
        cv.rect(pic_x, pic_y, 104, 104, BLACK, 2)
        PICTOGRAMS[i](cv, pic_x + 2, pic_y + 2, 100)
        slines = wrap(summary, 25)
        sy = py + 76
        for ln in slines[:6]:
            draw_text(cv, px + 134, sy, ln, 2)
            sy += 19
        # Source line at the bottom of the panel
        cv.hline(px + 14, py + ph - 34, pw - 28, BLACK, 1)
        draw_text(cv, px + 14, py + ph - 24, "SOURCE: " + source, 2)

    # Footer
    draw_text_centered(cv, W // 2, H - 34,
                       "THE WORLD TODAY - 25 NOVEMBER 2026", 2)
    return cv


# ---------------------------------------------------------------- PNG encoder
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(cv):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)  # filter: none
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
    elif os.path.isdir("/output"):
        path = "/output/entry.png"
    else:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "entry.png")
    data = encode_png(draw_page())
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (path, len(data)))


if __name__ == "__main__":
    main()
