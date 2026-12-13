#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A prim orange cat sits with a halo and bow tie, eyes serenely half-closed,
whistling. Its own huge shadow on the wall behind it re-enacts the crime --
rearing up and swatting a vase -- while the real vase lies in shards on
the floor.

Pure standard library only (math, os, struct, zlib): a small scanline
rasterizer renders the scene at 3x into separate R/G/B planes, box-
downsamples to 1024x1024, and writes the PNG with a hand-rolled encoder.
Deterministic, no external requests, no assets.
"""
import math
import os
import struct
import zlib

S = 3                      # supersample factor
W = H = 1024
RW = W * S                 # render width/height

# Palette
CREAM = (248, 233, 201)
CREAM_D = (240, 216, 172)
FLOOR = (196, 120, 84)
FLOOR_D = (172, 100, 68)
SHADOW = (43, 45, 92)      # deep indigo shadow
ORANGE = (245, 158, 66)
ORANGE_D = (222, 122, 40)
ORANGE_L = (255, 190, 110)
CREAM_FUR = (255, 243, 219)
PINK = (244, 140, 150)
INK = (58, 38, 34)
TEAL = (24, 130, 130)
TEAL_D = (16, 102, 104)
CORAL = (226, 72, 72)
CORAL_D = (190, 48, 56)
GOLD = (250, 196, 60)
GREEN = (74, 148, 84)
WATER = (150, 205, 225)


class Canvas:
    """RGB image as three bytearray planes; span fills at C speed.

    All drawing coordinates are in 1024-space and scaled by S here.
    Colours are (r, g, b) or (r, g, b, a); alpha spans blend through
    per-channel bytes.translate tables.
    """

    def __init__(self, bg):
        n = RW * RW
        self.planes = [bytearray([bg[0]]) * n,
                       bytearray([bg[1]]) * n,
                       bytearray([bg[2]]) * n]
        self._tables = {}
        self._stamps = {}

    # -- low level -----------------------------------------------------
    def _table(self, value, alpha):
        key = (value, alpha)
        t = self._tables.get(key)
        if t is None:
            ia = 255 - alpha
            t = bytes((value * alpha + d * ia + 127) // 255
                      for d in range(256))
            self._tables[key] = t
        return t

    def span(self, y, x0, x1, color):
        """Fill render-space row y, columns [x0, x1)."""
        if y < 0 or y >= RW:
            return
        if x0 < 0:
            x0 = 0
        if x1 > RW:
            x1 = RW
        if x1 <= x0:
            return
        base = y * RW
        a = color[3] if len(color) > 3 else 255
        if a >= 255:
            n = x1 - x0
            for ch in range(3):
                self.planes[ch][base + x0:base + x1] = \
                    bytes([color[ch]]) * n
        elif a > 0:
            for ch in range(3):
                plane = self.planes[ch]
                seg = bytes(plane[base + x0:base + x1])
                plane[base + x0:base + x1] = \
                    seg.translate(self._table(color[ch], a))

    # -- shapes (1024-space) -------------------------------------------
    def rect(self, x0, y0, x1, y1, color):
        rx0, rx1 = int(round(x0 * S)), int(round(x1 * S))
        for y in range(int(round(y0 * S)), int(round(y1 * S))):
            self.span(y, rx0, rx1, color)

    def polygon(self, points, color):
        """Scanline even-odd fill with an active edge table."""
        pts = [(x * S, y * S) for x, y in points]
        edges = []          # (ymin, ymax, x_at_ymin, dx_per_y)
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if y0 == y1:
                continue
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            edges.append((y0, y1, x0, (x1 - x0) / (y1 - y0)))
        if not edges:
            return
        edges.sort()
        y_start = max(0, int(math.ceil(edges[0][0] - 0.5)))
        y_end = min(RW - 1, int(math.floor(max(e[1] for e in edges) - 0.5)))
        active = []
        ei = 0
        for y in range(y_start, y_end + 1):
            yc = y + 0.5
            while ei < len(edges) and edges[ei][0] <= yc:
                active.append(edges[ei])
                ei += 1
            if active:
                active = [e for e in active if e[1] > yc]
            xs = sorted(e[2] + (yc - e[0]) * e[3] for e in active)
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(round(xs[i])), int(round(xs[i + 1])), color)

    def ellipse(self, cx, cy, rx, ry, color):
        rcx, rcy = cx * S, cy * S
        rrx, rry = rx * S, ry * S
        y0 = max(0, int(math.ceil(rcy - rry - 0.5)))
        y1 = min(RW - 1, int(math.floor(rcy + rry - 0.5)))
        for y in range(y0, y1 + 1):
            t = (y + 0.5 - rcy) / rry
            if t * t >= 1.0:
                continue
            dx = rrx * math.sqrt(1.0 - t * t)
            self.span(y, int(round(rcx - dx)), int(round(rcx + dx)), color)

    def ellipse_box(self, x0, y0, x1, y1, color):
        self.ellipse((x0 + x1) / 2, (y0 + y1) / 2,
                     (x1 - x0) / 2, (y1 - y0) / 2, color)

    def rot_ellipse(self, cx, cy, rx, ry, angle_deg, color):
        """Filled ellipse rotated by angle (visual CCW positive)."""
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for k in range(72):
            t = 2 * math.pi * k / 72
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca + ey * sa, cy - ex * sa + ey * ca))
        self.polygon(pts, color)

    def ring(self, cx, cy, rx, ry, width, color):
        """Elliptical outline of given stroke width (1024-space)."""
        hw = width / 2
        orx, ory = (rx + hw) * S, (ry + hw) * S
        irx, iry = max(1.0, (rx - hw) * S), max(1.0, (ry - hw) * S)
        rcx, rcy = cx * S, cy * S
        y0 = max(0, int(math.ceil(rcy - ory - 0.5)))
        y1 = min(RW - 1, int(math.floor(rcy + ory - 0.5)))
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            t = (yc - rcy) / ory
            if t * t >= 1.0:
                continue
            odx = orx * math.sqrt(1.0 - t * t)
            ti = (yc - rcy) / iry
            if ti * ti < 1.0:
                idx = irx * math.sqrt(1.0 - ti * ti)
                self.span(y, int(round(rcx - odx)),
                          int(round(rcx - idx)), color)
                self.span(y, int(round(rcx + idx)),
                          int(round(rcx + odx)), color)
            else:
                self.span(y, int(round(rcx - odx)),
                          int(round(rcx + odx)), color)

    def _stamp_rows(self, r):
        rows = self._stamps.get(r)
        if rows is None:
            rows = []
            for dy in range(-r, r + 1):
                t = (dy + 0.5) / (r + 0.5)
                hw = int(round((r + 0.5) * math.sqrt(max(0.0, 1 - t * t))))
                if hw > 0:
                    rows.append((dy, hw))
            self._stamps[r] = rows
        return rows

    def circle(self, cx, cy, r, color):
        """Filled circle, centre/radius in 1024-space (stamp cached)."""
        rcx, rcy = int(round(cx * S)), int(round(cy * S))
        rr = max(1, int(round(r * S)))
        for dy, hw in self._stamp_rows(rr):
            self.span(rcy + dy, rcx - hw, rcx + hw, color)

    def thick_line(self, points, width, color):
        """Polyline with round joints/caps, stamped circles."""
        r = width / 2
        step = max(1.0, width * 0.16)
        for i in range(len(points) - 1):
            x0, y0 = points[i]
            x1, y1 = points[i + 1]
            dist = math.hypot(x1 - x0, y1 - y0)
            n = max(1, int(dist / step))
            for j in range(n + 1):
                t = j / n
                self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                            r, color)
        if len(points) == 1:
            self.circle(points[0][0], points[0][1], r, color)

    def arc(self, x0, y0, x1, y1, start, end, width, color):
        """Elliptical arc; angles in degrees, 0 at 3 o'clock, clockwise
        (same convention as the original drawing)."""
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
        sweep = end - start
        n = max(8, int(abs(sweep) / 3))
        pts = []
        for i in range(n + 1):
            a = math.radians(start + sweep * i / n)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.thick_line(pts, width, color)

    def rounded_rect(self, x0, y0, x1, y1, radius, color):
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        pts = []
        for ccx, ccy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                             (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for k in range(13):
                a = math.radians(a0 + 90 * k / 12)
                pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
        self.polygon(pts, color)


def smooth(points, closed=True, samples=14):
    """Catmull-Rom spline through points (1024-space)."""
    pts = list(points)
    if closed:
        ext = [pts[-1]] + pts + [pts[0], pts[1]]
    else:
        ext = [pts[0]] + pts + [pts[-1], pts[-1]]
    out = []
    for i in range(len(ext) - 3):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    if closed:
        out.append(out[0])
    else:
        out.append(pts[-1])
    return out


def draw_shadow_cat(cv):
    """The betraying shadow: same cat, mid-swat, huge on the wall."""
    c = SHADOW

    # Tail: big S-curve sweeping up behind the body
    tail = smooth([(465, 645), (545, 595), (560, 485), (515, 400),
                   (530, 322), (585, 285)], closed=False)
    cv.thick_line(tail, 52, c)

    # Hind legs
    cv.thick_line([(455, 620), (520, 700), (560, 770)], 64, c)
    cv.rot_ellipse(568, 776, 46, 22, -8, c)
    cv.thick_line([(400, 640), (385, 725), (430, 775)], 66, c)
    cv.rot_ellipse(448, 780, 44, 21, -4, c)

    # Body: diagonal pear, rearing up toward the vase at upper-left
    cv.polygon(smooth([(330, 350), (430, 330), (505, 430), (510, 570),
                       (450, 675), (350, 680), (285, 590), (285, 450)]), c)

    # Raised foreleg reaching left/up to swat the vase
    cv.thick_line([(330, 420), (252, 368), (196, 336)], 56, c)
    cv.ellipse_box(160, 300, 228, 368, c)
    for tx, ty in [(164, 310), (152, 336), (164, 362)]:
        cv.circle(tx, ty, 17, c)

    # Head, turned toward the vase, ears up
    cv.polygon(smooth([(268, 300), (252, 205), (330, 252)]), c)   # ear L
    cv.polygon(smooth([(372, 258), (420, 178), (438, 282)]), c)   # ear R
    cv.ellipse_box(252, 238, 448, 428, c)
    cv.rot_ellipse(268, 352, 52, 40, 18, c)                        # muzzle

    # Falling vase silhouette, knocked clear of the paw and tipping over:
    # defined upright around its own centre, then rotated 34 degrees CCW
    # and placed at (158, 232).
    ang = math.radians(34)
    ca, sa = math.cos(ang), math.sin(ang)

    def vp(x, y):
        return (158 + x * ca + y * sa, 232 - x * sa + y * ca)

    raw = [(-34, -78), (34, -78), (30, -34), (58, 6), (52, 66),
           (24, 98), (-24, 98), (-52, 66), (-58, 6), (-30, -34)]
    cv.polygon([vp(x, y) for x, y in smooth(raw)], c)
    rim_cx, rim_cy = vp(0, -81)
    cv.rot_ellipse(rim_cx, rim_cy, 42, 15, 34, c)                 # rim
    # Stems + flower heads bursting from the mouth
    for fx, fy, fr in [(-56, -142, 26), (0, -164, 30), (56, -136, 24)]:
        cv.thick_line([vp(0, -84), vp(fx, fy + 10)], 12, c)
        for k in range(5):  # petal cluster reads as a flower in silhouette
            a = math.radians(k * 72 - 90)
            px, py = vp(fx + fr * 0.62 * math.cos(a),
                        fy + fr * 0.62 * math.sin(a))
            cv.circle(px, py, fr * 0.55, c)
    # Motion ticks trailing the falling vase
    for mx, my in [(58, 348), (104, 374), (152, 392)]:
        a = math.radians(55)
        cv.thick_line([(mx, my),
                       (mx + 34 * math.cos(a), my + 34 * math.sin(a))],
                      11, c)


def draw_shards(cv):
    """The real, broken vase on the floor under the shadow."""
    # Puddle
    cv.ellipse_box(52, 832, 420, 900, WATER)
    cv.ellipse_box(104, 846, 352, 890, (178, 222, 238))
    # Shards: coral polygons with darker facet lines
    shards = [
        [(96, 852), (168, 824), (196, 862), (140, 880), (100, 874)],
        [(210, 838), (282, 820), (300, 856), (238, 872)],
        [(150, 884), (224, 868), (252, 896), (176, 906)],
        [(300, 862), (356, 848), (368, 878), (318, 890)],
        [(66, 884), (118, 872), (128, 898), (76, 904)],
    ]
    for sh in shards:
        cv.polygon(sh, CORAL)
        cv.thick_line([sh[0], sh[2]], 5, CORAL_D)
    # Big curved belly shard, cream stripe still on it
    cv.polygon(smooth([(196, 880), (214, 826), (268, 812), (292, 852),
                       (262, 884), (218, 892)]), CORAL)
    cv.thick_line([(222, 884), (246, 824)], 10, CREAM_FUR)
    # Vase neck, intact-ish, lying on its side
    cv.polygon(smooth([(330, 826), (392, 812), (404, 842), (352, 862),
                       (326, 850)]), CORAL)
    cv.ellipse_box(384, 810, 414, 850, CORAL_D)
    # Spilled flowers: stems + heads
    cv.thick_line([(250, 856), (180, 838), (128, 846)], 9, GREEN)
    cv.thick_line([(262, 866), (206, 884), (160, 884)], 9, GREEN)
    cv.thick_line([(270, 850), (330, 830), (372, 836)], 9, GREEN)
    for fx, fy, col in [(116, 846, (244, 114, 160)),
                        (148, 886, (250, 196, 60)),
                        (384, 836, (244, 114, 160))]:
        for k in range(5):
            a = math.radians(k * 72 - 90)
            cv.circle(fx + 17 * math.cos(a), fy + 17 * math.sin(a), 15, col)
        cv.circle(fx, fy, 11, (255, 243, 219))


def draw_cat(cv):
    """The defendant: prim, haloed, bow-tied, eyes serenely half-closed."""
    cx = 712  # cat centre x

    # Ground shadow + rug
    cv.ellipse_box(500, 852, 940, 928, (0, 0, 0, 60))
    cv.ellipse_box(462, 832, 968, 942, TEAL)
    cv.ellipse_box(502, 848, 928, 928, TEAL_D)
    cv.ellipse_box(544, 862, 886, 916, TEAL)

    # Tail curling neatly around the front, striped, tip up
    tail = smooth([(858, 800), (905, 858), (855, 905), (730, 918),
                   (612, 905), (565, 868)], closed=False)
    cv.thick_line(tail, 64, ORANGE_D)
    cv.thick_line(tail, 54, ORANGE)
    for tx, ty, ang in [(888, 845, 40), (800, 898, 80), (680, 908, 95),
                        (592, 888, 130)]:
        a = math.radians(ang)
        cv.thick_line([(tx - 24 * math.cos(a), ty - 24 * math.sin(a)),
                       (tx + 24 * math.cos(a), ty + 24 * math.sin(a))],
                      15, ORANGE_D)

    # Body: upright pear
    cv.polygon(smooth([(cx, 470), (800, 520), (855, 660), (848, 810),
                       (770, 882), (650, 882), (575, 810), (568, 655),
                       (622, 520)]), ORANGE)
    # Haunches
    cv.rot_ellipse(600, 790, 78, 105, 18, ORANGE)
    cv.rot_ellipse(824, 790, 78, 105, -18, ORANGE)
    # Cream chest/belly
    cv.polygon(smooth([(cx, 545), (775, 610), (782, 750), (740, 855),
                       (682, 855), (642, 750), (650, 610)]), CREAM_FUR)
    # Side stripes
    for sx, sy, ang in [(592, 640, 25), (588, 705, 15), (832, 640, -25),
                        (836, 705, -15)]:
        a = math.radians(ang)
        cv.thick_line([(sx - 30 * math.cos(a), sy - 30 * math.sin(a)),
                       (sx + 30 * math.cos(a), sy + 30 * math.sin(a))],
                      16, ORANGE_D)

    # Front legs: straight, together, paws side by side -- very proper
    for lx in (668, 728):
        cv.rounded_rect(lx - 2.5, 697.5, lx + 54.5, 882.5, 26.5, ORANGE_D)
        cv.rounded_rect(lx, 700, lx + 52, 880, 24, ORANGE)
    for px in (694, 754):
        cv.ellipse_box(px - 40, 852, px + 40, 898, ORANGE_L)
        for toe in (-16, 0, 16):
            cv.thick_line([(px + toe, 866), (px + toe, 888)], 5, ORANGE_D)
    # Hind paws peeking out
    for px in (596, 828):
        cv.ellipse_box(px - 52, 848, px + 52, 900, ORANGE)
        for toe in (-22, 0, 22):
            cv.thick_line([(px + toe, 864), (px + toe, 888)], 5, ORANGE_D)

    # Ears
    cv.polygon(smooth([(596, 392), (578, 268), (688, 330)]), ORANGE)
    cv.polygon(smooth([(828, 392), (846, 268), (736, 330)]), ORANGE)
    cv.polygon(smooth([(610, 368), (602, 300), (662, 338)]), PINK)
    cv.polygon(smooth([(814, 368), (822, 300), (762, 338)]), PINK)

    # Head: big round, chin up
    cv.ellipse_box(572, 300, 852, 580, ORANGE)
    # Forehead stripes
    for sx in (668, 712, 756):
        cv.thick_line([(sx, 318), (sx, 362)], 15, ORANGE_D)
    # Cheek stripes
    cv.thick_line([(584, 452), (632, 462)], 14, ORANGE_D)
    cv.thick_line([(840, 452), (792, 462)], 14, ORANGE_D)

    # Muzzle
    cv.rot_ellipse(712, 512, 96, 62, 0, CREAM_FUR)
    # Nose + smug little mouth, pursed as if whistling innocently
    cv.polygon(smooth([(694, 486), (730, 486), (712, 508)]), PINK)
    cv.arc(676, 496, 712, 534, 20, 150, 7, INK)
    cv.arc(712, 496, 748, 534, 30, 160, 7, INK)

    # Eyes: serenely half-closed arcs, brows raised high -- pure innocence
    for ex in (648, 776):
        cv.arc(ex - 42, 408, ex + 42, 472, 15, 165, 11, INK)
        cv.arc(ex - 44, 396, ex + 44, 458, 25, 155, 7, ORANGE_D)
        cv.arc(ex - 40, 362, ex + 40, 410, 200, 340, 8, INK)
    # Blush
    cv.rot_ellipse(612, 492, 34, 18, -12, (250, 170, 150, 160))
    cv.rot_ellipse(812, 492, 34, 18, 12, (250, 170, 150, 160))

    # Whiskers, perfectly tidy
    for wy, tilt in [(478, -14), (500, 0), (522, 14)]:
        cv.thick_line([(648, wy), (562, wy + tilt)], 5, (172, 128, 86))
        cv.thick_line([(776, wy), (862, wy + tilt)], 5, (172, 128, 86))

    # Bow tie at the throat
    cv.polygon(smooth([(712, 588), (648, 552), (648, 624)]), TEAL)
    cv.polygon(smooth([(712, 588), (776, 552), (776, 624)]), TEAL)
    cv.polygon(smooth([(712, 588), (660, 562), (660, 614)]), TEAL_D)
    cv.polygon(smooth([(712, 588), (764, 562), (764, 614)]), TEAL_D)
    cv.ellipse_box(694, 568, 730, 608, TEAL_D)

    # Halo, tilted just so, with a soft glow (fading alpha rings)
    for i in range(9):
        grow = 36 - 4 * i
        cv.ring(712, 230, 94 + grow * 0.6, 26 + grow * 0.35,
                17 + grow, GOLD + (10 + 7 * i,))
    cv.ring(712, 230, 94, 26, 17, GOLD)
    cv.ring(712, 230, 94, 26, 6, (255, 226, 140))

    # One innocent whistle note drifting from the mouth
    nx, ny = 918, 428
    cv.rot_ellipse(nx, ny, 20, 15, -20, INK)
    cv.thick_line([(nx + 18, ny - 6), (nx + 18, ny - 74)], 8, INK)
    cv.polygon(smooth([(nx + 18, ny - 74), (nx + 52, ny - 62),
                       (nx + 50, ny - 34), (nx + 18, ny - 44)]), INK)


def render():
    cv = Canvas(CREAM)

    # Wall: warm cream with subtle vertical panels
    for x in range(0, 1025, 128):
        cv.rect(x - 2, 0, x + 2, 800, CREAM_D)
    # Light rays from upper right (the lamp that casts the shadow)
    for x0 in (700, 860, 1000):
        cv.polygon([(x0, 0), (x0 + 130, 0), (x0 - 330, 800),
                    (x0 - 470, 800)], (255, 240, 190, 52))

    # Floor + baseboard
    cv.rect(0, 800, 1024, 1024, FLOOR)
    for y in (856, 920, 984):
        cv.rect(0, y - 2.5, 1024, y + 2.5, FLOOR_D)
    for x in (150, 430, 700, 940):
        cv.thick_line([(x, 800), (x - 60, 1024)], 5, FLOOR_D)
    cv.rect(0, 776, 1024, 802, (255, 248, 232))
    cv.rect(0, 773.5, 1024, 778.5, CREAM_D)

    draw_shadow_cat(cv)
    draw_shards(cv)
    draw_cat(cv)
    return cv


def downsample(planes):
    """Box-downsample SxS blocks; returns three 1024x1024 planes."""
    out = []
    half = (S * S) // 2
    div = S * S
    for plane in planes:
        res = bytearray(W * H)
        for oy in range(H):
            rows = [plane[(oy * S + k) * RW:(oy * S + k + 1) * RW]
                    for k in range(S)]
            cols = []
            for row in rows:
                for k in range(S):
                    cols.append(row[k::S])
            res[oy * W:(oy + 1) * W] = bytes(
                (sum(vals) + half) // div for vals in zip(*cols))
        out.append(res)
    return out


def write_png(path, planes):
    """Hand-rolled PNG encoder: 8-bit RGB, Sub filter, zlib level 9."""
    raw = bytearray()
    for y in range(H):
        row = bytearray(W * 3)
        for ch in range(3):
            row[ch::3] = planes[ch][y * W:(y + 1) * W]
        # Sub filter: each byte minus the byte 3 positions earlier.
        filt = bytearray(W * 3)
        filt[0:3] = row[0:3]
        filt[3:] = bytes((a - b) & 0xFF
                         for a, b in zip(row[3:], row[:-3]))
        raw.append(1)
        raw += filt

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    cv = render()
    planes = downsample(cv.planes)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), planes)


if __name__ == "__main__":
    main()
