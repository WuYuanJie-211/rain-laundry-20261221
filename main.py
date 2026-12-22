#!/usr/bin/env python3
"""The cloud was holding it in, watching the last peg (r3 big redraw).

Pure-stdlib flat-vector renderer: draws the scene on a 2x supersampled
canvas with scanline primitives, downsamples, and writes a PNG with a
hand-rolled encoder (zlib + struct). Deterministic: no randomness,
no clock, no network.
"""
import math
import os
import struct
import zlib

OUT = "/output/entry.png"
W = 1024
H = 1024
SS = 2
CW = W * SS
CH = H * SS

SKY = (63, 169, 229)
GRASS = (87, 185, 74)
GRASS_D = (62, 154, 58)
GRASS_DD = (46, 122, 44)
SUN = (255, 210, 31)
CLOUD = (62, 76, 116)
CLOUD_B = (93, 110, 160)
CLOUD_O = (28, 37, 66)
OUTLINE = (34, 34, 44)
WHITE = (255, 255, 255)
RAIN = (53, 194, 245)
RAIN_HI = (214, 244, 255)
RAIN_O = (18, 115, 168)
SKIN = (244, 181, 140)
CHEEK = (233, 140, 122)
HAIR = (74, 44, 26)
MOUTH = (122, 32, 48)
TONGUE = (240, 120, 140)
TEAL = (31, 138, 138)
TEAL_D = (22, 105, 105)
FENCE = (214, 154, 92)
FENCE_GAP = (168, 106, 51)
POST = (92, 58, 30)
PEG = (224, 163, 64)
BLUE = (46, 111, 217)
RED = (232, 69, 47)
PINK = (242, 108, 167)
YELLOW = (255, 210, 63)
ORANGE = (245, 138, 46)
GREEN = (63, 179, 107)
WET = (140, 185, 230)
BASKET = (201, 138, 75)
WEAVE = (142, 90, 40)
PUDDLE = (143, 216, 250)
TERRA = (196, 96, 58)
SOIL = (96, 62, 38)

fb = bytearray(CW * CH * 3)


def S(v):
    return v * SS


def fill_rect(x0, y0, x1, y1, col):
    x0 = max(0, int(S(x0))); y0 = max(0, int(S(y0)))
    x1 = min(CW, int(S(x1))); y1 = min(CH, int(S(y1)))
    if x1 <= x0 or y1 <= y0:
        return
    r, g, b = col
    row = bytes((r, g, b)) * (x1 - x0)
    for y in range(y0, y1):
        i = (y * CW + x0) * 3
        fb[i:i + len(row)] = row


def fill_ellipse(cx, cy, rx, ry, col):
    cx = S(cx); cy = S(cy); rx = S(rx); ry = S(ry)
    y0 = max(0, int(cy - ry)); y1 = min(CH, int(cy + ry) + 1)
    r, g, b = col
    for y in range(y0, y1):
        dy = (y + 0.5 - cy) / ry
        if dy <= -1.0 or dy >= 1.0:
            continue
        half = rx * (1.0 - dy * dy) ** 0.5
        x0 = max(0, int(cx - half)); x1 = min(CW, int(cx + half) + 1)
        row = bytes((r, g, b)) * (x1 - x0)
        i = (y * CW + x0) * 3
        fb[i:i + len(row)] = row


def fill_circle(cx, cy, rad, col):
    fill_ellipse(cx, cy, rad, rad, col)


def fill_poly(pts, col):
    pts = [(S(x), S(y)) for x, y in pts]
    ys = [p[1] for p in pts]
    y0 = max(0, int(min(ys))); y1 = min(CH, int(max(ys)) + 1)
    r, g, b = col
    n = len(pts)
    for y in range(y0, y1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            x0 = max(0, int(xs[k])); x1 = min(CW, int(xs[k + 1]) + 1)
            row = bytes((r, g, b)) * (x1 - x0)
            i = (y * CW + x0) * 3
            fb[i:i + len(row)] = row


def thick_line(x1, y1, x2, y2, width, col):
    dist = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    steps = max(1, int(dist * 2))
    for i in range(steps + 1):
        t = i / steps
        fill_circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2.0, col)


def polyline(pts, width, col):
    for i in range(len(pts) - 1):
        thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width, col)


def arc(cx, cy, r, a0, a1, width, col, ry=None):
    if ry is None:
        ry = r
    steps = max(8, int(abs(a1 - a0) * r / 4))
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + r * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, col)


def ocircle(cx, cy, r, fill, outline=OUTLINE, ow=5):
    fill_circle(cx, cy, r + ow, outline)
    fill_circle(cx, cy, r, fill)


def oellipse(cx, cy, rx, ry, fill, outline=OUTLINE, ow=5):
    fill_ellipse(cx, cy, rx + ow, ry + ow, outline)
    fill_ellipse(cx, cy, rx, ry, fill)


