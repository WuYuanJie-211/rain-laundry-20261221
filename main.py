#!/usr/bin/env python3
"""Two Seconds Late - one raindrop over fresh laundry (v2).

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

SKY = (47, 138, 214)
GROUND = (109, 194, 75)
GSHADOW = (88, 170, 61)
SUN = (255, 217, 59)
CLOUD = (55, 68, 110)
NAVY = (19, 27, 51)
SHEET = (255, 255, 255)
CREASE = (214, 230, 242)
SHIRT = (224, 96, 74)
TOWEL = (247, 222, 138)
SHADOW = (36, 112, 184)
DROP = (47, 224, 255)
STREAK = (158, 239, 255)
SKIN = (242, 195, 155)
PEG = (235, 199, 126)

fb = bytearray(CW * CH * 3)


def S(v):
    return v * SS


def fill_rect(x0, y0, x1, y1, col):
    x0 = max(0, int(S(x0))); y0 = max(0, int(S(y0)))
    x1 = min(CW, int(S(x1))); y1 = min(CH, int(S(y1)))
    r, g, b = col
    row = bytes((r, g, b)) * (x1 - x0)
    for y in range(y0, y1):
        i = (y * CW + x0) * 3
        fb[i:i + len(row)] = row


def fill_ellipse(cx, cy, rx, ry, col, y_top=None, y_bot=None):
    cx = S(cx); cy = S(cy); rx = S(rx); ry = S(ry)
    y0 = max(0, int(cy - ry)); y1 = min(CH, int(cy + ry) + 1)
    if y_top is not None:
        y0 = max(y0, int(S(y_top)))
    if y_bot is not None:
        y1 = min(y1, int(S(y_bot)))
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


def rot(px, py, cx, cy, deg):
    a = math.radians(deg)
    dx, dy = px - cx, py - cy
    return (cx + dx * math.cos(a) - dy * math.sin(a),
            cy + dx * math.sin(a) + dy * math.cos(a))


def fill_rot_ellipse(cx, cy, rx, ry, col, pcx, pcy, deg, n=48):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        pts.append(rot(cx + rx * math.cos(t), cy + ry * math.sin(t), pcx, pcy, deg))
    fill_poly(pts, col)


def rline(x1, y1, x2, y2, w, col, pcx, pcy, deg):
    a = rot(x1, y1, pcx, pcy, deg); b = rot(x2, y2, pcx, pcy, deg)
    thick_line(a[0], a[1], b[0], b[1], w, col)


def rpoly(pts, col, pcx, pcy, deg):
    fill_poly([rot(x, y, pcx, pcy, deg) for x, y in pts], col)


def line_y(x):
    return 706.0 - (220.0 / 885.0) * (x - 70.0)


def draw_scene():
    # 1. sky + grass
    fill_rect(0, 0, W, 760, SKY)
    fill_rect(0, 760, W, H, GROUND)

    # 2. sun top-right
    for i in range(8):
        a = math.radians(i * 45 + 10)
        thick_line(918 + 72 * math.cos(a), 122 + 72 * math.sin(a),
                   918 + 98 * math.cos(a), 122 + 98 * math.sin(a), 10, SUN)
    fill_circle(918, 122, 56, SUN)

    # 3. storm cloud, group rotated -8 deg about (430,290)
    CPX, CPY, CD = 430, 290, -8
    lobes = [(200, 225, 105), (330, 155, 108), (415, 185, 95),
             (495, 145, 112), (640, 215, 98), (695, 290, 70), (730, 260, 60),
             (740, 340, 48)]
    scallops = [(160, 330, 58), (200, 362, 44), (365, 374, 46),
                (530, 374, 46), (665, 358, 42)]
    for grow, col in ((6, NAVY), (0, CLOUD)):
        rpoly([(140 - grow, 235 - grow), (750 + grow, 235 - grow),
               (750 + grow, 372 + grow), (140 - grow, 372 + grow)],
              col, CPX, CPY, CD)
        for cx, cy, r in lobes + scallops:
            rc = rot(cx, cy, CPX, CPY, CD)
            fill_circle(rc[0], rc[1], r + grow, col)

    # 4. cloud face (in cloud space)
    for ex, ey, px, py in ((372, 272, 364, 283), (468, 284, 460, 295)):
        ec = rot(ex, ey, CPX, CPY, CD)
        fill_ellipse(ec[0], ec[1], 39, 35, NAVY)
        fill_ellipse(ec[0], ec[1], 36, 32, SHEET)
        rc = rot(px, py, CPX, CPY, CD)
        fill_circle(rc[0], rc[1], 13, NAVY)
    rline(334, 222, 406, 242, 14, NAVY, CPX, CPY, CD)
    rline(438, 216, 512, 200, 14, NAVY, CPX, CPY, CD)
    smirk = [rot(x, y, CPX, CPY, CD) for x, y in ((372, 346), (440, 352), (502, 326))]
    polyline(smirk, 14, NAVY)

    # 5. posts + line
    fill_rect(62, 700, 76, 935, NAVY)
    fill_rect(948, 480, 962, 935, NAVY)
    thick_line(70, 706, 955, 486, 7, NAVY)

    # 6. back garments: towel, then coral shirt
    def garment(x0, x1, h, col):
        y0, y1 = line_y(x0), line_y(x1)
        fill_poly([(x0 - 5, y0 - 5), (x1 + 5, y1 - 5), (x1 + 5, y1 + h + 5),
                   (x0 - 5, y0 + h + 5)], NAVY)
        fill_poly([(x0, y0), (x1, y1), (x1, y1 + h), (x0, y0 + h)], col)
    garment(590, 700, 70, TOWEL)
    garment(795, 930, 135, SHIRT)
    for gx, gy in ((645, 563), (862, 509)):
        fill_rect(gx - 6, gy - 16, gx + 6, gy + 16, NAVY)
        fill_rect(gx - 4, gy - 14, gx + 4, gy + 14, PEG)

    # 7. white sheet
    sheet = [(140, 689), (415, 620), (415, 856), (140, 925)]
    fill_poly([(135, 684), (420, 615), (420, 861), (135, 930)], NAVY)
    fill_poly(sheet, SHEET)
    for cx in (175, 345):
        top = 689 - 69.0 / 275.0 * (cx - 140)
        thick_line(cx, top + 14, cx, top + 222, 5, CREASE)
    fill_rect(144, 673, 156, 705, NAVY)
    fill_rect(146, 675, 154, 703, PEG)

    # 8. drop shadow waiting on the sheet
    fill_ellipse(250, 696, 40, 12, SHADOW)

    # 9. the one drop: single smooth teardrop, no streaks, no waist pinch
    def teardrop(tip_y, rad, col):
        cx, cy = 248, 602
        a0 = math.radians(200)
        lx, ly = cx + rad * math.cos(a0), cy + rad * math.sin(a0)
        rx_, ry_ = cx - rad * math.cos(a0), ly
        pts = []
        for i in range(13):  # left bezier: tip -> arc start
            t = i / 12
            bx = (1 - t) ** 2 * cx + 2 * (1 - t) * t * (cx - rad * 0.82) + t * t * lx
            by = (1 - t) ** 2 * tip_y + 2 * (1 - t) * t * (tip_y + 46) + t * t * ly
            pts.append((bx, by))
        for i in range(1, 25):  # bottom arc, 200deg -> -20deg through 90deg
            a = math.radians(200 - 220 * i / 24)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        for i in range(1, 13):  # right bezier: arc end -> tip
            t = i / 12
            bx = (1 - t) ** 2 * rx_ + 2 * (1 - t) * t * (cx + rad * 0.82) + t * t * cx
            by = (1 - t) ** 2 * ry_ + 2 * (1 - t) * t * (tip_y + 46) + t * t * tip_y
            pts.append((bx, by))
        fill_poly(pts, col)
    teardrop(478, 47, NAVY)
    teardrop(486, 42, DROP)
    fill_ellipse(234, 616, 9, 15, SHEET)

    # 10. owner body to the bottom edge
    fill_rect(614, 786, 658, 874, NAVY)
    fill_rect(618, 790, 654, 870, SKIN)
    fill_poly([(578, 862), (742, 862), (766, 1024), (536, 1024)], NAVY)
    fill_ellipse(590, 892, 22, 22, NAVY)
    fill_ellipse(730, 892, 22, 22, NAVY)

    # 11. raised arm over the sheet
    thick_line(582, 856, 522, 752, 46, NAVY)
    thick_line(522, 752, 464, 656, 44, NAVY)
    thick_line(522, 752, 464, 656, 36, SKIN)
    fill_ellipse(444, 634, 37, 31, NAVY)
    fill_ellipse(444, 634, 34, 28, SKIN)

    # 12. oversized peg on the sheet's top-right corner
    def peg_rect(hw, hh, col):
        pts = [rot(427 + dx, 600 + dy, 427, 600, 35)
               for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
        fill_poly(pts, col)
    peg_rect(16, 42, NAVY)
    peg_rect(12, 38, PEG)
    a = rot(427, 578, 427, 600, 35); b = rot(427, 622, 427, 600, 35)
    thick_line(a[0], a[1], b[0], b[1], 5, NAVY)

    # 13. head, group rotated -14 deg about (640,745)
    HPX, HPY, HD = 640, 745, -14
    fill_circle(HPX, HPY, 73, NAVY)
    fill_circle(HPX, HPY, 68, SKIN)
    hair = []
    for i in range(21):
        t = math.radians(-165 + i * 6.5)
        hair.append((HPX + 68 * math.cos(t), HPY + 68 * math.sin(t)))
    hair += [(HPX + 34, HPY - 44), (HPX + 4, HPY - 56), (HPX - 26, HPY - 58)]
    rpoly(hair, NAVY, HPX, HPY, HD)
    for ex, ey, rx, px, py in ((614, 730, 24, 605, 722), (670, 722, 23, 661, 714)):
        ec = rot(ex, ey, HPX, HPY, HD)
        fill_ellipse(ec[0], ec[1], rx + 4, 28, NAVY)
        fill_ellipse(ec[0], ec[1], rx, 24, SHEET)
        rc = rot(px, py, HPX, HPY, HD)
        fill_circle(rc[0], rc[1], 9.5, NAVY)
    rline(602, 707, 634, 715, 10, NAVY, HPX, HPY, HD)
    rline(654, 711, 688, 703, 10, NAVY, HPX, HPY, HD)
    rpoly([(616, 782), (664, 782), (660, 797), (640, 793), (620, 797)],
          NAVY, HPX, HPY, HD)
    rpoly([(620, 784), (660, 784), (659, 789), (621, 789)], SHEET, HPX, HPY, HD)
    rline(633, 784, 633, 789, 2.5, NAVY, HPX, HPY, HD)
    rline(647, 784, 647, 789, 2.5, NAVY, HPX, HPY, HD)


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
    draw_scene()
    write_png(OUT, downsample())


if __name__ == "__main__":
    main()
