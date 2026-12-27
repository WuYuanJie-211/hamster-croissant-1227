#!/usr/bin/env python3
"""Hamster vs. Croissant: The Wordless Rescue.

A wordless kitchen scene drawn with nothing but the Python standard
library: a tiny determined hamster hauls a giant croissant across a
cozy counter with a rope. Rendered at 2x and box-downsampled to a
1024x1024 PNG for clean edges.
"""

import math
import os
import struct
import zlib

S = 2                      # supersampling factor
W = 1024 * S
H = 1024 * S


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)
        self.k = 1.0          # uniform scale about an anchor point
        self.ax = 0.0
        self.ay = 0.0

    def mp(self, x, y):
        return (self.ax + (x - self.ax) * self.k,
                self.ay + (y - self.ay) * self.k)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        row = y * W * 3
        self.buf[row + x0 * 3:row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span(yy, x * S, (x + w) * S - 1, color)

    def vgrad(self, x, y, w, h, top, bottom):
        rows = int(h * S)
        for i in range(rows):
            self.span(int(y * S) + i, x * S, (x + w) * S - 1,
                      mix(top, bottom, i / max(1, rows - 1)))

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        cx, cy = self.mp(cx, cy)
        cx, cy, rx, ry = cx * S, cy * S, rx * self.k * S, ry * self.k * S
        th = math.radians(rot)
        c, s = math.cos(th), math.sin(th)
        ext = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
        yext = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        a = (c / rx) ** 2 + (s / ry) ** 2
        for yy in range(int(cy - yext), int(cy + yext) + 1):
            dy = yy - cy
            b = 2 * dy * c * s * (1 / rx ** 2 - 1 / ry ** 2)
            cc = dy * dy * ((s / rx) ** 2 + (c / ry) ** 2) - 1
            disc = b * b - 4 * a * cc
            if disc < 0:
                continue
            root = math.sqrt(disc)
            self.span(yy, cx + (-b - root) / (2 * a),
                      cx + (-b + root) / (2 * a), color)

    def polygon(self, pts, color):
        pts = [(x * S, y * S) for x, y in (self.mp(px, py) for px, py in pts)]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], color)

    def stroke(self, pts, width, color):
        pts = [self.mp(x, y) for x, y in pts]
        r = width * self.k / 2
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / max(1.5, r * 0.6)))
            for k in range(steps + 1):
                t = k / steps
                saved, self.k = self.k, 1.0
                self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, color)
                self.k = saved

    def curve(self, p0, p1, p2, width, color):
        pts = []
        for i in range(33):
            t = i / 32
            u = 1 - t
            pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                        u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
        self.stroke(pts, width, color)

    def _wash_span(self, y, x0, x1, color, alpha):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        row = y * W * 3
        keep = 1.0 - alpha
        for x in range(x0, x1 + 1):
            i = row + x * 3
            self.buf[i] = int(self.buf[i] * keep + color[0] * alpha)
            self.buf[i + 1] = int(self.buf[i + 1] * keep + color[1] * alpha)
            self.buf[i + 2] = int(self.buf[i + 2] * keep + color[2] * alpha)

    def wash_polygon(self, pts, color, alpha):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._wash_span(yy, nodes[i], nodes[i + 1], color, alpha)

    def wash_ellipse(self, cx, cy, rx, ry, color, alpha):
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            dy = (yy / S - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._wash_span(yy, (cx - dx) * S, (cx + dx) * S, color, alpha)


def rot_pt(x, y, cx, cy, deg):
    th = math.radians(deg)
    dx, dy = x - cx, y - cy
    return (cx + dx * math.cos(th) - dy * math.sin(th),
            cy + dx * math.sin(th) + dy * math.cos(th))


# Palette
CREAM = (252, 240, 214)
PEACH = (250, 222, 182)
TILE = (178, 216, 200)
TILE_LINE = (240, 248, 240)
WOOD_L = (248, 226, 186)
WOOD_D = (236, 202, 156)
WOOD_FRONT = (196, 148, 102)
INK = (74, 40, 18)
GOLD = (238, 164, 62)
GOLD_D = (205, 116, 34)
GOLD_L = (252, 205, 116)
CRUST = (122, 59, 18)
FUR = (236, 158, 76)
FUR_D = (204, 118, 48)
BELLY = (255, 238, 210)
PINK = (244, 150, 150)
RED = (208, 64, 56)
TEAL = (64, 140, 140)


def kitchen(cv):
    cv.vgrad(0, 0, 1024, 624, CREAM, PEACH)
    # backsplash tiles
    cv.rect(0, 428, 1024, 196, TILE)
    for x in range(0, 1025, 86):
        cv.rect(x, 428, 4, 196, TILE_LINE)
    for y in range(428, 625, 66):
        cv.rect(0, y, 1024, 4, TILE_LINE)
    cv.rect(0, 620, 1024, 8, (120, 84, 48))

    # window, top left
    cv.rect(48, 56, 316, 344, (120, 76, 40))
    cv.vgrad(68, 76, 276, 304, (168, 220, 248), (226, 244, 252))
    cv.ellipse(278, 140, 42, 42, (255, 214, 84))
    cv.ellipse(278, 140, 56, 56, (255, 230, 150))
    cv.ellipse(278, 140, 42, 42, (255, 214, 84))
    for cx, cy, rx in ((130, 150, 52), (168, 138, 40), (250, 226, 46)):
        cv.ellipse(cx, cy, rx, rx * 0.42, (255, 255, 255))
    cv.polygon([(68, 380), (68, 322), (170, 286), (262, 330), (344, 300),
                (344, 380)], (166, 202, 156))
    cv.rect(196, 76, 12, 304, (120, 76, 40))
    cv.rect(68, 218, 276, 12, (120, 76, 40))
    cv.rect(36, 392, 340, 20, (150, 98, 54))
    # curtains
    for side, x0 in ((0, 52), (1, 308)):
        pts = [(x0, 60), (x0 + 52, 60), (x0 + 40, 250), (x0 + 54, 392),
               (x0 + 6, 392), (x0 + 16, 240)]
        cv.polygon(pts, (202, 122, 110))
        for k in range(3):
            cv.stroke([(x0 + 14 + k * 14, 72), (x0 + 12 + k * 13, 380)],
                      5, (176, 98, 90))
    cv.stroke([(36, 52), (376, 52)], 9, INK)
    cv.ellipse(34, 52, 12, 12, INK)
    cv.ellipse(378, 52, 12, 12, INK)
    # little plant on the sill
    cv.polygon([(292, 392), (300, 356), (336, 356), (344, 392)], (190, 96, 60))
    for ang in (-50, -25, 0, 25, 50):
        ex, ey = rot_pt(318, 318, 318, 358, ang)
        cv.ellipse(ex, ey, 13, 30, (86, 160, 84), rot=ang)

    # wall clock (no numerals), kept pale so it stays background
    cv.ellipse(462, 158, 52, 52, (196, 168, 140))
    cv.ellipse(462, 158, 45, 45, (252, 246, 232))
    for k in range(12):
        a = math.radians(k * 30)
        cv.ellipse(462 + 36 * math.sin(a), 158 - 36 * math.cos(a), 3, 3,
                   (196, 168, 140))
    cv.stroke([(462, 158), (462, 128)], 6, (170, 140, 112))
    cv.stroke([(462, 158), (486, 170)], 6, (170, 140, 112))
    cv.ellipse(462, 158, 6, 6, (220, 170, 160))

    # bunting across the top right, half the flags, washed out
    cv.curve((690, 26), (845, 74), (1010, 22), 3, (196, 168, 140))
    flag_cols = [(238, 196, 188), (246, 226, 188), (196, 222, 216),
                 (244, 210, 204), (214, 232, 208)]
    for i in range(0, 7, 2):
        t = i / 6
        x = 712 + t * 272
        y = 34 + math.sin(t * math.pi) * 30
        cv.polygon([(x - 20, y), (x + 20, y - 4), (x + 2, y + 42)],
                   flag_cols[i % len(flag_cols)])

    # hanging lamp, muted
    cv.stroke([(588, 0), (588, 104)], 5, (196, 168, 140))
    cv.ellipse(588, 200, 96, 46, (255, 246, 222))
    cv.polygon([(524, 168), (652, 168), (616, 104), (560, 104)], (240, 206, 160))
    cv.polygon([(524, 168), (652, 168), (644, 182), (532, 182)], (214, 176, 132))
    cv.ellipse(588, 184, 24, 18, (255, 238, 196))

    # shelf with jars, top right, desaturated
    cv.rect(712, 238, 296, 14, (206, 172, 132))
    cv.polygon([(736, 252), (736, 278), (760, 252)], (190, 156, 118))
    cv.polygon([(984, 252), (984, 278), (960, 252)], (190, 156, 118))
    jars = [(752, 176, 52, 62, (246, 226, 190)), (824, 158, 56, 80, (238, 206, 188)),
            (900, 184, 46, 54, (214, 232, 208))]
    for x, y, w, h, col in jars:
        cv.rect(x, y + 14, w, h - 14, col)
        cv.ellipse(x + w / 2, y + 14, w / 2, 14, col)
        cv.rect(x - 3, y, w + 6, 14, (190, 156, 118))
        cv.rect(x + 8, y + 26, 10, h - 40, (255, 255, 255))

    # counter surface and cabinet front
    cv.vgrad(0, 624, 1024, 244, WOOD_L, WOOD_D)
    for i, y in enumerate(range(664, 868, 52)):
        cv.rect(0, y, 1024, 3, (226, 192, 146))
    for x in range(-200, 1200, 190):
        cv.stroke([(x + 90, 624), (x, 868)], 3, (230, 198, 152))
    cv.rect(0, 868, 1024, 156, WOOD_FRONT)
    cv.rect(0, 868, 1024, 14, (168, 120, 78))
    for x in (36, 286, 536, 786):
        cv.rect(x, 898, 204, 104, (206, 160, 112))
        cv.rect(x + 12, 910, 180, 80, (190, 142, 94))
        cv.ellipse(x + 102, 922, 11, 11, (232, 190, 110))


def croissant(cv):
    cv.ellipse(678, 686, 296, 22, (206, 164, 112))         # contact shadow
    cv.ellipse(678, 682, 268, 17, (184, 136, 84))
    # faint flour drag smear behind it
    for i in range(6):
        x = 896 + i * 16
        cv.ellipse(x, 716 + (i % 2) * 8, 20 - i * 2, 5, (238, 220, 196))

    ts = [-0.92, -0.66, -0.4, -0.14, 0.12, 0.38, 0.64, 0.9]
    segs = []
    for t in ts:
        cx = 678 + t * 246
        cy = 584 - (1 - t * t) * 52 + max(0.0, abs(t) - 0.62) * 88
        rx = 118 - 46 * abs(t)
        ry = 148 - 72 * abs(t)
        if t > 0.6:
            # right horn narrows fast so it can end in a real point,
            # not the blunt round cap of a full-size segment ellipse
            cx, cy = cx - 6, cy + 16
            rx, ry = rx * 0.88, ry * 0.90
        if t > 0.8:
            cx, cy = 892, 612
            rx, ry = 52, 62
        segs.append((cx, cy, rx, ry, t * 34 - 3))
    # one union silhouette first, so it reads as a single pastry
    for cx, cy, rx, ry, rot in segs:
        cv.ellipse(cx, cy, rx + 6, ry + 6, CRUST, rot=rot)
    for cx, cy, rx, ry, rot in segs:
        cv.ellipse(cx, cy, rx, ry, GOLD, rot=rot)
    # tapered right tip: a pointed horn whose two edges converge to
    # one sharp point, drawn before shading so the segment ridges
    # and highlights run over its base like the rest of the pastry
    cv.polygon([(858, 542), (900, 564), (932, 594), (956, 622),
                (976, 650), (962, 664), (934, 676), (904, 682),
                (880, 682), (860, 660), (850, 608)], CRUST)
    cv.polygon([(864, 550), (900, 570), (928, 598), (950, 624),
                (968, 648), (956, 658), (930, 668), (904, 674),
                (886, 674), (866, 656), (858, 610)], GOLD)
    # per-segment shading and ridge arcs, no internal outlines
    for cx, cy, rx, ry, rot in segs:
        sx, sy = rot_pt(cx, cy + ry * 0.54, cx, cy, rot)
        cv.ellipse(sx, sy, rx * 0.72, ry * 0.38, (219, 138, 44), rot=rot)
        hx, hy = rot_pt(cx - rx * 0.20, cy - ry * 0.28, cx, cy, rot)
        cv.ellipse(hx, hy, rx * 0.42, ry * 0.44, (246, 190, 96), rot=rot)
        gx, gy = rot_pt(cx - rx * 0.32, cy - ry * 0.56, cx, cy, rot)
        cv.ellipse(gx, gy, rx * 0.20, ry * 0.12, (255, 232, 168), rot=rot)
        for off, col, wd in ((0.50, (166, 84, 20), 6), (0.34, (252, 205, 116), 4)):
            pts = []
            for k in range(17):
                u = -1 + k / 8
                px = cx + rx * off - (1 - u * u) * rx * 0.60
                py = cy + u * ry * 0.80
                pts.append(rot_pt(px, py, cx, cy, rot))
            cv.stroke(pts, wd, col)
    # small curled tips tucked at both ends
    cv.ellipse(404, 644, 54, 27, CRUST, rot=36)
    cv.ellipse(404, 644, 47, 21, GOLD_D, rot=36)
    # ridge arcs crossing the tapered horn, shrinking toward the
    # point exactly as the segment ridges do along the body
    cv.curve((908, 582), (932, 622), (922, 668), 6, (166, 84, 20))
    cv.curve((894, 592), (916, 626), (908, 664), 4, GOLD_L)
    cv.curve((932, 612), (946, 638), (940, 662), 4.5, (166, 84, 20))
    cv.curve((924, 618), (936, 640), (932, 660), 3.5, GOLD_L)
    # highlight running along the horn's upper edge into the point
    cv.curve((896, 576), (930, 604), (960, 642), 5, (255, 226, 160))
    # a few sesame seeds + light sugar dust, deterministic scatter
    for i in range(16):
        a = i * 2.39996
        rr = 26 + (i * 53) % 170
        x = 678 + math.cos(a) * rr * 1.30
        y = 512 + math.sin(a) * rr * 0.55
        if 470 < x < 890 and 400 < y < 640:
            cv.ellipse(x, y, 7, 3.6, (255, 244, 208), rot=(i * 37) % 160 - 80)
    for i in range(18):
        x = 500 + (i * 97) % 380
        y = 420 + (i * 61) % 150
        cv.ellipse(x, y, 2.8, 2.8, (255, 250, 236))


def hamster(cv):
    # pale scuff dragged from under the croissant belly all the way
    # to the plate, with a flour-and-crumb line along it: the journey
    cv.curve((596, 714), (402, 802), (228, 840), 19, (237, 212, 176))
    cv.curve((596, 720), (406, 808), (234, 846), 8, (245, 228, 198))
    for i in range(14):
        t = i / 13
        x = 580 - t * 340
        y = 712 + t * t * 96 + t * 30 + ((i * 37) % 13) - 6
        cv.ellipse(x, y, 6 - t * 2, 3.4, (222, 186, 140), rot=-16)
    # faint drag trail + flour footprints: croissant -> plate
    for i in range(9):
        t = i / 8
        x = 440 - t * 260
        y = 700 + t * 128 + math.sin(t * 5.0) * 6
        cv.ellipse(x, y, 24 - t * 6, 5, (240, 220, 188), rot=24)
    for i in range(7):
        x = 196 + i * 36
        y = 838 - i * 13 - (i % 2) * 12
        cv.ellipse(x, y, 10, 5.5, (248, 238, 220), rot=-18)
        cv.ellipse(x + 8, y - 7, 4, 3, (248, 238, 220))
    cv.ellipse(248, 862, 102, 18, (214, 176, 128))         # shadow
    # destination: a big empty plate pulled in toward the hero, heart kept
    cv.ellipse(132, 852, 100, 31, (188, 150, 108))
    cv.ellipse(132, 845, 98, 32, (255, 252, 246))
    cv.ellipse(132, 844, 74, 23, (238, 232, 220))
    cv.ellipse(132, 843, 55, 16, (255, 252, 246))
    # small flat heart painted on the plate rim, no stick
    cv.ellipse(84, 834, 7, 7, RED)
    cv.ellipse(97, 834, 7, 7, RED)
    cv.polygon([(78, 837), (103, 837), (90, 851)], RED)

    # shrink the hero: tiny against the pastry
    cv.k, cv.ax, cv.ay = 0.72, 238, 868
    # tail
    cv.ellipse(378, 764, 24, 24, CRUST)
    cv.ellipse(378, 764, 18, 18, BELLY)
    # body sunk low into a tug-of-war crouch, belly near the counter
    cv.ellipse(276, 770, 136, 78, CRUST, rot=-30)
    cv.ellipse(276, 770, 128, 71, FUR, rot=-30)
    cv.ellipse(242, 796, 66, 46, BELLY, rot=-30)
    cv.ellipse(336, 726, 42, 50, FUR_D, rot=-30)
    # far ear + near ear
    cv.ellipse(282, 612, 27, 27, CRUST)
    cv.ellipse(282, 612, 21, 21, FUR_D)
    cv.ellipse(228, 590, 34, 34, CRUST)
    cv.ellipse(228, 590, 27, 27, FUR)
    cv.ellipse(228, 592, 16, 16, PINK)
    # head with stuffed cheek pouch
    cv.ellipse(188, 658, 84, 74, CRUST, rot=-14)
    cv.ellipse(188, 658, 77, 67, FUR, rot=-14)
    cv.ellipse(150, 692, 52, 40, BELLY, rot=-10)
    cv.ellipse(126, 676, 36, 27, (255, 246, 226), rot=-8)
    cv.ellipse(188, 690, 20, 13, (250, 178, 160))          # blush
    # determined eye + brow
    cv.ellipse(172, 640, 10, 14, (40, 22, 12))
    cv.ellipse(176, 634, 4, 5, (255, 255, 255))
    cv.stroke([(140, 612), (192, 628)], 11, CRUST)
    # nose, gritted teeth, whiskers
    cv.ellipse(100, 664, 11, 8, (226, 96, 110))
    cv.polygon([(104, 688), (142, 684), (144, 706), (108, 710)], CRUST)
    cv.polygon([(108, 690), (139, 687), (140, 703), (111, 706)], (255, 255, 255))
    for x in (118, 128):
        cv.stroke([(x, 688), (x + 1, 705)], 3, CRUST)
    cv.stroke([(104, 696), (142, 693)], 3, CRUST)
    for dy in (-12, 0, 12):
        cv.stroke([(112, 672 + dy // 2), (52, 660 + dy)], 3.5, (120, 84, 52))
    # soft neck shadow where head meets body, no scarf
    cv.ellipse(252, 714, 34, 20, FUR_D, rot=-40)
    # both arms are single smooth curves reaching up to the rope,
    # no pointed elbows, clear negative space between them
    for p0, p1, p2, col in (((284, 788), (332, 738), (349, 674), FUR_D),
                            ((312, 764), (376, 712), (400, 635), FUR)):
        cv.curve(p0, p1, p2, 30, CRUST)
        cv.curve(p0, p1, p2, 21, col)
    # paws wrap the thick rope: paw pad, deep red-brown rope crossing
    # its palm at full rope width, two clean finger arcs over it
    for cx, cy in ((349, 674), (400, 635)):
        cv.ellipse(cx, cy, 30, 23, CRUST, rot=-52)
        cv.ellipse(cx, cy, 23, 17, FUR, rot=-52)
        cv.stroke([(cx - 17, cy + 21), (cx + 17, cy - 21)], 34, (96, 32, 24))
        cv.stroke([(cx - 17, cy + 21), (cx + 17, cy - 21)], 23, (150, 52, 36))
        cv.stroke([(cx - 15, cy + 19), (cx + 15, cy - 19)], 7, (198, 100, 66))
        for dx, dy in ((-8, 10), (8, -10)):
            cv.curve((cx + dx - 13, cy + dy - 8), (cx + dx + 1, cy + dy + 5),
                     (cx + dx + 13, cy + dy + 11), 8, FUR)
    # front foot planted far forward, hind leg stretched back in a push
    cv.ellipse(332, 816, 52, 34, CRUST, rot=32)
    cv.ellipse(332, 816, 45, 28, FUR_D, rot=32)
    cv.ellipse(384, 848, 58, 24, CRUST, rot=-24)
    cv.ellipse(384, 846, 50, 18, FUR_D, rot=-24)
    for x, y in ((404, 828), (420, 840), (432, 854)):
        cv.stroke([(x - 14, y - 4), (x + 2, y + 8)], 4.5, CRUST)
    cv.ellipse(228, 824, 44, 30, CRUST, rot=48)
    cv.ellipse(228, 824, 37, 24, FUR, rot=48)
    cv.ellipse(188, 856, 62, 23, CRUST, rot=-4)
    cv.ellipse(188, 854, 55, 17, FUR, rot=-4)
    cv.ellipse(156, 852, 13, 8, PINK, rot=-4)
    for x in (148, 172, 196):
        cv.stroke([(x, 844), (x - 4, 862)], 4, CRUST)
    for x0 in (128, 252):
        for k in range(3):
            cv.stroke([(x0 + k * 26, 872), (x0 + 16 + k * 26, 872)], 5,
                      (120, 70, 36))
    # dust puffs kicked up behind the pushing heels
    for cx, cy, r in ((392, 842, 17), (424, 850, 13), (452, 858, 9),
                      (108, 856, 13), (76, 862, 9)):
        cv.ellipse(cx, cy, r, r * 0.62, (252, 240, 218))
    # harness belt at the waist with a little fork tucked in it:
    # this rescue ends with eating the whole croissant
    cv.stroke([(296, 842), (388, 784)], 22, (140, 40, 36))
    cv.stroke([(296, 842), (388, 784)], 14, RED)
    cv.ellipse(344, 812, 11, 11, (255, 214, 110))          # belt buckle
    # fork: handle down into the belt, three tines up, silver on fur
    cv.stroke([(380, 826), (366, 756)], 17, (96, 104, 114))
    cv.stroke([(380, 826), (366, 756)], 11, (206, 216, 224))
    cv.polygon([(352, 762), (380, 758), (378, 736), (354, 740)],
               (206, 216, 224))
    for dx in (-9, 0, 9):
        cv.stroke([(366 + dx, 742), (364 + dx, 712)], 7, (96, 104, 114))
        cv.stroke([(366 + dx, 742), (364 + dx, 714)], 4, (226, 234, 240))
    cv.stroke([(352, 762), (380, 758)], 5, (96, 104, 114))
    # sweat drops flying off
    for cx, cy in ((66, 536), (332, 512), (396, 586)):
        cv.polygon([(cx, cy - 26), (cx + 13, cy + 8), (cx - 13, cy + 8)],
                   (96, 176, 232))
        cv.ellipse(cx, cy + 6, 13, 11, (96, 176, 232))
        cv.ellipse(cx - 4, cy + 2, 4, 6, (210, 240, 255))
    # strain lines behind the body
    for y in (668, 706, 744):
        cv.stroke([(392, y), (430, y - 8)], 6, CRUST)
    cv.k = 1.0


def rope_and_props(cv):
    # one THICK rope pulled bar-taut: a near-straight span with the
    # faintest bow, deep red-brown so it reads at thumbnail size
    # against both the pale counter and the brown hamster; it runs
    # from the croissant tip through both paws, tail drooping free
    for wd, col in ((34, (96, 32, 24)), (23, (150, 52, 36)),
                    (8, (198, 100, 66))):
        cv.curve((416, 646), (369, 683), (318, 728), wd, col)
    for wd, col in ((26, (96, 32, 24)), (17, (150, 52, 36)),
                    (6, (198, 100, 66))):
        cv.curve((318, 728), (300, 752), (292, 782), wd, col)
    # tension ticks biting across the taut span, on the exposed
    # stretch between the knot and the upper paw where nothing
    # drawn later can cover them
    for x, y in ((402, 658), (388, 671), (374, 685)):
        cv.stroke([(x - 11, y - 13), (x + 11, y + 13)], 7, (58, 16, 12))
        cv.stroke([(x - 7, y - 16), (x + 15, y + 10)], 3.5, (240, 166, 110))
    for dx in (-9, 0, 9):                      # frayed tail end
        cv.stroke([(292, 782), (288 + dx, 798)], 5, (150, 52, 36))
    # big loop cinched around the left tip, the tip pinched and
    # squeezed where the rope bites, then a chunky knot
    cv.ellipse(416, 644, 40, 28, (96, 32, 24), rot=-32)
    cv.ellipse(416, 644, 33, 21, (150, 52, 36), rot=-32)
    cv.ellipse(416, 644, 22, 12, GOLD_D, rot=-32)   # pinched tip inside
    cv.ellipse(410, 640, 13, 6, GOLD, rot=-32)
    cv.curve((384, 628), (406, 612), (442, 626), 6, (198, 100, 66))
    cv.ellipse(450, 634, 17, 13, (96, 32, 24), rot=-32)
    cv.ellipse(450, 634, 11, 8, (150, 52, 36), rot=-32)
    cv.stroke([(440, 624), (460, 644)], 6, (74, 22, 18))
    # scattered crumbs
    for i in range(16):
        x = 120 + (i * 137) % 820
        y = 792 + (i * 43) % 66
        cv.ellipse(x, y, 5, 3.5, GOLD_D, rot=(i * 29) % 140 - 70)


def sunlight(cv):
    """Warm directional light falling from the window, feathered in
    nested washes so counter, croissant and hamster share one light."""
    warm = (255, 214, 140)
    beam = [(96, 396), (356, 396), (1010, 786), (560, 874), (150, 724)]
    for grow, alpha in ((46, 0.05), (24, 0.06), (0, 0.07)):
        pts = [(x - grow if x < 500 else x + grow,
                y - grow // 2 if y < 500 else y + grow // 2) for x, y in beam]
        cv.wash_polygon(pts, warm, alpha)
    for grow, alpha in ((70, 0.04), (36, 0.05), (0, 0.06)):
        cv.wash_ellipse(610, 712, 450 + grow, 150 + grow // 2, warm, alpha)
    cv.wash_ellipse(300, 742, 210, 130, warm, 0.06)    # glow on the hero


def downsample(buf):
    out = bytearray(1024 * 1024 * 3)
    stride = W * 3
    for y in range(1024):
        r0 = buf[(2 * y) * stride:(2 * y + 1) * stride]
        r1 = buf[(2 * y + 1) * stride:(2 * y + 2) * stride]
        vals = bytearray(1024 * 3)
        for x in range(1024):
            i = x * 6
            j = x * 3
            vals[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
            vals[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
            vals[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
        out[y * 3072:(y + 1) * 3072] = vals
    return out


def write_png(path, rgb):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * 3072:(y + 1) * 3072]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    cv = Canvas()
    kitchen(cv)
    croissant(cv)
    rope_and_props(cv)
    hamster(cv)
    sunlight(cv)
    rgb = downsample(cv.buf)
    try:
        write_png("/output/entry.png", rgb)
    except OSError:
        os.makedirs("output", exist_ok=True)
        write_png(os.path.join("output", "entry.png"), rgb)


if __name__ == "__main__":
    main()
