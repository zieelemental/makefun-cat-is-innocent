#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A prim orange cat sits with a halo and bow tie, eyes serenely half-closed.
Its own huge shadow on the wall behind it re-enacts the crime -- rearing up
and swatting a vase -- while the real vase lies in shards on the floor.
Drawn entirely with Pillow shapes at 4x and downscaled; deterministic,
no external requests, no assets.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

S = 4                      # supersample factor
W = H = 1024
SS = W * S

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


def p(x, y):
    return (x * S, y * S)


def box(x0, y0, x1, y1):
    return [x0 * S, y0 * S, x1 * S, y1 * S]


def smooth(points, closed=True, samples=14):
    """Catmull-Rom spline through points (in 1024-space)."""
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
            out.append((x * S, y * S))
    if closed:
        out.append(out[0])
    return out


def thick_line(d, points, width, fill):
    """Polyline with round joints/caps. points in 1024-space."""
    pts = [p(x, y) for x, y in points]
    d.line(pts, fill=fill, width=int(width * S), joint="curve")
    r = width * S / 2
    for x, y in pts:
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def rot_ellipse(base, cx, cy, rx, ry, angle, fill):
    """Filled ellipse rotated by angle degrees, composited on base."""
    pad = int(max(rx, ry) * S) + 8
    layer = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse([pad - rx * S, pad - ry * S, pad + rx * S, pad + ry * S],
               fill=fill + (255,) if len(fill) == 3 else fill)
    layer = layer.rotate(angle, resample=Image.BICUBIC, expand=False)
    base.alpha_composite(layer, (int(cx * S - pad), int(cy * S - pad)))


def draw_shadow_cat(img):
    """The betraying shadow: same cat, mid-swat, huge on the wall."""
    layer = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = SHADOW + (255,)

    # Tail: big S-curve sweeping up behind the body (right side of shadow)
    tail = smooth([(465, 645), (545, 595), (560, 485), (515, 400),
                   (530, 322), (585, 285)], closed=False)
    d.line(tail, fill=c, width=int(52 * S), joint="curve")
    for x, y in (tail[0], tail[-1]):
        r = 26 * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)

    # Hind leg stretched back/down, foot planted
    thick_line(d, [(455, 620), (520, 700), (560, 770)], 64, c)
    rot_ellipse(layer, 568, 776, 46, 22, -8, c)
    d = ImageDraw.Draw(layer)
    # Hind leg bent under body
    thick_line(d, [(400, 640), (385, 725), (430, 775)], 66, c)
    rot_ellipse(layer, 448, 780, 44, 21, -4, c)
    d = ImageDraw.Draw(layer)

    # Body: diagonal pear, rearing up toward the vase at upper-left
    body = smooth([(330, 350), (430, 330), (505, 430), (510, 570),
                   (450, 675), (350, 680), (285, 590), (285, 450)])
    d.polygon(body, fill=c)

    # Raised foreleg reaching left/up to swat the vase
    thick_line(d, [(330, 420), (252, 368), (196, 336)], 56, c)
    # Paw with spread toes, just after the swat
    d.ellipse(box(160, 300, 228, 368), fill=c)
    for tx, ty in [(164, 310), (152, 336), (164, 362)]:
        d.ellipse(box(tx - 17, ty - 17, tx + 17, ty + 17), fill=c)


    # Head, turned toward the vase, ears up
    d.polygon(smooth([(268, 300), (252, 205), (330, 252)]), fill=c)   # ear L
    d.polygon(smooth([(372, 258), (420, 178), (438, 282)]), fill=c)   # ear R
    d.ellipse(box(252, 238, 448, 428), fill=c)
    # Muzzle bump toward vase
    rot_ellipse(layer, 268, 352, 52, 40, 18, c)
    d = ImageDraw.Draw(layer)

    # Falling vase silhouette, knocked clear of the paw and tipping over:
    # drawn upright on its own layer, then rotated hard.
    vase_layer = Image.new("RGBA", (int(460 * S), int(460 * S)), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vase_layer)
    vx, vy = 230, 238  # vase centre on its layer (1024-space units)
    def vp(x, y):
        return ((vx + x) * S, (vy + y) * S)
    body_pts = [vp(x, y) for x, y in
                [(-34, -78), (34, -78), (30, -34), (58, 6), (52, 66),
                 (24, 98), (-24, 98), (-52, 66), (-58, 6), (-30, -34)]]
    # smooth the body via the spline helper in layer space
    raw = [(-34, -78), (34, -78), (30, -34), (58, 6), (52, 66),
           (24, 98), (-24, 98), (-52, 66), (-58, 6), (-30, -34)]
    sp = smooth([(vx + x, vy + y) for x, y in raw])
    vd.polygon(sp, fill=c)
    vd.ellipse([(vx - 42) * S, (vy - 96) * S, (vx + 42) * S, (vy - 66) * S],
               fill=c)  # rim
    # Stems + flower heads bursting from the mouth
    for fx, fy, fr in [(-56, -142, 26), (0, -164, 30), (56, -136, 24)]:
        vd.line([vp(0, -84), vp(fx, fy + 10)], fill=c, width=int(12 * S))
        for k in range(5):  # petal cluster so it reads as a flower in silhouette
            a = math.radians(k * 72 - 90)
            px, py = vx + fx + fr * 0.62 * math.cos(a), vy + fy + fr * 0.62 * math.sin(a)
            vd.ellipse([(px - fr * 0.55) * S, (py - fr * 0.55) * S,
                        (px + fr * 0.55) * S, (py + fr * 0.55) * S], fill=c)
    vase_layer = vase_layer.rotate(34, resample=Image.BICUBIC, expand=True)
    layer.alpha_composite(vase_layer,
                          (int(158 * S - vase_layer.width / 2),
                           int(232 * S - vase_layer.height / 2)))
    d = ImageDraw.Draw(layer)
    # Motion ticks trailing the falling vase
    for mx, my, ang in [(58, 348, 55), (104, 374, 55), (152, 392, 55)]:
        a = math.radians(ang)
        thick_line(d, [(mx, my), (mx + 34 * math.cos(a), my + 34 * math.sin(a))],
                   11, c)

    # Soften slightly so it reads as a shadow, keep alpha strong
    layer = layer.filter(ImageFilter.GaussianBlur(2.2 * S))
    img.alpha_composite(layer)


