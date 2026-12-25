#!/usr/bin/env python3
"""Shiba barista pouring latte art — flat illustration, stdlib only.

Hand-rasterised into an RGB buffer at 2x supersampling, box-downsampled,
and encoded as PNG with zlib/struct. Deterministic, no external assets.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)

# palette
INK = (74, 44, 32)
WALL = (246, 227, 197)
WALL2 = (238, 210, 172)
TEAL = (38, 110, 108)
TEAL_D = (27, 82, 84)
SAGE = (150, 178, 150)
WOOD = (166, 106, 62)
WOOD_D = (128, 76, 42)
WOOD_L = (196, 138, 86)
ORANGE = (232, 139, 58)
ORANGE_D = (205, 108, 38)
CREAM = (255, 243, 220)
CREAM_D = (245, 222, 182)
PINK = (244, 168, 152)
RED = (196, 62, 52)
COFFEE = (110, 64, 34)
COFFEE_D = (84, 46, 24)
MILK = (255, 250, 238)
STEEL = (196, 206, 212)
STEEL_D = (140, 154, 164)
WHITE = (255, 255, 255)
GOLD = (240, 184, 84)
LEAF = (86, 150, 92)
LEAF_D = (58, 118, 70)


def _set(x, y, c):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = c


def rect(x0, y0, x1, y1, c):
    x0, y0, x1, y1 = int(x0 * SS), int(y0 * SS), int(x1 * SS), int(y1 * SS)
    row = bytes(c) * max(0, x1 - x0)
    for y in range(max(0, y0), min(SH, y1)):
        i = (y * SW + max(0, x0)) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        x0, x1 = int(cx - dx), int(cx + dx)
        row = bytes(c) * max(0, x1 - x0)
        yy = min(max(y, 0), SH - 1)
        i = (yy * SW + max(0, x0)) * 3
        buf[i:i + len(row)] = row


def rot_ellipse(cx, cy, rx, ry, deg, c):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    R = max(rx, ry)
    for yy in range(int((cy - R) * SS), int((cy + R) * SS) + 1):
        for xx in range(int((cx - R) * SS), int((cx + R) * SS) + 1):
            dx, dy = xx / SS - cx, yy / SS - cy
            u = dx * ca + dy * sa
            v = -dx * sa + dy * ca
            if (u / rx) ** 2 + (v / ry) ** 2 <= 1:
                _set(xx, yy, c)


def polygon(pts, c):
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            x0, x1 = int(xs[k]), int(xs[k + 1])
            row = bytes(c) * max(0, x1 - x0)
            yy = min(max(y, 0), SH - 1)
            i = (yy * SW + max(0, x0)) * 3
            buf[i:i + len(row)] = row


def line(x0, y0, x1, y1, w, c):
    """Thick round-capped segment."""
    r = w / 2
    minx, maxx = min(x0, x1) - r, max(x0, x1) + r
    miny, maxy = min(y0, y1) - r, max(y0, y1) + r
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy or 1
    for yy in range(int(miny * SS), int(maxy * SS) + 1):
        py = yy / SS
        for xx in range(int(minx * SS), int(maxx * SS) + 1):
            px = xx / SS
            t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
            if (px - (x0 + t * dx)) ** 2 + (py - (y0 + t * dy)) ** 2 <= r * r:
                _set(xx, yy, c)


def polyline(pts, w, c, closed=False):
    seq = list(pts) + ([pts[0]] if closed else [])
    for a, b in zip(seq, seq[1:]):
        line(a[0], a[1], b[0], b[1], w, c)


def bezier(p0, p1, p2, p3, w, c, taper=None):
    prev = p0
    steps = 40
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
        ww = w if taper is None else w + (taper - w) * t
        line(prev[0], prev[1], x, y, ww, c)
        prev = (x, y)


def arc(cx, cy, rx, ry, a0, a1, w, c):
    steps = 48
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, c)
        prev = p


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, c)


def heart(cx, cy, s, yscale, c):
    pts = []
    for i in range(80):
        t = 2 * math.pi * i / 80
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s, cy - y * s * yscale))
    polygon(pts, c)


def outlined_ellipse(cx, cy, rx, ry, c, ow=5):
    ellipse(cx, cy, rx + ow, ry + ow, INK)
    ellipse(cx, cy, rx, ry, c)


def outlined_poly(pts, c, ow=5):
    polygon(pts, c)
    polyline(pts, ow, INK, closed=True)


# ---------------------------------------------------------------- scene
def background():
    rect(0, 0, 1024, 1024, WALL)
    # subtle wall panels
    for x in range(0, 1024, 128):
        rect(x, 0, x + 3, 800, WALL2)
    rect(0, 640, 1024, 800, SAGE)
    rect(0, 640, 1024, 652, TEAL_D)
    # arched window, left
    rrect(52, 96, 292, 540, 110, INK)
    rrect(64, 108, 280, 528, 100, (188, 222, 226))
    ellipse(150, 210, 52, 52, GOLD)                      # sun
    ellipse(215, 300, 58, 26, WHITE)
    ellipse(255, 285, 40, 20, WHITE)
    polygon([(64, 528), (64, 440), (150, 380), (230, 440), (280, 410), (280, 528)], SAGE)
    line(172, 108, 172, 528, 10, INK)
    line(64, 330, 280, 330, 10, INK)
    # striped awning over window
    for i in range(6):
        c = RED if i % 2 == 0 else CREAM
        polygon([(52 + i * 40, 96), (92 + i * 40, 96), (86 + i * 40, 150), (58 + i * 40, 150)], c)
    polyline([(52, 96), (292, 96), (286, 150), (58, 150)], 5, INK, closed=True)
    # menu board, right (chalk squiggles, no words)
    rrect(688, 74, 976, 336, 18, WOOD_D)
    rrect(704, 90, 960, 320, 12, TEAL_D)
    # chalk cup icon
    polyline([(748, 128), (812, 128), (804, 172), (756, 172)], 6, CREAM, closed=True)
    arc(822, 148, 18, 16, -80, 80, 6, CREAM)
    bezier((768, 112), (758, 98), (778, 92), (768, 80), 5, CREAM)
    bezier((792, 112), (782, 98), (802, 92), (792, 80), 5, CREAM)
    for row, y in enumerate((210, 248, 286)):
        x = 730
        while x < 880:
            seg = 34 if (x // 10 + row) % 3 else 20
            line(x, y, min(x + seg, 884), y, 6, CREAM)
            x += seg + 16
        ellipse(922, y, 7, 7, GOLD)
        line(936, y, 948, y, 6, CREAM)
    # shelf with jars under menu board
    rect(700, 392, 968, 408, WOOD)
    rect(700, 392, 968, 398, WOOD_L)
    for i, (jx, jc) in enumerate(((724, COFFEE), (796, GOLD), (868, RED))):
        rrect(jx, 330, jx + 54, 392, 10, INK)
        rrect(jx + 5, 335, jx + 49, 387, 8, (226, 238, 238))
        polygon([(jx + 8, 392), (jx + 46, 392), (jx + 46, 356), (jx + 8, 362)], jc)
        for bx, by in ((16, 374), (30, 382), (40, 370), (22, 364)):
            rot_ellipse(jx + bx, by, 7, 5, 30, COFFEE_D)
        rect(jx + 2, 322, jx + 52, 336, WOOD_D)
    # hanging lamps
    for lx in (430, 610):
        line(lx, 0, lx, 74, 6, INK)
        polygon([(lx - 52, 122), (lx + 52, 122), (lx + 26, 72), (lx - 26, 72)], TEAL)
        polyline([(lx - 52, 122), (lx + 52, 122), (lx + 26, 72), (lx - 26, 72)], 5, INK, closed=True)
        ellipse(lx, 132, 20, 16, GOLD)
    # bunting
    bezier((300, 40), (430, 96), (560, 96), (680, 36), 4, INK)
    for i in range(7):
        t = (i + 0.5) / 7
        mt = 1 - t
        x = mt**3 * 300 + 3 * mt * mt * t * 430 + 3 * mt * t * t * 560 + t**3 * 680
        y = mt**3 * 40 + 3 * mt * mt * t * 96 + 3 * mt * t * t * 96 + t**3 * 36
        c = (RED, GOLD, TEAL, PINK)[i % 4]
        polygon([(x - 20, y), (x + 20, y), (x, y + 42)], c)


def counter():
    # counter top + front
    rect(0, 792, 1024, 852, WOOD_L)
    rect(0, 792, 1024, 806, (222, 168, 112))
    line(0, 792, 1024, 792, 6, INK)
    rect(0, 852, 1024, 1024, WOOD)
    line(0, 852, 1024, 852, 6, INK)
    for x in range(64, 1024, 128):
        line(x, 862, x, 1014, 5, WOOD_D)
    # croissant plate, left foreground
    outlined_ellipse(118, 878, 96, 24, WHITE, 4)
    outlined_ellipse(118, 872, 76, 17, CREAM_D, 3)
    for dx, s in ((-52, 30), (-18, 38), (18, 38), (52, 30)):
        outlined_ellipse(118 + dx, 844 - (10 if abs(dx) < 30 else 0), s, s * 0.72, (216, 150, 74), 4)
    arc(100, 836, 16, 20, -70, 110, 5, WOOD_D)
    arc(136, 836, 16, 20, -110, 70, 5, WOOD_D)
    # scattered coffee beans
    for bx, by, a in ((330, 884, 30), (392, 912, -20), (958, 952, 40), (940, 884, -35), (70, 946, 15)):
        rot_ellipse(bx, by, 17, 12, a, COFFEE_D)
        line(bx - 10, by + 6, bx + 10, by - 6, 4, COFFEE)
    # potted plant, far right on counter
    polygon([(928, 792), (996, 792), (984, 716), (940, 716)], RED)
    polyline([(928, 792), (996, 792), (984, 716), (940, 716)], 5, INK, closed=True)
    rect(934, 700, 990, 722, (168, 50, 42))
    for a, ln in ((-50, 74), (-22, 92), (6, 100), (34, 88), (58, 68)):
        ex = 962 + ln * math.sin(math.radians(a))
        ey = 706 - ln * math.cos(math.radians(a))
        bezier((962, 706), (962 + (ex - 962) * 0.3, 706 - ln * 0.6),
               (ex, ey + 26), (ex, ey), 7, LEAF_D)
        rot_ellipse(ex, ey, 26, 13, a - 90, LEAF)


def shiba():
    # curled tail, left of body
    arc(212, 668, 66, 66, 40, 400, 52, INK)
    arc(212, 668, 66, 66, 40, 400, 40, ORANGE)
    arc(212, 668, 66, 66, 300, 400, 40, CREAM)
    ellipse(212, 668, 30, 30, SAGE)
    # torso (shirt) behind counter
    outlined_ellipse(425, 716, 216, 196, CREAM, 6)
    # left arm resting down with towel
    bezier((268, 646), (196, 700), (188, 762), (226, 806), 64, INK)
    bezier((268, 646), (196, 700), (188, 762), (226, 806), 50, ORANGE)
    outlined_ellipse(232, 812, 40, 30, ORANGE, 5)
    polygon([(196, 800), (268, 800), (258, 884), (206, 884)], WHITE)
    polyline([(196, 800), (268, 800), (258, 884), (206, 884)], 5, INK, closed=True)
    line(210, 824, 254, 824, 6, TEAL)
    line(212, 846, 252, 846, 6, TEAL)
    # apron
    outlined_poly([(312, 606), (540, 606), (584, 806), (268, 806)], TEAL, 6)
    outlined_ellipse(356, 690, 18, 18, GOLD, 4)  # badge
    heart(356, 690, 0.65, 1.0, RED)
    rrect(386, 700, 472, 772, 12, TEAL_D)    # pocket
    polyline([(386, 700), (472, 700), (472, 772), (386, 772)], 4, INK, closed=True)
    heart(429, 736, 1.15, 1.0, GOLD)         # pocket emblem
    line(292, 660, 562, 660, 6, TEAL_D)
    bezier((312, 606), (380, 640), (476, 640), (540, 606), 7, TEAL_D)
    # ears
    outlined_poly([(252, 330), (282, 128), (392, 244)], ORANGE, 6)
    outlined_poly([(468, 244), (584, 132), (606, 336)], ORANGE, 6)
    polygon([(282, 292), (300, 182), (356, 250)], PINK)
    polygon([(508, 252), (566, 188), (578, 296)], PINK)
    # head
    outlined_ellipse(428, 398, 208, 190, ORANGE, 6)
    # cream cheek / muzzle markings
    ellipse(428, 492, 158, 104, CREAM)
    ellipse(300, 452, 62, 74, CREAM)
    ellipse(556, 452, 62, 74, CREAM)
    ellipse(478, 500, 98, 72, (255, 248, 232))
    # barista cap between the ears
    polygon([(292, 300), (300, 226), (360, 184), (500, 184), (558, 228), (566, 300),
             (500, 268), (360, 268)], TEAL)
    polyline([(292, 300), (300, 226), (360, 184), (500, 184), (558, 228), (566, 300)], 6, INK)
    bezier((292, 300), (380, 262), (480, 262), (566, 300), 8, TEAL_D)
    ellipse(429, 192, 17, 13, GOLD)
    line(360, 196, 352, 262, 5, TEAL_D)
    line(500, 196, 508, 262, 5, TEAL_D)
    heart(429, 232, 1.0, 1.0, GOLD)
    # cream brow dots (shiba marking)
    ellipse(348, 352, 26, 15, CREAM)
    ellipse(508, 352, 26, 15, CREAM)
    # focused brows, angled down toward the cup
    line(320, 376, 376, 386, 9, INK)
    line(480, 386, 536, 374, 9, INK)
    # eyes looking down-right at the pour
    ellipse(352, 414, 19, 26, INK)
    ellipse(506, 412, 19, 26, INK)
    ellipse(359, 420, 6, 8, WHITE)
    ellipse(513, 418, 6, 8, WHITE)
    # blush
    ellipse(292, 478, 30, 17, PINK)
    ellipse(566, 478, 30, 17, PINK)
    # nose + tiny concentrated mouth, tongue tip of effort
    outlined_ellipse(552, 478, 36, 26, INK, 3)
    ellipse(540, 468, 12, 8, (140, 110, 96))
    bezier((552, 504), (548, 524), (528, 532), (512, 524), 6, INK)
    bezier((512, 524), (500, 540), (522, 552), (534, 538), 6, INK)
    outlined_ellipse(522, 544, 15, 19, PINK, 4)
    # bow tie
    outlined_poly([(428, 578), (366, 548), (366, 608)], RED, 5)
    outlined_poly([(428, 578), (490, 548), (490, 608)], RED, 5)
    outlined_ellipse(428, 578, 17, 17, (168, 50, 42), 4)


def pour():
    # right arm reaching to the pitcher
    bezier((540, 668), (606, 656), (622, 612), (598, 580), 66, INK)
    bezier((540, 668), (606, 656), (622, 612), (598, 580), 52, ORANGE)
    # pitcher handle (behind paw)
    arc(578, 586, 34, 44, 90, 300, 15, INK)
    arc(578, 586, 34, 44, 90, 300, 8, STEEL_D)
    # pitcher body, tilted toward cup
    body = [(592, 512), (706, 534), (684, 656), (606, 640)]
    outlined_poly(body, STEEL, 6)
    polygon([(592, 512), (706, 534), (700, 566), (596, 546)], STEEL_D)
    ellipse(649, 523, 58, 15, MILK)          # milk surface
    polygon([(606, 612), (688, 628), (684, 656), (606, 640)], STEEL_D)
    polyline([(622, 560), (614, 624)], 12, WHITE)  # highlight
    # spout
    outlined_poly([(700, 530), (762, 562), (694, 584)], STEEL, 6)
    # paw gripping handle
    outlined_ellipse(584, 584, 31, 36, ORANGE, 5)
    arc(572, 574, 12, 16, -60, 120, 5, ORANGE_D)
    arc(592, 572, 12, 16, -60, 120, 5, ORANGE_D)
    # milk stream: thin, graceful arc into the cup
    bezier((756, 564), (774, 632), (762, 684), (748, 726), 13, INK)
    bezier((756, 564), (774, 632), (762, 684), (748, 726), 9, MILK)


def cup():
    cx = 748
    # saucer
    outlined_ellipse(cx, 884, 176, 34, WHITE, 5)
    ellipse(cx, 878, 128, 22, CREAM_D)
    # handle
    arc(cx + 148, 800, 46, 52, -75, 85, 30, INK)
    arc(cx + 148, 800, 46, 52, -75, 85, 18, WHITE)
    # cup body
    body = [(cx - 148, 738), (cx + 148, 738), (cx + 112, 862), (cx - 112, 862)]
    outlined_poly(body, WHITE, 6)
    polygon([(cx - 148, 738), (cx + 148, 738), (cx + 140, 792), (cx - 140, 792)], (238, 244, 244))
    # teal band + heart emblem on cup
    polygon([(cx - 136, 806), (cx + 136, 806), (cx + 124, 850), (cx - 124, 850)], TEAL)
    heart(cx, 828, 1.25, 1.0, CREAM)
    # coffee surface with latte art
    outlined_ellipse(cx, 738, 148, 46, COFFEE, 6)
    ellipse(cx, 738, 128, 37, COFFEE_D)
    ellipse(cx, 736, 118, 33, COFFEE)
    # rosetta wings + heart centre, cream on coffee
    for s in (-1, 1):
        for i, (dx, dy, rx) in enumerate(((58, -13, 30), (72, 2, 26), (58, 15, 21))):
            rot_ellipse(cx + s * dx, 736 + dy, rx, 9, s * (18 + i * 14), MILK)
    heart(cx, 736, 3.1, 0.62, MILK)
    heart(cx, 739, 1.9, 0.62, COFFEE)
    heart(cx, 740, 1.05, 0.62, MILK)
    # splash where stream lands
    ellipse(748, 724, 20, 7, MILK)
    # steam curls
    bezier((846, 692), (820, 640), (872, 596), (838, 536), 13, INK)
    bezier((846, 692), (820, 640), (872, 596), (838, 536), 8, (255, 252, 244))


def render():
    background()
    shiba()
    counter()
    # towel hangs over counter front: redraw after counter
    polygon([(196, 808), (302, 808), (292, 912), (206, 912)], WHITE)
    polyline([(196, 808), (302, 808), (292, 912), (206, 912)], 5, INK, closed=True)
    line(204, 842, 296, 842, 8, TEAL)
    line(206, 872, 294, 872, 8, TEAL)
    outlined_ellipse(232, 812, 38, 27, ORANGE, 5)
    pour()
    cup()


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            j = (y * W + x) * 3
            n = SS * SS
            out[j], out[j + 1], out[j + 2] = r // n, g // n, b // n
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    rgb = downsample()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        size = write_png(path, rgb)
    except OSError:
        path = "./entry.png"
        size = write_png(path, rgb)
    assert size <= 1_048_576, size
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
