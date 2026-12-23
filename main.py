#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

Pure standard-library renderer: a small supersampling rasteriser plus a
hand-rolled PNG encoder, so the entry runs anywhere python3 does
(no Pillow or other third-party packages required).

Writes a 1024x1024 PNG to /output/entry.png (or argv[1] if given).

Revision pass: extra drifting broth droplets and sparkles were added
around the cup so the zero-gravity escape reads even at thumbnail size.
Finisher pass: verified the scene still renders at 1024x1024 with the
standard library alone before the repository push.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2                      # supersampling factor (2x) for anti-aliasing
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)
CLIP = None                 # (cx, cy, r) in design coords, or None


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# palette
INK    = C('#1d2438')
NAVY1  = C('#22344f')
NAVY2  = C('#101a2c')
PANEL  = C('#2b405e')
METAL  = C('#8fa6bd')
METAL_D = C('#5d728c')
SPACE  = C('#060b1c')
EARTH  = C('#2f7fd0')
EARTH_D = C('#1d5aa8')
LAND   = C('#43b06a')
LAND2  = C('#7cc47f')
CLOUD  = C('#eef6ff')
ATMO   = C('#8fd8ff')
ORANGE = C('#e8893a')
ORANGE_D = C('#c96a24')
CREAM  = C('#fff3e0')
WHITE  = C('#f7f9fc')
SUIT_SH = C('#c9d6e4')
PINK   = C('#f6a8b8')
RED    = C('#d93b3b')
NOODLE = C('#ffd76a')
NOODLE_D = C('#d98a2b')
BROTH  = C('#f2a541')
TEAL   = C('#2ec4b6')
YELLOW = C('#ffd166')


def _span(y, x0, x1, col, alpha=1.0):
    """Fill one scanline span (design coords already scaled)."""
    if y < 0 or y >= CH:
        return
    if CLIP is not None:
        cx, cy, r = CLIP[0] * SS, CLIP[1] * SS, CLIP[2] * SS
        dy = y - cy
        if abs(dy) > r:
            return
        dx = math.sqrt(r * r - dy * dy)
        x0 = max(x0, int(cx - dx))
        x1 = min(x1, int(cx + dx))
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    base = y * CW * 3
    if alpha >= 1.0:
        row = bytes(col) * (x1 - x0 + 1)
        buf[base + x0 * 3: base + (x1 + 1) * 3] = row
    else:
        ia = 1.0 - alpha
        for x in range(x0, x1 + 1):
            i = base + x * 3
            buf[i] = int(buf[i] * ia + col[0] * alpha)
            buf[i + 1] = int(buf[i + 1] * ia + col[1] * alpha)
            buf[i + 2] = int(buf[i + 2] * ia + col[2] * alpha)


def rect(x, y, w, h, col, alpha=1.0):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, int(x * SS), int((x + w) * SS) - 1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        t = ((yy / SS) - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, int((cx - dx) * SS), int((cx + dx) * SS), col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def polygon(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(pts)
    for yy in range(y0, y1 + 1):
        y = yy / SS
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), col, alpha)


def rot_pts(cx, cy, pts, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


def rellipse(cx, cy, rx, ry, deg, col, alpha=1.0):
    pts = []
    for i in range(72):
        t = 2 * math.pi * i / 72
        pts.append((rx * math.cos(t), ry * math.sin(t)))
    polygon(rot_pts(cx, cy, pts, deg), col, alpha)


def rrect(cx, cy, w, h, r, deg, col, alpha=1.0):
    pts = []
    for (ox, oy, a0) in [(w/2-r, -h/2+r, -90), (w/2-r, h/2-r, 0),
                         (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180)]:
        for i in range(9):
            t = math.radians(a0 + i * 11.25)
            pts.append((ox + r * math.cos(t), oy + r * math.sin(t)))
    polygon(rot_pts(cx, cy, pts, deg), col, alpha)


def stamp(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def stroke(pts, width, col, alpha=1.0):
    r = width / 2
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(2.0, r * 0.45)))
        for s in range(steps + 1):
            t = s / steps
            stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col, alpha)


def bez(p0, p1, p2, p3, n=60):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        x = mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0]
        y = mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]
        pts.append((x, y))
    return pts


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=1.0, rot=0):
    pts = []
    steps = max(8, int(abs(a1 - a0) / 4))
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((rx * math.cos(t), ry * math.sin(t)))
    stroke(rot_pts(cx, cy, pts, rot), width, col, alpha)