def draw_shards(d):
    """The real, broken vase on the floor under the shadow."""
    # Puddle
    d.ellipse(box(52, 832, 420, 900), fill=WATER)
    d.ellipse(box(104, 846, 352, 890), fill=(178, 222, 238))
    # Shards: coral polygons with darker facet lines
    shards = [
        [(96, 852), (168, 824), (196, 862), (140, 880), (100, 874)],
        [(210, 838), (282, 820), (300, 856), (238, 872)],
        [(150, 884), (224, 868), (252, 896), (176, 906)],
        [(300, 862), (356, 848), (368, 878), (318, 890)],
        [(66, 884), (118, 872), (128, 898), (76, 904)],
    ]
    for sh in shards:
        d.polygon([p(x, y) for x, y in sh], fill=CORAL)
        d.line([p(*sh[0]), p(*sh[2])], fill=CORAL_D, width=int(5 * S))
    # Big curved belly shard, cream stripe still on it
    d.polygon(smooth([(196, 880), (214, 826), (268, 812), (292, 852),
                      (262, 884), (218, 892)]), fill=CORAL)
    thick_line(d, [(222, 884), (246, 824)], 10, CREAM_FUR)
    # Vase neck, intact-ish, lying on its side
    d.polygon(smooth([(330, 826), (392, 812), (404, 842), (352, 862),
                      (326, 850)]), fill=CORAL)
    d.ellipse(box(384, 810, 414, 850), fill=CORAL_D)
    # Spilled flowers: stems + heads
    thick_line(d, [(250, 856), (180, 838), (128, 846)], 9, GREEN)
    thick_line(d, [(262, 866), (206, 884), (160, 884)], 9, GREEN)
    thick_line(d, [(270, 850), (330, 830), (372, 836)], 9, GREEN)
    for fx, fy, col in [(116, 846, (244, 114, 160)), (148, 886, (250, 196, 60)),
                        (384, 836, (244, 114, 160))]:
        for k in range(5):
            a = math.radians(k * 72 - 90)
            px, py = fx + 17 * math.cos(a), fy + 17 * math.sin(a)
            d.ellipse(box(px - 15, py - 15, px + 15, py + 15), fill=col)
        d.ellipse(box(fx - 11, fy - 11, fx + 11, fy + 11), fill=(255, 243, 219))