def opoly(pts, fill, outline=OUTLINE, ow=5):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        d = (dx * dx + dy * dy) ** 0.5 or 1.0
        big.append((x + dx / d * ow, y + dy / d * ow))
    fill_poly(big, outline)
    fill_poly(pts, fill)


def oline(x1, y1, x2, y2, w, fill, outline=OUTLINE, ow=5):
    thick_line(x1, y1, x2, y2, w + 2 * ow, outline)
    thick_line(x1, y1, x2, y2, w, fill)


def teardrop_pts(cx, cy, w, h):
    """Teardrop: tip at (cx, cy-h/2), round belly near bottom."""
    r = w / 2.0
    tip_y = cy - h / 2.0
    by = cy + h / 2.0 - r  # belly centre
    pts = []
    for i in range(13):
        t = i / 12
        bx = (1 - t) ** 2 * cx + 2 * (1 - t) * t * (cx - r * 0.85) + t * t * (cx - r)
        yy = (1 - t) ** 2 * tip_y + 2 * (1 - t) * t * (tip_y + h * 0.42) + t * t * by
        pts.append((bx, yy))
    for i in range(1, 25):
        a = math.radians(180 - 180 * i / 24)
        pts.append((cx + r * math.cos(a), by + r * math.sin(a)))
    for i in range(1, 13):
        t = i / 12
        bx = (1 - t) ** 2 * (cx + r) + 2 * (1 - t) * t * (cx + r * 0.85) + t * t * cx
        yy = (1 - t) ** 2 * by + 2 * (1 - t) * t * (tip_y + h * 0.42) + t * t * tip_y
        pts.append((bx, yy))
    return pts


def drop(cx, cy, w, h, halo=False):
    if halo:
        fill_poly(teardrop_pts(cx, cy, w + 18, h + 18), WHITE)
    opoly(teardrop_pts(cx, cy, w + 12, h + 12), RAIN_O, RAIN_O, 2)
    fill_poly(teardrop_pts(cx, cy, w, h), RAIN)
    fill_ellipse(cx - w * 0.18, cy + h * 0.16, w * 0.13, h * 0.16, RAIN_HI)


def star_pts(cx, cy, r_out, r_in, spikes=6, rot=-90):
    pts = []
    for i in range(spikes * 2):
        a = math.radians(rot + i * 180.0 / spikes)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def splash(cx, cy, s=1.0):
    # white 6-spike starburst with a thin dark rim so it reads on colour
    fill_poly(star_pts(cx, cy, 30 * s + 4, 12 * s + 3), OUTLINE)
    fill_poly(star_pts(cx, cy, 30 * s, 12 * s), WHITE)
    fill_circle(cx, cy, 7 * s, WHITE)


def rope_y(x):
    # quadratic (52,468) ctrl (512,610) (972,468)
    t = (x - 52) / 920.0
    return (1 - t) ** 2 * 468 + 2 * (1 - t) * t * 610 + t * t * 468


def peg(cx, cy):
    opoly([(cx - 9, cy - 17), (cx + 9, cy - 17), (cx + 9, cy + 17), (cx - 9, cy + 17)], PEG, OUTLINE, 4)
    thick_line(cx, cy - 14, cx, cy + 6, 4, OUTLINE)


def tuft(cx, cy, s=1.0):
    for dx, lean in ((-10, -14), (0, 0), (10, 14)):
        thick_line(cx + dx * s, cy, cx + (dx + lean) * s, cy - 26 * s, 6 * s, GRASS_DD)


def daisy(cx, cy, s=1.0):
    for i in range(6):
        a = math.radians(i * 60)
        fill_circle(cx + 11 * s * math.cos(a), cy + 11 * s * math.sin(a), 8 * s, WHITE)
    fill_circle(cx, cy, 7 * s, SUN)


