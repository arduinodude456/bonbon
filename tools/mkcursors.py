#!/usr/bin/env python3
"""Zeichnet den Bonbon-Mauszeiger und schreibt assets/cursors (braucht Pillow)"""
import math, os, struct, sys
from PIL import Image, ImageDraw
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "cursors")
INK, FILL, PINK = (45, 20, 45, 255), (255, 255, 255, 255), (232, 62, 140, 255)
S = 8 * 32   # gezeichnet im 32er-Raster, achtfach vergroessert
def canvas():
    im = Image.new("RGBA", (S, S)); return im, ImageDraw.Draw(im)
def P(pts): return [(x * 8, y * 8) for x, y in pts]
def shape(d, pts, fill=FILL, w=2):
    p = P(pts); d.line(p + p[:2], fill=INK, width=w * 16, joint="curve"); d.polygon(p, fill=fill)
def dot(d, x, y, r, fill): d.ellipse(P([(x - r, y - r), (x + r, y + r)]), fill=fill)
ARROW = [(3, 2), (3, 24), (9, 19), (13, 28), (19, 25.5), (15, 17), (23, 17)]
def candy(d, x, y, r, a=0.0):
    dot(d, x, y, r + 1.5, INK); dot(d, x, y, r, PINK)
    for k in range(3):
        s = math.degrees(a) + k * 120
        d.pieslice(P([(x - r, y - r), (x + r, y + r)]), s, s + 45, fill=FILL)
def arrow():
    im, d = canvas(); shape(d, ARROW); shape(d, [(5, 6.5), (5, 12), (9.5, 10.5)], PINK, 0); return im
def hand():
    im, d = canvas()
    def box(x0, y0, x1, y1, grow, c): d.rounded_rectangle(P([(x0 - grow, y0 - grow), (x1 + grow, y1 + grow)]), radius=(2.5 + grow) * 8, fill=c)
    parts = [(10, 3, 15, 22), (14, 12, 19, 22), (18, 13, 23, 22), (22, 14, 27, 23), (10, 17, 27, 29), (5, 15, 11, 24)]
    for p in parts: box(*p, 1.5, INK)
    for p in parts: box(*p, 0, FILL)
    d.rectangle(P([(11, 26), (26, 28)]), fill=PINK); return im
def text():
    im, d = canvas()
    for pts in ([(11, 5), (16, 7), (21, 5)], [(11, 27), (16, 25), (21, 27)], [(16, 7), (16, 25)]): d.line(P(pts), fill=INK, width=40, joint="curve")
    for pts in ([(11, 5), (16, 7), (21, 5)], [(11, 27), (16, 25), (21, 27)], [(16, 7), (16, 25)]): d.line(P(pts), fill=FILL, width=14, joint="curve")
    return im
def double(angle):
    im, d = canvas()
    shape(d, [(2, 16), (9, 9), (9, 13.5), (23, 13.5), (23, 9), (30, 16), (23, 23), (23, 18.5), (9, 18.5), (9, 23)])
    return im.rotate(angle, Image.BICUBIC)
def move():
    im, d = canvas(); h = [(16, 2), (22, 8), (18, 8), (18, 14), (24, 14), (24, 10), (30, 16), (24, 22), (24, 18), (18, 18), (18, 24), (22, 24), (16, 30), (10, 24), (14, 24), (14, 18), (8, 18), (8, 22), (2, 16), (8, 10), (8, 14), (14, 14), (14, 8), (10, 8)]
    shape(d, h); candy(d, 16, 16, 3); return im
def cross():
    im, d = canvas()
    for c, w in ((INK, 40), (FILL, 14)):
        d.line(P([(16, 3), (16, 29)]), fill=c, width=w); d.line(P([(3, 16), (29, 16)]), fill=c, width=w)
    dot(d, 16, 16, 2, PINK); return im
def no():
    im, d = canvas(); dot(d, 16, 16, 13, INK); dot(d, 16, 16, 11.5, PINK); dot(d, 16, 16, 7, FILL); d.line(P([(10, 10), (22, 22)]), fill=PINK, width=36); return im
def wait(i):
    im, d = canvas(); candy(d, 16, 16, 11, i * math.pi / 18); return im
def progress(i):
    im = arrow(); candy(ImageDraw.Draw(im), 23, 23, 6.5, i * math.pi / 18); return im
def write(name, frames, hot, delay=60):
    chunks = []
    for size in (24, 32, 48):
        for im in frames:
            px = im.resize((size, size), Image.LANCZOS)
            data = b"".join(struct.pack("<I", a << 24 | (r * a // 255) << 16 | (g * a // 255) << 8 | b * a // 255) for r, g, b, a in struct.iter_unpack("4B", px.tobytes()))
            head = struct.pack("<9I", 36, 0xfffd0002, size, 1, size, size, hot[0] * size // 32, hot[1] * size // 32, delay if len(frames) > 1 else 0)
            chunks.append((size, head + data))
    pos = 16 + 12 * len(chunks); toc = b""
    for size, c in chunks: toc += struct.pack("<3I", 0xfffd0002, size, pos); pos += len(c)
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(b"Xcur" + struct.pack("<3I", 16, 0x10000, len(chunks)) + toc + b"".join(c for _, c in chunks))
CURSORS = [  # Name, Bilder, Klickpunkt, weitere Namen
    ("left_ptr", [arrow()], (3, 2), "default arrow top_left_arrow"),
    ("pointer", [hand()], (12, 3), "hand1 hand2 pointing_hand openhand closedhand grab grabbing"),
    ("text", [text()], (16, 16), "xterm ibeam"),
    ("wait", [wait(i) for i in range(12)], (16, 16), "watch"),
    ("progress", [progress(i) for i in range(12)], (3, 2), "left_ptr_watch half-busy"),
    ("ew-resize", [double(0)], (16, 16), "sb_h_double_arrow left_side right_side col-resize e-resize w-resize h_double_arrow"),
    ("ns-resize", [double(90)], (16, 16), "sb_v_double_arrow top_side bottom_side row-resize n-resize s-resize v_double_arrow"),
    ("nwse-resize", [double(-45)], (16, 16), "top_left_corner bottom_right_corner nw-resize se-resize"),
    ("nesw-resize", [double(45)], (16, 16), "top_right_corner bottom_left_corner ne-resize sw-resize"),
    ("move", [move()], (16, 16), "fleur all-scroll size_all"),
    ("crosshair", [cross()], (16, 16), "cross tcross"),
    ("not-allowed", [no()], (16, 16), "crossed_circle no-drop forbidden")]
os.makedirs(OUT, exist_ok=True)
for name, frames, hot, aliases in CURSORS:
    write(name, frames, hot)
    for a in aliases.split():
        p = os.path.join(OUT, a)
        if os.path.lexists(p): os.remove(p)
        os.symlink(name, p)
if len(sys.argv) > 1:   # Vorschaubild
    pv = Image.new("RGBA", (6 * 96, 2 * 96), (150, 150, 165, 255))
    for n, (_, frames, _, _) in enumerate(CURSORS): pv.alpha_composite(frames[0].resize((80, 80), Image.LANCZOS), (n % 6 * 96 + 8, n // 6 * 96 + 8))
    pv.save(sys.argv[1])