def draw_cat(img):
    """The defendant: prim, haloed, bow-tied, eyes serenely half-closed."""
    d = ImageDraw.Draw(img)
    cx = 712  # cat centre x

    # Ground shadow + rug
    d.ellipse(box(500, 852, 940, 928), fill=(0, 0, 0, 60))
    d.ellipse(box(462, 832, 968, 942), fill=TEAL)
    d.ellipse(box(502, 848, 928, 928), fill=TEAL_D)
    d.ellipse(box(544, 862, 886, 916), fill=TEAL)

    # Tail curling neatly around the front, striped, tip up
    tail = smooth([(858, 800), (905, 858), (855, 905), (730, 918),
                   (612, 905), (565, 868)], closed=False)
    d.line(tail, fill=ORANGE_D, width=int(64 * S), joint="curve")
    d.line(tail, fill=ORANGE, width=int(54 * S), joint="curve")
    for x, y in (tail[0], tail[-1]):
        r = 28 * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=ORANGE)
    # Tail stripes (short arcs across the tail)
    for tx, ty, ang in [(888, 845, 40), (800, 898, 80), (680, 908, 95),
                        (592, 888, 130)]:
        a = math.radians(ang)
        thick_line(d, [(tx - 24 * math.cos(a), ty - 24 * math.sin(a)),
                       (tx + 24 * math.cos(a), ty + 24 * math.sin(a))],
                   15, ORANGE_D)

    # Body: upright pear
    body = smooth([(cx, 470), (800, 520), (855, 660), (848, 810),
                   (770, 882), (650, 882), (575, 810), (568, 655),
                   (622, 520)])
    d.polygon(body, fill=ORANGE)
    # Haunches
    rot_ellipse(img, 600, 790, 78, 105, 18, ORANGE)
    rot_ellipse(img, 824, 790, 78, 105, -18, ORANGE)
    d = ImageDraw.Draw(img)
    # Cream chest/belly
    belly = smooth([(cx, 545), (775, 610), (782, 750), (740, 855),
                    (682, 855), (642, 750), (650, 610)])
    d.polygon(belly, fill=CREAM_FUR)
    # Side stripes
    for sx, sy, ang in [(592, 640, 25), (588, 705, 15), (832, 640, -25),
                        (836, 705, -15)]:
        a = math.radians(ang)
        thick_line(d, [(sx - 30 * math.cos(a), sy - 30 * math.sin(a)),
                       (sx + 30 * math.cos(a), sy + 30 * math.sin(a))],
                   16, ORANGE_D)

    # Front legs: straight, together, paws side by side -- very proper
    for lx in (668, 728):
        d.rounded_rectangle(box(lx, 700, lx + 52, 880), radius=int(24 * S),
                            fill=ORANGE)
        d.rounded_rectangle(box(lx, 700, lx + 52, 880), radius=int(24 * S),
                            outline=ORANGE_D, width=int(5 * S))
    for px in (694, 754):
        d.ellipse(box(px - 40, 852, px + 40, 898), fill=ORANGE_L)
        for toe in (-16, 0, 16):
            d.line([p(px + toe, 866), p(px + toe, 888)], fill=ORANGE_D,
                   width=int(5 * S))
    # Hind paws peeking out
    for px in (596, 828):
        d.ellipse(box(px - 52, 848, px + 52, 900), fill=ORANGE)
        for toe in (-22, 0, 22):
            d.line([p(px + toe, 864), p(px + toe, 888)], fill=ORANGE_D,
                   width=int(5 * S))

    # Ears
    d.polygon(smooth([(596, 392), (578, 268), (688, 330)]), fill=ORANGE)
    d.polygon(smooth([(828, 392), (846, 268), (736, 330)]), fill=ORANGE)
    d.polygon(smooth([(610, 368), (602, 300), (662, 338)]), fill=PINK)
    d.polygon(smooth([(814, 368), (822, 300), (762, 338)]), fill=PINK)

    # Head: big round, chin up
    d.ellipse(box(572, 300, 852, 580), fill=ORANGE)
    # Forehead stripes
    for sx in (668, 712, 756):
        thick_line(d, [(sx, 318), (sx, 362)], 15, ORANGE_D)
    # Cheek stripes
    thick_line(d, [(584, 452), (632, 462)], 14, ORANGE_D)
    thick_line(d, [(840, 452), (792, 462)], 14, ORANGE_D)

    # Muzzle
    rot_ellipse(img, 712, 512, 96, 62, 0, CREAM_FUR)
    d = ImageDraw.Draw(img)
    # Nose + smug little mouth, pursed as if whistling innocently
    d.polygon(smooth([(694, 486), (730, 486), (712, 508)]), fill=PINK)
    d.arc(box(676, 496, 712, 534), start=20, end=150, fill=INK,
          width=int(7 * S))
    d.arc(box(712, 496, 748, 534), start=30, end=160, fill=INK,
          width=int(7 * S))

    # Eyes: serenely half-closed arcs, brows raised high -- pure innocence
    for ex in (648, 776):
        d.arc(box(ex - 42, 408, ex + 42, 472), start=15, end=165, fill=INK,
              width=int(11 * S))
        # eyelid line above
        d.arc(box(ex - 44, 396, ex + 44, 458), start=25, end=155,
              fill=ORANGE_D, width=int(7 * S))
        # raised brow
        d.arc(box(ex - 40, 362, ex + 40, 410), start=200, end=340, fill=INK,
              width=int(8 * S))
    # Blush
    rot_ellipse(img, 612, 492, 34, 18, -12, (250, 170, 150, 160))
    rot_ellipse(img, 812, 492, 34, 18, 12, (250, 170, 150, 160))
    d = ImageDraw.Draw(img)

    # Whiskers, perfectly tidy
    for wy, tilt in [(478, -14), (500, 0), (522, 14)]:
        thick_line(d, [(648, wy), (562, wy + tilt)], 5, (172, 128, 86))
        thick_line(d, [(776, wy), (862, wy + tilt)], 5, (172, 128, 86))

    # Bow tie at the throat
    d.polygon(smooth([(712, 588), (648, 552), (648, 624)]), fill=TEAL)
    d.polygon(smooth([(712, 588), (776, 552), (776, 624)]), fill=TEAL)
    d.polygon(smooth([(712, 588), (660, 562), (660, 614)]), fill=TEAL_D)
    d.polygon(smooth([(712, 588), (764, 562), (764, 614)]), fill=TEAL_D)
    d.ellipse(box(694, 568, 730, 608), fill=TEAL_D)

    # Halo, tilted just so, with a soft glow
    glow = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(box(612, 196, 812, 262), outline=GOLD + (140,),
               width=int(34 * S))
    glow = glow.filter(ImageFilter.GaussianBlur(14 * S))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)
    d.ellipse(box(618, 204, 806, 256), outline=GOLD, width=int(17 * S))
    d.ellipse(box(618, 204, 806, 256), outline=(255, 226, 140),
              width=int(6 * S))

    # One innocent whistle note drifting from the mouth
    nx, ny = 918, 428
    rot_ellipse(img, nx, ny, 20, 15, -20, INK)
    d = ImageDraw.Draw(img)
    thick_line(d, [(nx + 18, ny - 6), (nx + 18, ny - 74)], 8, INK)
    d.polygon(smooth([(nx + 18, ny - 74), (nx + 52, ny - 62),
                      (nx + 50, ny - 34), (nx + 18, ny - 44)]), fill=INK)