def draw_scene():
    # ---- sky & grass ----
    fill_rect(0, 0, W, 665, SKY)
    fill_rect(0, 665, W, H, GRASS)
    fill_rect(0, 665, W, 700, GRASS_D)

    # ---- smug sun top-left ----
    for i in range(8):
        a = math.radians(i * 45 + 12)
        thick_line(120 + 78 * math.cos(a), 118 + 78 * math.sin(a),
                   120 + 112 * math.cos(a), 118 + 112 * math.sin(a), 13, OUTLINE)
        thick_line(120 + 78 * math.cos(a), 118 + 78 * math.sin(a),
                   120 + 112 * math.cos(a), 118 + 112 * math.sin(a), 8, SUN)
    ocircle(120, 118, 62, SUN, OUTLINE, 6)
    arc(98, 108, 13, 200, 340, 7, OUTLINE, ry=9)   # smug closed eyes
    arc(144, 108, 13, 200, 340, 7, OUTLINE, ry=9)
    arc(121, 126, 22, 25, 155, 7, OUTLINE, ry=15)  # smirk
    fill_ellipse(84, 130, 10, 7, CHEEK)
    fill_ellipse(158, 130, 10, 7, CHEEK)

    # ---- small white puff cloud ----
    for grow, col in ((6, OUTLINE), (0, WHITE)):
        for cx, cy, r in ((200, 324, 34), (245, 308, 44), (292, 324, 34), (245, 330, 40)):
            fill_circle(cx, cy, r + grow, col)

    # ---- main straining cloud ----
    lobes = [(395, 215, 95), (490, 140, 110), (600, 120, 120), (712, 145, 108),
             (800, 215, 95), (345, 290, 80), (855, 290, 80), (470, 300, 92),
             (600, 315, 98), (730, 300, 92)]
    for grow, col in ((7, CLOUD_O), (0, CLOUD)):
        fill_rect(330 - grow, 200 - grow, 870 + grow, 360 + grow, col)
        for cx, cy, r in lobes:
            fill_circle(cx, cy, r + grow, col)
    for cx, cy, r in ((430, 352, 58), (545, 366, 62), (660, 366, 62), (775, 352, 58)):
        fill_circle(cx, cy, r + 7, CLOUD_O)
    for cx, cy, r in ((430, 352, 58), (545, 366, 62), (660, 366, 62), (775, 352, 58)):
        fill_circle(cx, cy, r, CLOUD)
    fill_rect(358, 288, 842, 358, CLOUD)
    # face: rolled-down eyes, V brows, puffed cheeks, wavy squeeze mouth
    for ex in (560, 670):
        ocircle(ex, 250, 42, WHITE, CLOUD_O, 6)
        fill_circle(ex - 12, 268, 20, CLOUD_O)
        fill_circle(ex - 18, 261, 6, WHITE)
    thick_line(512, 192, 592, 220, 18, CLOUD_O)
    thick_line(718, 192, 638, 220, 18, CLOUD_O)
    fill_ellipse(492, 302, 27, 21, CHEEK)
    fill_ellipse(740, 302, 27, 21, CHEEK)
    polyline([(566, 322), (588, 310), (610, 322), (632, 310), (654, 322), (672, 312)], 11, CLOUD_O)

    # ---- fence ----
    fill_rect(0, 585, W, 668, FENCE_GAP)
    fill_rect(0, 600, W, 616, FENCE)
    fill_rect(0, 640, W, 656, FENCE)
    x = -10
    while x < W + 40:
        opoly([(x, 668), (x, 592), (x + 18, 574), (x + 36, 592), (x + 36, 668)], FENCE, OUTLINE, 4)
        x += 56
    for bx, by in ((48, 668), (976, 668)):
        ocircle(bx, by, 54, GRASS_D, OUTLINE, 5)
        fill_circle(bx - 18, by - 12, 28, GRASS)
        for dx, dy, col in ((-22, -18, PINK), (4, -28, SUN), (24, -10, RED), (-4, 2, WHITE)):
            fill_circle(bx + dx, by + dy, 8, col)

    # ---- grass dressing (no puddles yet: rain has only just started) ----
    for cx, cy, s in ((90, 730, 1.0), (300, 800, 0.9), (150, 920, 1.1),
                      (700, 760, 0.9), (950, 740, 1.0), (420, 960, 1.0)):
        tuft(cx, cy, s)
    for cx, cy in ((210, 770), (880, 820), (60, 860), (480, 730)):
        daisy(cx, cy)
    # no splash marks on the grass: nothing has landed there yet

    # ---- posts + sagging rope ----
    for px in (52, 972):
        opoly([(px - 12, 452), (px + 12, 452), (px + 12, 700), (px - 12, 700)], POST, OUTLINE, 5)
        fill_circle(px, 452, 13, POST)
    rope = [(52 + 920 * i / 40, rope_y(52 + 920 * i / 40)) for i in range(41)]
    polyline(rope, 10, OUTLINE)

    # ---- garments ----
    def pegs(cx, hw):
        for dx in (-hw + 14, hw - 14):
            peg(cx + dx, rope_y(cx + dx) + 4)

    # 1 white striped tee with wet blotches
    cx, top, hw, hh = 165, rope_y(165) - 6, 80, 195
    opoly([(cx - hw, top + 34), (cx - hw - 26, top + 78), (cx - hw + 8, top + 96),
           (cx - hw + 8, top + hh), (cx + hw - 8, top + hh), (cx + hw - 8, top + 96),
           (cx + hw + 26, top + 78), (cx + hw, top + 34), (cx + 30, top), (cx - 30, top)], WHITE, OUTLINE, 5)
    arc(cx, top + 4, 30, 20, 160, 6, OUTLINE, ry=12)
    for i, sy in enumerate((top + 58, top + 84, top + 110)):
        fill_rect(cx - hw + 10, sy, cx + hw - 10, sy + 12, BLUE)
    pegs(cx, hw)

    # 2 red polka dress
    cx, top, hw, hh = 315, rope_y(315) - 6, 75, 220
    opoly([(cx - 34, top), (cx + 34, top), (cx + 48, top + 70), (cx + hw, top + hh),
           (cx - hw, top + hh), (cx - 48, top + 70)], RED, OUTLINE, 5)
    fill_rect(cx - 42, top + 66, cx + 42, top + 80, WHITE)
    for dx, dy in ((-40, 110), (0, 100), (42, 115), (-22, 150), (25, 155), (-48, 190), (8, 195), (50, 185)):
        fill_circle(cx + dx, top + dy, 12, WHITE)
    pegs(cx, 40)

    # 3 yellow striped shorts
    cx, top, hw, hh = 460, rope_y(460) - 6, 75, 150
    opoly([(cx - hw, top), (cx + hw, top), (cx + hw, top + hh), (cx + 16, top + hh),
           (cx, top + hh - 34), (cx - 16, top + hh), (cx - hw, top + hh)], YELLOW, OUTLINE, 5)
    fill_rect(cx - hw + 4, top + 4, cx + hw - 4, top + 22, ORANGE)
    for sy in (top + 48, top + 82, top + 116):
        fill_rect(cx - hw + 4, sy, cx + hw - 4, sy + 13, ORANGE)
    pegs(cx, hw)

    # 4 blue trousers
    cx, top, hw, hh = 610, rope_y(610) - 6, 77, 200
    opoly([(cx - hw, top), (cx + hw, top), (cx + hw - 6, top + hh), (cx + 14, top + hh),
           (cx, top + 84), (cx - 14, top + hh), (cx - hw + 6, top + hh)], BLUE, OUTLINE, 5)
    fill_rect(cx - hw + 4, top + 4, cx + hw - 4, top + 26, (34, 84, 170))
    thick_line(cx, top + 30, cx, top + 82, 6, WHITE)
    for dx in (-40, 40):
        fill_rect(cx + dx - 12, top + 30, cx + dx + 12, top + 48, (34, 84, 170))
    pegs(cx, hw)

    # 5 pink striped towel
    cx, top, hw, hh = 760, rope_y(760) - 6, 75, 230
    opoly([(cx - hw, top), (cx + hw, top), (cx + hw, top + hh), (cx - hw, top + hh)], PINK, OUTLINE, 5)
    sx = cx - hw + 8
    while sx < cx + hw - 12:
        fill_rect(sx, top + 6, sx + 22, top + hh - 6, WHITE)
        sx += 44
    fill_rect(cx - hw + 4, top + hh - 26, cx + hw - 4, top + hh - 12, WHITE)
    pegs(cx, hw)

    # 6 green sock pair
    cx, top = 890, rope_y(890) - 6
    for dx in (-28, 28):
        opoly([(cx + dx - 22, top), (cx + dx + 22, top), (cx + dx + 22, top + 92),
               (cx + dx + 44, top + 118), (cx + dx + 40, top + 145), (cx + dx - 22, top + 145)], GREEN, OUTLINE, 5)
        fill_rect(cx + dx - 20, top + 4, cx + dx + 20, top + 24, YELLOW)
        fill_ellipse(cx + dx + 30, top + 128, 13, 15, YELLOW)
    pegs(cx, 52)

    # the first landed hit: ONE tiny starburst on the white tee, directly
    # under the hero drop. Nothing else is wet or marked yet.
    splash(180, 524, 0.55)

    # ---- owner: arms, torso, head ----
    def limb(pts, widths):
        # one continuous tapered arm: full outline pass first, then fill,
        # so elbows have no seam lines or separate oval segments
        for i in range(len(pts) - 1):
            thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                       widths[i] + 12, OUTLINE)
        for i, p in enumerate(pts):
            w = widths[min(i, len(widths) - 1)]
            fill_circle(p[0], p[1], w / 2 + 6, OUTLINE)
        for i in range(len(pts) - 1):
            thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                       widths[i], SKIN)
        for i, p in enumerate(pts):
            w = widths[min(i, len(widths) - 1)]
            fill_circle(p[0], p[1], w / 2, SKIN)

    # viewer-left arm: mid-pinning the white tee when the rain hits
    limb([(402, 905), (302, 712), (262, 558)], [46, 38])
    # viewer-right arm: thrown up open in shock
    limb([(622, 905), (700, 740), (656, 622)], [46, 38])
    # torso (drawn over the arm roots)
    opoly([(368, 872), (656, 872), (664, 1024), (360, 1024)], TEAL, OUTLINE, 6)
    fill_rect(470, 870, 554, 898, TEAL_D)
    fill_rect(486, 852, 538, 890, SKIN)
    # solid teal sleeves overlapping torso edge and upper arm (cuff seam only)
    oline(410, 895, 348, 798, 60, TEAL, OUTLINE, 6)
    oline(614, 895, 676, 800, 60, TEAL, OUTLINE, 6)
    # pinning hand: tan clothespin held up at the line by the white tee
    opoly([(248, 480), (268, 478), (266, 524), (250, 526)], PEG, OUTLINE, 4)
    thick_line(258, 484, 258, 512, 4, OUTLINE)
    ocircle(254, 544, 20, SKIN, OUTLINE, 5)
    for fx, fy in ((270, 516), (272, 528), (270, 540)):
        ocircle(fx, fy, 7, SKIN, OUTLINE, 4)
    ocircle(237, 528, 8, SKIN, OUTLINE, 4)
    # thrown-up open hand: mitten palm with finger bumps
    ocircle(652, 600, 21, SKIN, OUTLINE, 5)
    for fx, fy in ((636, 576), (647, 570), (658, 570), (668, 577)):
        ocircle(fx, fy, 7.5, SKIN, OUTLINE, 4)
    ocircle(674, 592, 8, SKIN, OUTLINE, 4)
    # head
    ocircle(512, 805, 100, SKIN, OUTLINE, 6)
    hair = []
    for i in range(25):
        a = math.radians(180 + i * 7.5)
        hair.append((512 + 102 * math.cos(a), 805 + 102 * math.sin(a)))
    hair += [(512 + 62, 805 - 62), (512 + 20, 805 - 78), (512 - 30, 805 - 76), (512 - 66, 805 - 58)]
    fill_poly(hair, HAIR)
    for ex in (468, 556):
        oellipse(ex, 792, 24, 28, WHITE, OUTLINE, 5)
        fill_circle(ex, 774, 12, OUTLINE)
        fill_circle(ex - 4, 769, 4, WHITE)
    arc(468, 748, 26, 210, 330, 9, OUTLINE, ry=12)
    arc(556, 748, 26, 210, 330, 9, OUTLINE, ry=12)
    thick_line(512, 800, 505, 818, 6, OUTLINE)
    fill_ellipse(438, 828, 17, 12, CHEEK)
    fill_ellipse(586, 828, 17, 12, CHEEK)
    oellipse(512, 858, 33, 37, MOUTH, OUTLINE, 5)
    fill_ellipse(512, 878, 21, 13, TONGUE)

    # ---- laundry basket bottom-left ----
    opoly([(118, 858), (312, 858), (292, 980), (138, 980)], BASKET, OUTLINE, 6)
    for wy in (888, 916, 944):
        thick_line(126, wy, 304, wy, 7, WEAVE)
    for wx in (168, 215, 262):
        thick_line(wx, 862, wx - 6, 976, 6, WEAVE)
    oellipse(215, 852, 108, 26, BASKET, OUTLINE, 6)
    fill_ellipse(215, 848, 88, 17, WEAVE)
    oellipse(168, 840, 38, 20, WHITE, OUTLINE, 5)
    oellipse(234, 836, 34, 19, BLUE, OUTLINE, 5)
    oellipse(276, 844, 28, 16, RED, OUTLINE, 5)
    thick_line(120, 872, 104, 896, 8, OUTLINE)
    thick_line(310, 872, 326, 896, 8, OUTLINE)

    # ---- first drops only (front layer): the exact second rain starts ----
    # Three drops total, staggered unevenly so the hero reads as THE drop:
    # one big hero isolated over the white tee with clear sky below it,
    # one small just leaving the cloud right-of-centre, one small lower
    # at the far right. No row, no curtain.
    drop(180, 412, 72, 104, halo=True)   # hero drop above the white tee
    drop(655, 452, 30, 44)               # small, high, just clear of the cloud
    drop(908, 468, 30, 44)               # small, mid-height, far right


