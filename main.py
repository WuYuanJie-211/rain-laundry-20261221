#!/usr/bin/env python3
"""Two Seconds Late - one raindrop over fresh laundry.

Pure-stdlib flat-vector renderer: draws the scene on a 2x supersampled
canvas with scanline primitives, downsamples, and writes a PNG with a
hand-rolled encoder (zlib + struct). Deterministic: no randomness,
no clock, no network.
"""
import os
import struct
import zlib

OUT = "/output/entry.png"
W = 1024
H = 1024
SS = 2
CW = W * SS
CH = H * SS

SKY = (191, 217, 228)
SKY_LIGHT = (220, 234, 240)
GROUND = (185, 203, 180)
CLOUD = (108, 142, 189)
NAVY = (33, 49, 74)
SHEET = (255, 255, 255)
CREASE = (174, 205, 226)
SHIRT = (230, 65, 47)
TOWEL = (244, 195, 59)
TROUSERS = (43, 76, 126)
SHADOW = (169, 195, 210)
DROP = (53, 196, 232)
SILHOUETTE = (26, 36, 51)
PEG = (245, 240, 220)
BASKET = (232, 238, 240)
BASKET_EDGE = (120, 145, 160)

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


def line_y(x):
    return 700.0 - (230.0 / 890.0) * (x - 70.0)


def draw_scene():
    # sky + ground
    fill_rect(0, 0, W, H, SKY)
    fill_rect(0, 620, W, 890, SKY_LIGHT)
    fill_rect(0, 890, W, H, GROUND)

    # cloud: navy outline pass (inflated), then fill pass
    lobes = [(250, 250, 165, 150), (450, 190, 200, 155), (650, 215, 190, 150),
             (820, 300, 120, 110), (740, 360, 110, 95)]
    for grow, col in ((7, NAVY), (0, CLOUD)):
        fill_rect(120 - grow, 300 - grow, 880 + grow, 422 + grow, col)
        for cx, cy, rx, ry in lobes:
            fill_ellipse(cx, cy, rx + grow, ry + grow, col, y_bot=422 + grow)
        # right lobe curls down toward the line
        fill_ellipse(790, 410, 95 + grow, 80 + grow, col)

    # cloud face: heavy-lidded eyes + smug flat mouth
    for ex in (680, 770):
        fill_ellipse(ex, 345, 24, 17, NAVY)
        fill_rect(ex - 26, 322, ex + 26, 340, CLOUD)
        thick_line(ex - 26, 340, ex + 26, 340, 6, NAVY)
    polyline([(682, 394), (725, 402), (768, 392)], 8, NAVY)

    # posts + line
    fill_rect(58, 690, 82, 905, NAVY)
    fill_rect(948, 460, 972, 905, NAVY)
    thick_line(70, 700, 960, 470, 5, NAVY)

    # laundry shadows first, then garments
    def shadow(pts):
        fill_poly([(x + 16, y + 18) for x, y in pts], SHADOW)

    # 1) white bedsheet, stiff and razor-flat
    sx0, sx1 = 150, 425
    sheet = [(sx0, line_y(sx0)), (sx1, line_y(sx1)),
             (sx1, line_y(sx1) + 190), (sx0, line_y(sx0) + 190)]
    shadow(sheet)
    fill_poly(sheet, SHEET)
    for cx in (215, 290, 360):
        thick_line(cx, line_y(cx) + 12, cx, line_y(cx) + 178, 5, CREASE)

    # 2) red shirt
    tx0, tx1 = 465, 600
    ty0, ty1 = line_y(tx0), line_y(tx1)
    shirt = [(tx0, ty0), (tx1, ty1), (tx1 + 38, ty1 + 62), (tx1, ty1 + 78),
             (tx1, ty1 + 168), (tx0, ty0 + 168), (tx0, ty0 + 78),
             (tx0 - 38, ty0 + 62)]
    shadow(shirt)
    fill_poly(shirt, SHIRT)

    # 3) yellow towel
    wx0, wx1 = 635, 745
    towel = [(wx0, line_y(wx0)), (wx1, line_y(wx1)),
             (wx1, line_y(wx1) + 140), (wx0, line_y(wx0) + 140)]
    shadow(towel)
    fill_poly(towel, TOWEL)
    thick_line(wx0 + 6, line_y(wx0) + 108, wx1 - 6, line_y(wx1) + 108, 8, SHEET)

    # 4) dark blue trousers
    px0, px1 = 768, 862
    py0, py1 = line_y(px0), line_y(px1)
    mid = (px0 + px1) / 2.0
    trousers = [(px0, py0), (px1, py1), (px1, py1 + 148), (mid + 13, py1 + 148),
                (mid, py0 + 70), (mid - 13, py0 + 148), (px0, py0 + 148)]
    shadow(trousers)
    fill_poly(trousers, TROUSERS)

    # pegs on every garment top corner
    for gx in (170, 405, 478, 588, 648, 732, 782, 848):
        gy = line_y(gx)
        fill_rect(gx - 5, gy - 14, gx + 5, gy + 16, PEG)

    # the one drop: just let go of the cloud, above the sheet
    dx, tip_y, bulb_y = 300, 438, 492
    thick_line(dx - 22, 424, dx - 22, 404, 7, DROP)
    thick_line(dx + 22, 424, dx + 22, 404, 7, DROP)
    fill_poly([(dx, tip_y), (dx - 26, bulb_y), (dx + 26, bulb_y)], DROP)
    fill_circle(dx, bulb_y, 29, DROP)
    fill_circle(dx - 10, bulb_y - 8, 7, SHEET)

    # owner silhouette, frozen mid-hang
    fill_poly([(730, 752), (884, 752), (904, 962), (710, 962)], SILHOUETTE)
    fill_circle(808, 692, 56, SILHOUETTE)
    thick_line(752, 762, 692, 600, 34, SILHOUETTE)
    fill_circle(688, 592, 19, SILHOUETTE)
    fill_rect(678, 548, 694, 592, PEG)
    fill_circle(792, 678, 6, SHEET)
    fill_circle(824, 678, 6, SHEET)
    fill_ellipse(808, 716, 13, 17, SHEET)
    fill_ellipse(808, 716, 7, 10, SILHOUETTE)

    # empty laundry basket, slightly tipped
    basket = [(92, 868), (258, 852), (244, 972), (108, 978)]
    fill_poly(basket, BASKET)
    polyline([(92, 868), (258, 852)], 10, BASKET_EDGE)
    for bx in (132, 169, 206):
        thick_line(bx, 864, bx - 4, 968, 6, BASKET_EDGE)
    thick_line(100, 922, 250, 912, 6, BASKET_EDGE)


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