def main():
    img = Image.new("RGBA", (SS, SS), CREAM + (255,))
    d = ImageDraw.Draw(img)

    # Wall: warm cream with subtle vertical panels
    for x in range(0, 1025, 128):
        d.line([p(x, 0), p(x, 800)], fill=CREAM_D, width=int(4 * S))
    # Light rays from upper right (the lamp that casts the shadow)
    rays = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for x0 in (700, 860, 1000):
        rd.polygon([p(x0, 0), p(x0 + 130, 0), p(x0 - 330, 800),
                    p(x0 - 470, 800)], fill=(255, 240, 190, 52))
    img.alpha_composite(rays)
    d = ImageDraw.Draw(img)

    # Floor + baseboard
    d.rectangle(box(0, 800, 1024, 1024), fill=FLOOR)
    for y in (856, 920, 984):
        d.line([p(0, y), p(1024, y)], fill=FLOOR_D, width=int(5 * S))
    for x in (150, 430, 700, 940):
        d.line([p(x, 800), p(x - 60, 1024)], fill=FLOOR_D, width=int(5 * S))
    d.rectangle(box(0, 776, 1024, 802), fill=(255, 248, 232))
    d.line([p(0, 776), p(1024, 776)], fill=CREAM_D, width=int(5 * S))

    draw_shadow_cat(img)
    d = ImageDraw.Draw(img)
    draw_shards(d)
    draw_cat(img)

    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out.save(os.path.join(out_dir, "entry.png"), "PNG", optimize=True)


if __name__ == "__main__":
    main()