def draw_scene_r3():
    # Zoomed-in gag: giant smug cloud (top ~45%) side-eyeing the last peg,
    # ONE hero drop falling onto the hand pinning the final garment,
    # shocked owner big in the bottom-right corner, sun top-left.
    def line_y(x):
        return 540 + 85 * (x - 20) / 980.0

    def peg_big(cx, cy):
        opoly([(cx - 12, cy - 23), (cx + 12, cy - 23), (cx + 12, cy + 23),
               (cx - 12, cy + 23)], PEG, OUTLINE, 4)
        thick_line(cx, cy - 19, cx, cy + 8, 5, OUTLINE)
        fill_circle(cx, cy + 15, 5, OUTLINE)

    def limb(pts, widths):
        for i in range(len(pts) - 1):
            thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                       widths[i] + 13, OUTLINE)
        for i, p in enumerate(pts):
            fill_circle(p[0], p[1], widths[min(i, len(widths) - 1)] / 2 + 6.5, OUTLINE)
        for i in range(len(pts) - 1):
            thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                       widths[i], SKIN)
        for i, p in enumerate(pts):
            fill_circle(p[0], p[1], widths[min(i, len(widths) - 1)] / 2, SKIN)

    # ---- sky: sunny left, dark grey-blue under the cloud (right) ----
    fill_rect(0, 0, W, 905, SKY)
    fill_poly([(330, 0), (W, 0), (W, 905), (560, 905), (430, 430), (330, 180)],
              (96, 124, 168))
    fill_poly([(430, 430), (560, 905), (700, 905), (560, 430)], (112, 142, 182))

    # ---- smiling sun, top-left ----
    for i in range(8):
        a = math.radians(i * 45 + 10)
        thick_line(118 + 80 * math.cos(a), 118 + 80 * math.sin(a),
                   118 + 116 * math.cos(a), 118 + 116 * math.sin(a), 14, OUTLINE)
        thick_line(118 + 80 * math.cos(a), 118 + 80 * math.sin(a),
                   118 + 116 * math.cos(a), 118 + 116 * math.sin(a), 9, SUN)
    ocircle(118, 118, 64, SUN, OUTLINE, 6)
    arc(96, 108, 13, 200, 340, 7, OUTLINE, ry=9)
    arc(142, 108, 13, 200, 340, 7, OUTLINE, ry=9)
    arc(119, 124, 24, 25, 155, 7, OUTLINE, ry=16)
    fill_ellipse(82, 130, 10, 7, CHEEK)
    fill_ellipse(156, 130, 10, 7, CHEEK)
    # small white puff, sunny side only
    for grow, col in ((6, OUTLINE), (0, WHITE)):
        for cx, cy, r in ((150, 330, 36), (198, 312, 48), (248, 330, 36), (198, 336, 42)):
            fill_circle(cx, cy, r + grow, col)

    # ---- fence + grass: thin bottom band only ----
    fill_rect(0, 838, W, 905, FENCE_GAP)
    x = -10
    while x < W + 40:
        opoly([(x, 905), (x, 856), (x + 18, 838), (x + 36, 856), (x + 36, 905)],
              FENCE, OUTLINE, 4)
        x += 56
    fill_rect(0, 905, W, H, GRASS)
    fill_rect(0, 905, W, 928, GRASS_D)
    for cx, cy, s in ((330, 965, 1.0), (520, 985, 0.9), (650, 950, 0.9)):
        tuft(cx, cy, s)
    for cx, cy in ((420, 950), (600, 990)):
        daisy(cx, cy)

    # ---- GIANT smug storm cloud, swollen bottom, main bulge over peg ----
    lobes = [(425, 35, 100), (370, 190, 105), (500, 105, 125), (650, 85, 135),
             (800, 100, 130), (930, 160, 120), (1010, 260, 105), (320, 300, 85)]
    bulges = [(380, 340, 68), (515, 358, 78), (640, 365, 82),
              (745, 355, 82), (870, 355, 80), (975, 335, 72)]
    for grow, col in ((8, CLOUD_O), (0, CLOUD)):
        fill_rect(405 - grow, -30 - grow, 1040 + grow, 345 + grow, col)
        for cx, cy, r in lobes + bulges:
            fill_circle(cx, cy, r + grow, col)
    fill_rect(330, 250, 1024, 350, CLOUD)
    # lobe highlights
    for cx, cy, r in ((500, 105, 92), (800, 100, 95), (370, 190, 74)):
        arc(cx, cy, r, 195, 300, 13, CLOUD_B)
    # water pooling in the main bulge, directly above the last peg
    fill_ellipse(745, 410, 44, 17, (82, 128, 186))
    arc(745, 402, 46, 35, 145, 6, RAIN, ry=22)
    for sx in (688, 802):  # strain creases either side of the bulge
        arc(sx, 368, 26, 60, 150, 6, CLOUD_O, ry=34)
    # face: huge side-eye down at the peg, sly smirk, cheeks. No angry brows.
    for ex in (548, 702):
        oellipse(ex, 195, 56, 64, WHITE, CLOUD_O, 7)
        fill_circle(ex + 20, 226, 27, CLOUD_O)      # pupils down-right, at peg
        fill_circle(ex + 12, 217, 8, WHITE)
        arc(ex, 178, 58, 195, 345, 10, CLOUD_O, ry=62)  # smug half-lids
    arc(548, 112, 46, 205, 320, 11, CLOUD_O, ry=20)    # one brow slyly raised
    arc(702, 126, 46, 220, 335, 11, CLOUD_O, ry=20)
    fill_ellipse(452, 292, 34, 24, CHEEK)
    fill_ellipse(812, 292, 34, 24, CHEEK)
    # sly smirk: long curve hooking up at the right end
    pts = []
    for i in range(21):
        t = i / 20
        pts.append((545 + 175 * t, 308 + 26 * math.sin(t * math.pi * 0.85) - 30 * t * t))
    polyline(pts, 12, CLOUD_O)
    thick_line(720, 284, 736, 264, 12, CLOUD_O)

    # ---- diagonal laundry line + posts ----
    for px in (38, 988):
        opoly([(px - 13, line_y(px) - 26), (px + 13, line_y(px) - 26),
               (px + 13, 905), (px - 13, 905)], POST, OUTLINE, 5)
        fill_circle(px, line_y(px) - 26, 14, POST)
    polyline([(20 + 980 * i / 40, line_y(20 + 980 * i / 40)) for i in range(41)],
             10, OUTLINE)

    def pegs(cx, hw):
        for dx in (-hw + 16, hw - 16):
            peg_big(cx + dx, line_y(cx + dx) + 6)

    # 1 striped shirt
    cx, hw, hh = 158, 80, 205
    top = line_y(cx) - 4
    opoly([(cx - hw, top + 36), (cx - hw - 28, top + 84), (cx - hw + 10, top + 104),
           (cx - hw + 10, top + hh), (cx + hw - 10, top + hh), (cx + hw - 10, top + 104),
           (cx + hw + 28, top + 84), (cx + hw, top + 36), (cx + 32, top), (cx - 32, top)],
          WHITE, OUTLINE, 6)
    arc(cx, top + 6, 32, 20, 160, 7, OUTLINE, ry=13)
    for sy in (top + 66, top + 96, top + 126, top + 156):
        fill_rect(cx - hw + 12, sy, cx + hw - 12, sy + 15, BLUE)
    pegs(cx, hw)

    # 2 polka dress
    cx, hw, hh = 332, 76, 232
    top = line_y(cx) - 4
    opoly([(cx - 36, top), (cx + 36, top), (cx + 50, top + 76), (cx + hw, top + hh),
           (cx - hw, top + hh), (cx - 50, top + 76)], RED, OUTLINE, 6)
    fill_rect(cx - 46, top + 72, cx + 46, top + 88, WHITE)
    for dx, dy in ((-42, 118), (2, 108), (44, 122), (-24, 158), (28, 164),
                   (-52, 198), (8, 204), (54, 194)):
        fill_circle(cx + dx, top + dy, 13, WHITE)
    pegs(cx, 42)

    # 3 trousers
    cx, hw, hh = 495, 72, 212
    top = line_y(cx) - 4
    opoly([(cx - hw, top), (cx + hw, top), (cx + hw - 6, top + hh), (cx + 15, top + hh),
           (cx, top + 88), (cx - 15, top + hh), (cx - hw + 6, top + hh)],
          BLUE, OUTLINE, 6)
    fill_rect(cx - hw + 5, top + 5, cx + hw - 5, top + 28, (34, 84, 170))
    thick_line(cx, top + 32, cx, top + 86, 7, WHITE)
    for dx in (-38, 38):
        fill_rect(cx + dx - 13, top + 32, cx + dx + 13, top + 52, (34, 84, 170))
        fill_rect(cx + dx - 30, top + hh - 26, cx + dx + 30, top + hh - 8, (34, 84, 170))
    pegs(cx, hw)

    # 4 striped towel
    cx, hw, hh = 632, 60, 198
    top = line_y(cx) - 4
    opoly([(cx - hw, top), (cx + hw, top), (cx + hw, top + hh), (cx - hw, top + hh)],
          PINK, OUTLINE, 6)
    sx = cx - hw + 8
    while sx < cx + hw - 14:
        fill_rect(sx, top + 7, sx + 24, top + hh - 7, WHITE)
        sx += 48
    fill_rect(cx - hw + 5, top + hh - 28, cx + hw - 5, top + hh - 13, WHITE)
    pegs(cx, hw)

    # 5 LAST garment: orange shirt, half-pegged and tilted, right side drooping
    def rot(pts, ox, oy, deg):
        a = math.radians(deg)
        return [(ox + (x - ox) * math.cos(a) - (y - oy) * math.sin(a),
                 oy + (x - ox) * math.sin(a) + (y - oy) * math.cos(a)) for x, y in pts]
    ox, oy = 712, line_y(712) + 2
    shirt = [(ox, oy + 30), (ox - 30, oy + 78), (ox + 8, oy + 98), (ox + 8, oy + 215),
             (ox + 148, oy + 215), (ox + 148, oy + 98), (ox + 186, oy + 78),
             (ox + 156, oy + 30), (ox + 112, oy), (ox + 44, oy)]
    opoly(rot(shirt, ox, oy, 13), ORANGE, OUTLINE, 6)
    collar = rot([(ox + 46, oy + 8), (ox + 78, oy + 26), (ox + 110, oy + 8)], ox, oy, 13)
    polyline(collar, 7, OUTLINE)
    for sy in (oy + 92, oy + 132, oy + 172):
        stripe = rot([(ox + 14, sy), (ox + 142, sy), (ox + 142, sy + 16),
                      (ox + 14, sy + 16)], ox, oy, 13)
        fill_poly(stripe, YELLOW)
    peg_big(ox + 6, oy + 2)  # the one peg already on

    # ---- owner: big head+shoulders bottom-right, pinning arm to last peg ----
    limb([(812, 962), (706, 786), (742, 632)], [50, 42])       # pinning arm
    limb([(962, 952), (1002, 824), (972, 716)], [50, 42])      # free arm thrown up
    opoly([(716, 1024), (728, 946), (818, 902), (958, 902), (1024, 948),
           (1024, 1024)], TEAL, OUTLINE, 6)
    fill_rect(838, 900, 916, 930, TEAL_D)
    fill_rect(852, 872, 902, 912, SKIN)
    oline(806, 952, 756, 852, 64, TEAL, OUTLINE, 6)            # sleeves
    oline(956, 948, 992, 856, 64, TEAL, OUTLINE, 6)
    # hand holding the FINAL peg, directly under the hero drop
    ocircle(745, 636, 25, SKIN, OUTLINE, 6)
    peg_big(745, 600)
    for fx, fy in ((764, 612), (767, 626), (764, 640)):
        ocircle(fx, fy, 8, SKIN, OUTLINE, 4)
    ocircle(724, 624, 9, SKIN, OUTLINE, 4)
    # thrown-up open hand
    ocircle(968, 700, 23, SKIN, OUTLINE, 6)
    for fx, fy in ((950, 674), (962, 667), (975, 667), (986, 675)):
        ocircle(fx, fy, 8.5, SKIN, OUTLINE, 4)
    ocircle(992, 692, 9, SKIN, OUTLINE, 4)
    # head: huge shocked face, eyes UP at the hero drop
    ocircle(875, 852, 122, SKIN, OUTLINE, 7)
    hair = []
    for i in range(25):
        a = math.radians(180 + i * 7.5)
        hair.append((875 + 124 * math.cos(a), 852 + 124 * math.sin(a)))
    hair += [(875 + 76, 852 - 76), (875 + 24, 852 - 96), (875 - 36, 852 - 94),
             (875 - 80, 852 - 70)]
    fill_poly(hair, HAIR)
    for ex in (826, 922):
        oellipse(ex, 838, 27, 33, WHITE, OUTLINE, 6)
        fill_circle(ex - 11, 820, 13, OUTLINE)   # pupils up-left, at the drop
        fill_circle(ex - 15, 815, 4.5, WHITE)
    arc(826, 788, 30, 205, 335, 10, OUTLINE, ry=14)  # brows shot up
    arc(922, 788, 30, 205, 335, 10, OUTLINE, ry=14)
    thick_line(875, 846, 867, 866, 7, OUTLINE)
    fill_ellipse(790, 884, 19, 13, CHEEK)
    fill_ellipse(960, 884, 19, 13, CHEEK)
    oellipse(875, 922, 36, 42, MOUTH, OUTLINE, 6)    # huge O mouth
    fill_ellipse(875, 944, 23, 15, TONGUE)

    # ---- laundry basket, bottom-left ----
    opoly([(92, 902), (292, 902), (272, 1006), (112, 1006)], BASKET, OUTLINE, 6)
    for wy in (930, 956, 982):
        thick_line(100, wy, 284, wy, 7, WEAVE)
    for wx in (142, 192, 242):
        thick_line(wx, 906, wx - 6, 1002, 6, WEAVE)
    oellipse(192, 896, 112, 27, BASKET, OUTLINE, 6)
    fill_ellipse(192, 892, 92, 18, WEAVE)
    oellipse(146, 884, 40, 21, WHITE, OUTLINE, 5)
    oellipse(214, 880, 36, 20, BLUE, OUTLINE, 5)
    oellipse(258, 888, 30, 17, RED, OUTLINE, 5)

    # ---- THE hero drop + satellites + sparkles (front layer) ----
    for sx, sy, s in ((648, 462, 0.8), (848, 478, 0.7), (652, 562, 0.6)):
        fill_poly(star_pts(sx, sy, 26 * s + 4, 10 * s + 3), OUTLINE)
        fill_poly(star_pts(sx, sy, 26 * s, 10 * s), YELLOW)
    arc(688, 492, 34, 140, 215, 7, WHITE, ry=48)   # motion swooshes
    arc(802, 492, 34, -35, 40, 7, WHITE, ry=48)
    drop(672, 500, 26, 40)
    drop(824, 528, 22, 34)
    drop(745, 508, 86, 124, halo=True)             # hero: bulge -> peg, mid-air


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += fb[i]; g += fb[i + 1]; b += fb[i + 2]
            n = SS * SS
            o = (y * W + x) * 3
            out[o] = r // n; out[o + 1] = g // n; out[o + 2] = b // n
    return out


def chunk(tag, data):
    body = tag + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


def main():
    draw_scene_r3()
    write_png(OUT, downsample())


if __name__ == "__main__":
    main()