def outline_ellipse(cx, cy, rx, ry, width, col, rot=0, alpha=1.0):
    arc(cx, cy, rx, ry, 0, 360, width, col, alpha, rot)


# tiny 5x7 bitmap font for the few labels in the scene
FONT = {
    'R': ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    'A': [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    'M': ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    'E': ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    'N': ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    'Z': ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    'O': [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    'G': [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    'V': ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    'T': ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    'Y': ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    'I': ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    'S': [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    'U': ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    'P': ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    '>': ["#....", ".#...", "..#..", "...#.", "..#..", ".#...", "#...."],
    ' ': ["....."] * 7,
    '!': ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
}


def text(cx, cy, s, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '#':
                    rect(x + gx * scale, cy - 3.5 * scale + gy * scale,
                         scale * 0.92, scale * 0.92, col)
        x += 6 * scale


def sparkle(cx, cy, r, col):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
             (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
             (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
             (cx - r * 0.22, cy - r * 0.22)], col)


def droplet(cx, cy, r):
    circle(cx, cy, r, BROTH)
    circle(cx - r * 0.35, cy - r * 0.35, r * 0.32, CREAM)


def narutomaki(cx, cy, r, deg=0):
    circle(cx, cy, r, INK)
    circle(cx, cy, r - 3, WHITE)
    pts = []
    for i in range(41):
        t = i / 40 * math.pi * 3.2
        rr = (r - 7) * i / 40
        pts.append((rr * math.cos(t), rr * math.sin(t)))
    stroke(rot_pts(cx, cy, pts, deg), 5, PINK)


def egg(cx, cy, deg):
    rellipse(cx, cy, 34, 26, deg, INK)
    rellipse(cx, cy, 31, 23, deg, WHITE)
    rellipse(cx, cy, 15, 12, deg, YELLOW)
    rellipse(cx - 4, cy - 4, 6, 4, deg, C('#ffe9a8'))


def draw():
    # ---- cabin wall -------------------------------------------------
    for yy in range(H):
        t = yy / H
        col = tuple(int(NAVY1[i] * (1 - t) + NAVY2[i] * t) for i in range(3))
        rect(0, yy, W, 1, col)
    # slightly lighter cabin panel behind the corgi so the suit pops
    rrect(400, 540, 760, 800, 60, 0, C('#243650'))
    # wall panels + rivets
    for x in (60, 300, 940):
        stroke([(x, 0), (x, H)], 4, PANEL)
    stroke([(0, 905), (W, 905)], 5, PANEL)
    for x in range(40, W, 120):
        circle(x, 928, 6, METAL_D)
        circle(x, 40, 6, METAL_D)
    # pipe along the top
    rect(0, 58, W, 26, METAL_D)
    rect(0, 64, W, 8, METAL)
    for x in (150, 470, 900):
        rect(x, 52, 22, 38, PANEL)
    # blinking panel lights, top-left
    rrect(128, 150, 150, 64, 14, 0, PANEL)
    for i, col in enumerate([RED, YELLOW, TEAL]):
        circle(88 + i * 42, 150, 13, INK)
        circle(88 + i * 42, 150, 10, col)
    # wall sign (kept clear of the helmet bubble)
    rrect(100, 262, 176, 92, 16, -4, C('#f4e3c2'))
    rrect(100, 262, 162, 76, 12, -4, C('#fff7e6'))
    text(100, 248, "RAMEN", 4.4, RED)
    text(100, 286, "> GRAVITY", 2.9, INK)

    # ---- window with Earth ------------------------------------------
    wx, wy = 745, 300
    circle(wx, wy, 268, INK)
    circle(wx, wy, 258, METAL)
    circle(wx, wy, 238, METAL_D)
    circle(wx, wy, 228, SPACE)
    global CLIP
    CLIP = (wx, wy, 228)
    # stars
    stars = [(580, 150, 4), (660, 105, 3), (820, 120, 5), (920, 190, 4),
             (600, 300, 3), (950, 330, 3), (700, 180, 3), (880, 260, 3),
             (640, 420, 3), (930, 450, 4), (770, 90, 3)]
    for sx, sy, sr in stars:
        circle(sx, sy, sr, CLOUD)
    sparkle(875, 155, 20, CLOUD)
    sparkle(615, 215, 14, YELLOW)
    # Earth: a round planet low in the window, blue first, land as blobs
    ellipse(wx + 55, wy + 300, 300, 285, EARTH_D)
    ellipse(wx + 35, wy + 285, 292, 278, EARTH)
    ellipse(wx - 40, wy + 200, 190, 150, C('#4a9fe0'), 0.55)   # lit side
    # continents: clustered circles read as landmasses, not saucers
    for (cx, cy, r, col) in [
            (645, 425, 38, LAND), (682, 448, 32, LAND), (658, 472, 27, LAND2),
            (712, 420, 24, LAND2), (622, 462, 21, LAND),
            (848, 412, 40, LAND), (892, 440, 33, LAND), (862, 468, 28, LAND2),
            (810, 452, 23, LAND2), (922, 478, 21, LAND),
            (752, 518, 34, LAND), (798, 532, 26, LAND2), (708, 532, 21, LAND)]:
        circle(cx, cy, r, col)
    # ocean shading low on the planet
    ellipse(wx + 90, wy + 430, 240, 130, EARTH_D, 0.45)
    # clouds: thin curved wisps, not white ovals
    for (cx, cy, rx, ry, a0, a1) in [(680, 400, 95, 60, 190, 320),
                                     (870, 385, 105, 62, 200, 330),
                                     (770, 480, 130, 70, 185, 315),
                                     (640, 500, 70, 45, 200, 320)]:
        arc(cx, cy, rx, ry, a0, a1, 13, CLOUD, 0.85)
    # atmosphere rim along the planet's top curve
    arc(wx + 35, wy + 285, 292, 278, 195, 345, 10, ATMO, 0.95)
    CLIP = None
    # window bolts + glass shine
    for i in range(10):
        t = 2 * math.pi * i / 10 + 0.3
        circle(wx + 248 * math.cos(t), wy + 248 * math.sin(t), 10, INK)
        circle(wx + 248 * math.cos(t), wy + 248 * math.sin(t), 7, METAL)
    arc(wx, wy, 205, 205, 140, 215, 16, CLOUD, 0.28)

    # ---- escaping food in the background ----------------------------
    egg(105, 585, -25)
    narutomaki(905, 640, 30, 20)
    droplet(120, 470, 13)
    droplet(945, 760, 16)
    droplet(855, 850, 11)
    # seasoning packet drifting top-left of corgi
    rrect(86, 500, 92, 64, 8, -18, INK)
    rrect(86, 500, 84, 56, 7, -18, TEAL)
    text(86, 500, "SOUP", 3.4, WHITE)

    # ---- corgi: tail, legs, body ------------------------------------
    # tail nub
    rellipse(262, 700, 52, 40, -30, INK)
    rellipse(262, 700, 46, 34, -30, ORANGE)
    rellipse(244, 686, 24, 17, -30, CREAM)
    # backpack
    rrect(268, 565, 110, 190, 34, 14, INK)
    rrect(268, 565, 98, 178, 30, 14, METAL)
    rrect(268, 520, 70, 60, 16, 14, TEAL)
    circle(252, 620, 14, RED)
    # legs kicking (suit legs + boot paws)
    stroke([(345, 730), (300, 815), (255, 855)], 74, INK)
    stroke([(345, 730), (300, 815), (255, 855)], 62, WHITE)
    rellipse(240, 862, 52, 34, -18, INK)
    rellipse(240, 862, 45, 28, -18, ORANGE)
    for i in range(3):
        circle(208 + i * 26, 848 - i * 4, 9, CREAM)
    stroke([(470, 735), (520, 815), (545, 855)], 74, INK)
    stroke([(470, 735), (520, 815), (545, 855)], 62, WHITE)
    rellipse(552, 868, 52, 34, 10, INK)
    rellipse(552, 868, 45, 28, 10, ORANGE)
    for i in range(3):
        circle(532 + i * 26, 852 + i * 4, 9, CREAM)
    # body suit
    rellipse(405, 615, 158, 172, -10, INK)
    rellipse(405, 615, 148, 162, -10, WHITE)
    rellipse(420, 660, 105, 118, -10, CREAM)          # belly
    arc(405, 615, 148, 162, 300, 60, 14, SUIT_SH, 0.8, -10)
    # chest control panel
    rrect(415, 592, 118, 84, 18, -10, INK)
    rrect(415, 592, 106, 72, 15, -10, PANEL)
    for i, col in enumerate([RED, YELLOW, TEAL]):
        circle(383 + i * 34, 577, 12, col)
    rrect(415, 614, 74, 16, 7, -10, ATMO)
    # suit stripes + belt
    arc(405, 615, 148, 162, 25, 155, 20, ORANGE, 1.0, -10)
    circle(405, 748, 17, INK)
    circle(405, 748, 13, YELLOW)

    # left arm reaching for the escaping egg
    stroke([(300, 575), (225, 600), (185, 625)], 66, INK)
    stroke([(300, 575), (225, 600), (185, 625)], 54, WHITE)
    circle(178, 630, 36, INK)
    circle(178, 630, 30, ORANGE)
    for i in range(3):
        circle(158 + i * 20, 608, 10, CREAM)

    # ---- head --------------------------------------------------------
    hx, hy = 400, 365
    # back half of the noodle orbit ring (front half drawn after the head)
    ring_back = []
    for i in range(41):
        t = math.pi + math.pi * i / 40
        ring_back.append((hx + 262 * math.cos(t), hy - 18 + 128 * math.sin(t)))
    ring_back = rot_pts(hx, hy - 18, [(x - hx, y - (hy - 18)) for x, y in ring_back], -13)
    stroke(ring_back, 13, NOODLE_D, 0.95)
    stroke(ring_back, 8, NOODLE, 0.95)
    # ears (one flopped, noodle on it later)
    polygon([(hx - 128, hy - 70), (hx - 168, hy - 205), (hx - 38, hy - 128)], INK)
    polygon([(hx - 120, hy - 80), (hx - 152, hy - 188), (hx - 48, hy - 122)], ORANGE)
    polygon([(hx - 112, hy - 96), (hx - 132, hy - 162), (hx - 66, hy - 118)], PINK)
    polygon([(hx + 128, hy - 70), (hx + 185, hy - 175), (hx + 45, hy - 130)], INK)
    polygon([(hx + 120, hy - 80), (hx + 168, hy - 158), (hx + 52, hy - 122)], ORANGE)
    polygon([(hx + 112, hy - 94), (hx + 146, hy - 138), (hx + 68, hy - 116)], PINK)
    # skull + face blaze
    ellipse(hx, hy, 168, 150, INK)
    ellipse(hx, hy, 158, 140, ORANGE)
    ellipse(hx, hy + 62, 118, 88, CREAM)              # muzzle/cheeks
    rellipse(hx, hy - 62, 46, 82, 0, CREAM)           # forehead blaze
    ellipse(hx - 118, hy + 48, 34, 24, PINK, 0.75)    # blush
    ellipse(hx + 118, hy + 48, 34, 24, PINK, 0.75)
    # blissful closed eyes (^ ^) + brows
    arc(hx - 72, hy - 8, 34, 30, 195, 345, 13, INK)
    arc(hx + 72, hy - 8, 34, 30, 195, 345, 13, INK)
    arc(hx - 72, hy - 52, 30, 18, 205, 335, 9, ORANGE_D)
    arc(hx + 72, hy - 52, 30, 18, 205, 335, 9, ORANGE_D)
    # nose + slurping mouth
    rellipse(hx, hy + 48, 34, 24, 0, INK)
    ellipse(hx - 11, hy + 40, 11, 7, C('#5a6478'))
    ellipse(hx, hy + 102, 40, 34, INK)                # open mouth
    ellipse(hx, hy + 112, 30, 22, C('#8e2f3c'))
    rellipse(hx + 6, hy + 122, 20, 11, 8, PINK)       # tongue
    # helmet bubble over the head
    outline_ellipse(hx, hy - 12, 212, 205, 10, ATMO, 0, 0.95)
    arc(hx, hy - 12, 192, 185, 130, 205, 20, CLOUD, 0.5)
    arc(hx, hy - 12, 196, 189, 300, 340, 12, CLOUD, 0.35)
    # helmet collar ring
    arc(hx, hy + 128, 150, 62, 15, 165, 30, INK)
    arc(hx, hy + 128, 150, 62, 15, 165, 20, METAL)

    # front half of the noodle orbit ring, dipping below the chin
    ring_front = []
    for i in range(41):
        t = math.pi * i / 40
        ring_front.append((hx + 262 * math.cos(t), hy - 18 + 128 * math.sin(t)))
    ring_front = rot_pts(hx, hy - 18, [(x - hx, y - (hy - 18)) for x, y in ring_front], -13)
    stroke(ring_front, 13, NOODLE_D, 0.95)
    stroke(ring_front, 8, NOODLE, 0.95)
    narutomaki(hx - 252, hy + 42, 26, -15)
    droplet(hx + 252, hy - 78, 12)

    # ---- ramen cup + chopsticks + slurp ------------------------------
    cup_x, cup_y = 672, 712
    # right arm to chopsticks (behind cup rim, paw in front)
    stroke([(505, 580), (575, 600), (618, 612)], 66, INK)
    stroke([(505, 580), (575, 600), (618, 612)], 54, WHITE)
    # cup body (tilted trapezoid)
    cup = rot_pts(cup_x, cup_y, [(-118, -78), (118, -78), (82, 104), (-82, 104)], -7)
    polygon(cup, INK)
    cup_in = rot_pts(cup_x, cup_y, [(-108, -72), (108, -72), (74, 96), (-74, 96)], -7)
    polygon(cup_in, C('#fff7e6'))
    band = rot_pts(cup_x, cup_y, [(-100, -18), (100, -18), (88, 58), (-88, 58)], -7)
    polygon(band, RED)
    text(cup_x, cup_y + 18, "RAMEN", 6.4, WHITE)
    # broth surface + noodle mound
    rellipse(cup_x, cup_y - 78, 122, 36, -7, INK)
    rellipse(cup_x, cup_y - 78, 112, 30, -7, BROTH)
    for (ox, oy, rx) in [(-52, -88, 46), (8, -96, 54), (58, -86, 42), (-8, -80, 60)]:
        rellipse(cup_x + ox, cup_y + oy, rx, 20, -7, NOODLE)
        arc(cup_x + ox, cup_y + oy, rx - 8, 13, 180, 360, 6, NOODLE_D, 1.0, -7)
    egg(cup_x + 62, cup_y - 92, 18)
    narutomaki(cup_x - 66, cup_y - 90, 24, 10)
    # chopsticks from paw across the cup, tips pinching noodles up high
    stroke([(600, 592), (772, 556)], 16, INK)
    stroke([(600, 592), (772, 556)], 10, C('#b06a2c'))
    stroke([(612, 630), (758, 598)], 16, INK)
    stroke([(612, 630), (758, 598)], 10, C('#b06a2c'))
    # noodle bundle dangling from the chopstick tips into the cup
    for ox in (-16, 0, 16):
        pts = bez((752 + ox, 572), (732 + ox, 625), (762 + ox, 655), (744 + ox, 638))
        stroke(pts, 11, NOODLE_D)
        stroke(pts, 7, NOODLE)
    # paw gripping chopsticks
    circle(618, 612, 38, INK)
    circle(618, 612, 32, ORANGE)
    for i in range(3):
        circle(600 + i * 20, 588, 10, CREAM)
    # the great slurp: wavy noodle strands cup -> mouth
    mouth = (hx + 8, hy + 100)
    # three separated wavy strands, each looping in zero-g on its way up
    strand_specs = [
        ((cup_x - 55, cup_y - 108), (520, 545), (655, 445), mouth, 13),
        ((cup_x - 18, cup_y - 115), (575, 500), (600, 405), (mouth[0] - 14, mouth[1] - 6), 11),
        ((cup_x + 22, cup_y - 110), (640, 530), (560, 420), (mouth[0] + 16, mouth[1] + 4), 11),
    ]
    for p0, p1, p2, p3, wdt in strand_specs:
        pts = bez(p0, p1, p2, p3)
        stroke(pts, wdt + 6, NOODLE_D)
        stroke(pts, wdt, NOODLE)
    # loose strands escaping upward from the cup
    for (sx, ex) in [(600, 545), (735, 800)]:
        pts = bez((sx, cup_y - 100), (sx - 30, 500), (ex, 470), (ex + 20, 395))
        stroke(pts, 12, NOODLE_D)
        stroke(pts, 7, NOODLE)
    droplet(560, 455, 12)
    droplet(770, 520, 14)
    droplet(505, 560, 10)
    narutomaki(812, 430, 27, 25)
    sparkle(150, 830, 22, YELLOW)
    sparkle(905, 905, 18, CLOUD)
    sparkle(520, 150, 16, YELLOW)
    # revision: a small trail of droplets escaping past the cup rim
    droplet(838, 612, 10)
    droplet(872, 668, 8)
    sparkle(812, 712, 13, YELLOW)

    # floor shadow-less: drifting crumbs
    for (cx, cy, r) in [(300, 950, 9), (700, 945, 11), (470, 965, 7)]:
        droplet(cx, cy, r)


def write_png(path):
    raw = bytearray()
    # box-downsample SSxSS -> final pixels, filter byte 0 per row
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(bytes(raw), 9))
    png += chunk(b'IEND', b'')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else '/output/entry.png'
    draw()
    size = write_png(out)
    print(f'wrote {out}: {W}x{H}, {size} bytes')


if __name__ == '__main__':
    main()
