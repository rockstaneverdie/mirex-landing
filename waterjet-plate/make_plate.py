#!/usr/bin/env python3
"""
Генератор DXF для гидроабразивной резки: крипто-бэкап табличка (сопло 1.1 мм).

Запуск:  python3 make_plate.py   ->  mirex_crypto_plate.dxf

Слои:  OUTER_CUT - контур пластины (R4) и монтажное отверстие O4.5
       INNER_CUT - все внутренние сквозные вырезы (стенсил-шрифт, логотипы,
                   угловые засечки полей, разделители)
Только замкнутые LWPOLYLINE, TEXT/MTEXT не используются.
"""
import math
import os
import sys

import ezdxf
import numpy as np
from ezdxf import units
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from svgpathtools import parse_path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stencil_font as F  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DXF = os.path.join(HERE, "mirex_crypto_plate.dxf")

# ------------------------------------------------------------------ параметры
S = F.S                     # ширина реза-штриха 1.5 (сопло 1.1)
PR = 4.0                    # скругление углов пластины
HOLE_D, HOLE_INSET = 4.5, 6.0
M = 12.0                    # поля содержимого
CW = 200.0                  # ширина содержимого
PW = CW + 2 * M             # ширина пластины
CLR = 3.0                   # зазор между строками
BLK = 9.0                   # зазор между блоками
LH = 26.0                   # высота логотипов
TS = 1.25                   # масштаб заголовков
X0, X1 = M, M + CW
MATRIX_ROWS = 5


# ------------------------------------------------------------------ текст
def place_text(s, x, yb, sc=1.0):
    out, cx = [], x
    for i, ch in enumerate(s):
        if ch == " ":
            cx += F.SPACE * sc
            continue
        g = F.G[ch]
        out.append(affinity.translate(affinity.scale(g.geom, sc, sc, origin=(0, 0)), cx, yb))
        cx += g.w * sc
        if i < len(s) - 1 and s[i + 1] != " ":
            cx += F.GAP * sc
    return out, cx - x


def bounds_of(geoms):
    return unary_union(geoms).bounds


# ------------------------------------------------------------------ засечки и линии
def L_corner(x, y, sx, sy, aH, aV, t=S):
    hh = box(min(x, x + sx * aH), min(y, y + sy * t), max(x, x + sx * aH), max(y, y + sy * t))
    vv = box(min(x, x + sx * t), min(y, y + sy * aV), max(x, x + sx * t), max(y, y + sy * aV))
    return unary_union([hh, vv])


def bracket_frame(x0, y0, x1, y1, aH, aV):
    return [L_corner(x0, y0, 1, 1, aH, aV), L_corner(x1, y0, -1, 1, aH, aV),
            L_corner(x0, y1, 1, -1, aH, aV), L_corner(x1, y1, -1, -1, aH, aV)]


def dashed_rule(xa, xb, y, dash=20.0, gap=3.0, t=S):
    out, x = [], xa
    while x + 4.0 <= xb:
        e = min(x + dash, xb)
        if e - x >= 4.0:
            out.append(box(x, y - t / 2, e, y + t / 2))
        x = e + gap
    return out


# ------------------------------------------------------------------ логотипы (векторные силуэты)
APPLE = ("M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 "
         "9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 "
         "3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-"
         "3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 "
         "1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338"
         "-1.273 3.714 1.338.104 2.715-.688 3.559-1.701")
GOOGLE = ("M12.48 10.92v3.28h7.84c-.24 1.84-.853 3.187-1.787 4.133-1.147 1.147-2.933 2.4-6.053 2.4-4.827 0-"
          "8.6-3.893-8.6-8.72s3.773-8.72 8.6-8.72c2.6 0 4.507 1.027 5.907 2.347l2.307-2.307C18.747 1.44 16.133 0 "
          "12.48 0 5.867 0 .307 5.387.307 12s5.56 12 12.173 12c3.573 0 6.267-1.173 8.373-3.36 2.16-2.16 2.84-"
          "5.213 2.84-7.667 0-.76-.053-1.467-.173-2.053H12.48z")


def svg_polys(d):
    out = []
    for sub in parse_path(d).continuous_subpaths():
        pts = []
        for seg in sub:
            n = 2 if seg.__class__.__name__ == "Line" else 40
            for t in np.linspace(0, 1, n, endpoint=False):
                z = seg.point(t)
                pts.append((z.real, -z.imag))
        out.append(Polygon(pts).buffer(0))
    return out


def apple_logo(x, y, height, gap_min=3.0):
    """Яблоко с укусом; листик сдвинут вверх до перемычки >= gap_min мм."""
    body, leaf = svg_polys(APPLE)
    bb = body.bounds
    for k in range(0, 300):
        lf = affinity.translate(leaf, 0, k * 0.05)
        sc = height / (lf.bounds[3] - bb[1])
        if body.distance(lf) * sc >= gap_min:
            break
    res = []
    for p in (body, lf):
        p = affinity.translate(p, -bb[0], -bb[1])
        p = affinity.scale(p, sc, sc, origin=(0, 0))
        res.append(affinity.translate(p, x, y).simplify(0.01))
    return res, (bb[2] - bb[0]) * sc


def google_logo(x, y, height, bridge=F.BR):
    """Монолинейная 'G' с тремя трафаретными перемычками (4 цвета оригинала).
    x - левый край, y - низ; возвращает (полигоны, ширина)."""
    g = svg_polys(GOOGLE)[0]
    bb = g.bounds
    sc = height / (bb[3] - bb[1])
    cxu, cyu = 12.48, -12.0                       # центр окружности в исходных координатах
    g = affinity.scale(affinity.translate(g, -cxu, -cyu), sc, sc, origin=(0, 0))
    r_in, r_out = 8.5 * sc, 12.0 * sc
    for ang in (148, 212, 318):
        cut = box(r_in - 2.0, -bridge / 2, r_out + 2.0, bridge / 2)
        g = g.difference(affinity.rotate(cut, ang, origin=(0, 0)))
    left = (bb[0] - cxu) * sc
    g = affinity.translate(g, x - left, y + height / 2)
    polys = list(g.geoms) if hasattr(g, "geoms") else [g]
    return [p.simplify(0.01) for p in polys], (bb[2] - bb[0]) * sc


# ------------------------------------------------------------------ матрица
def matrix_rows(chars, width, nrows):
    n = len(chars)
    w = [F.G[c].w for c in chars]
    pre = [0.0]
    for v in w:
        pre.append(pre[-1] + v)

    def row_len(i, j):
        return pre[j] - pre[i] + (j - i - 1) * F.GAP

    INF = 1e18
    best = [[INF] * (n + 1) for _ in range(nrows + 1)]
    prev = [[-1] * (n + 1) for _ in range(nrows + 1)]
    best[0][0] = 0.0
    for r in range(1, nrows + 1):
        for j in range(1, n + 1):
            for i in range(0, j):
                if best[r - 1][i] >= INF:
                    continue
                L = row_len(i, j)
                if L > width:
                    continue
                cost = best[r - 1][i] + (width - L) ** 2
                if cost < best[r][j]:
                    best[r][j], prev[r][j] = cost, i
    assert best[nrows][n] < INF, "матрица не помещается"
    cuts, j = [], n
    for r in range(nrows, 0, -1):
        i = prev[r][j]
        cuts.append((i, j))
        j = i
    return list(reversed(cuts))


def justify_row(chars, x0, x1, yb):
    tot = sum(F.G[c].w for c in chars)
    gap = (x1 - x0 - tot) / (len(chars) - 1)
    assert gap >= F.GAP - 1e-9
    out, x = [], x0
    for c in chars:
        out.append(affinity.translate(F.G[c].geom, x, yb))
        x += F.G[c].w + gap
    return out, gap


def row_offset_needed(top_geoms, bot_geoms, clear):
    ua, ub = unary_union(top_geoms), unary_union(bot_geoms)
    lo, hi = 0.0, 60.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if ua.distance(affinity.translate(ub, 0, -mid)) >= clear:
            hi = mid
        else:
            lo = mid
    return hi


# ------------------------------------------------------------------ сборка
def build():
    items = []                 # (имя, геометрии) в системе y вниз от 0
    y = [0.0]

    def place_row(name, make, gap=CLR):
        probe = bounds_of(make(0.0))
        yb = (y[0] - gap if items else y[0]) - probe[3]
        geoms = make(yb)
        y[0] = bounds_of(geoms)[1]
        items.append((name, geoms))

    def header(name, logo, title, idx, gap):
        def make(yb):
            lg, lw = logo(yb)
            tcap = F.CAP * TS
            tbase = yb + (LH - tcap) / 2
            tx = X0 + lw + 9.0
            tt, tw = place_text(title, tx, tbase, TS)
            ii, iw = place_text(idx, 0, tbase, TS)
            ii = [affinity.translate(g, X1 - iw, 0) for g in ii]
            rule = dashed_rule(tx + tw + 8.0, X1 - iw - 8.0, yb + LH / 2)
            return lg + tt + ii + rule
        place_row(name, make, gap=gap)

    # ---- блок 1 : Apple iCLOUD
    header("hdr1", lambda yb: apple_logo(X0, yb, LH), "iCLOUD", "01", 0)
    place_row("email1", lambda yb: place_text("rockstaneverdie", X0, yb)[0])
    place_row("email2", lambda yb: place_text("@icloud.com", X0, yb)[0])

    FH = 12.0
    gap_slots = 8.0
    sw = (CW - 6 * gap_slots) / 7

    def keyrow(yb):
        out = []
        for k in range(7):
            sx0 = X0 + k * (sw + gap_slots)
            out += bracket_frame(sx0, yb, sx0 + sw, yb + FH, 6.0, 4.5)
            if k < 6:
                dx = sx0 + sw + gap_slots / 2
                out.append(box(dx - 1.5, yb + FH / 2 - S / 2, dx + 1.5, yb + FH / 2 + S / 2))
        return out

    place_row("key", keyrow)

    # ---- блок 2 : GOOGLE
    header("hdr2", lambda yb: google_logo(X0, yb, LH), "GOOGLE", "02", BLK)

    lab1w = F.text_width("EMAIL / ID")
    fx0 = X0 + lab1w + 9.0

    def rowE(yb):
        out = place_text("EMAIL / ID", X0, yb + (FH - F.CAP) / 2)[0]
        out += bracket_frame(fx0, yb, X1, yb + FH, 7.0, 4.5)
        return out

    place_row("rowE", rowE)
    place_row("label2", lambda yb: place_text("RECOVERY / 8-DIGIT", X0, yb)[0])
    place_row("field2", lambda yb: bracket_frame(X0, yb, X1, yb + FH, 7.0, 4.5))

    # ---- блок 3 : матрица (шапка-разделитель + строки)
    def hdr3(yb):
        ii, iw = place_text("03", 0, yb, TS)
        ii = [affinity.translate(g, X1 - iw, 0) for g in ii]
        return ii + dashed_rule(X0, X1 - iw - 8.0, yb + F.CAP * TS / 2)

    place_row("hdr3", hdr3, gap=BLK)

    up = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    lo = "abcdefghijklmnopqrstuvwxyz"
    dg = "0123456789"
    sy = "!@#$%^&*()-_+=?.,"
    seq = up + lo + dg + sy
    spans = matrix_rows(seq, CW, MATRIX_ROWS)
    rows_txt = [seq[i:j] for i, j in spans]
    rows0 = [justify_row(t, X0, X1, 0.0)[0] for t in rows_txt]
    pitch = max(row_offset_needed(a, b, 3.0) for a, b in zip(rows0[:-1], rows0[1:]))
    yb0 = (y[0] - CLR - 3.0) - unary_union(rows0[0]).bounds[3]
    gaps = []
    for k, t in enumerate(rows_txt):
        gs, gp = justify_row(t, X0, X1, yb0 - k * pitch)
        items.append((f"matrix{k}", gs))
        gaps.append(gp)

    y_bottom = min(bounds_of(g)[1] for _, g in items)
    top_y = max(bounds_of(g)[3] for _, g in items)
    PH = (top_y - y_bottom) + 2 * M
    shift = -y_bottom + M
    cuts = []
    for name, geoms in items:
        for g in geoms:
            cuts.append((name, affinity.translate(g, 0, shift)))

    # угловые метки пластины (3 угла; в 4-м - монтажное отверстие)
    arm, inset = 7.0, 4.0
    for (cx, cy, sx, sy) in [(PW - inset, PH - inset, -1, -1), (inset, inset, 1, 1),
                             (PW - inset, inset, -1, 1)]:
        cuts.append(("cornermark", L_corner(cx, cy, sx, sy, arm, arm)))

    return cuts, dict(PH=PH, rows=rows_txt, pitch=pitch, matrix_gaps=gaps)


# ------------------------------------------------------------------ вывод в DXF
def explode(geom):
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    out = []
    for g in geom.geoms:
        out += explode(g)
    return out


def clean_polys(cuts):
    polys = []
    for name, g in cuts:
        for p in explode(g):
            if p.area < 0.05:
                continue
            p = p.simplify(0.004, preserve_topology=True)
            ring = [(round(x, 3), round(y, 3)) for x, y in p.exterior.coords[:-1]]
            q = Polygon(ring)
            if not q.is_valid:
                q = q.buffer(0)
            for qq in explode(q):
                polys.append((name, qq))
    return polys


def fill_thin_metal(polys, PH, web=1.5, min_area=0.14, rounds=4):
    """Острые клинья и тонкие язычки металла уже web мм заливаются вырезом
    (морфологическое раскрытие металла радиусом web/2)."""
    r = web / 2 - 0.002
    voids = unary_union([p for _, p in polys])
    region = box(2.0, 2.0, PW - 2.0, PH - 2.0)          # только внутренняя область пластины
    hole = Point(HOLE_INSET, PH - HOLE_INSET).buffer(HOLE_D / 2 + 3.0)
    keep = box(M - 2.0, M - 2.0, PW - M + 2.0, PH - M + 2.0)   # правим только зону содержимого
    total = 0
    for _ in range(rounds):
        metal = region.difference(voids).difference(hole)
        opened = metal.buffer(-r, join_style=2, mitre_limit=2).buffer(r, join_style=2, mitre_limit=2)
        thin = metal.difference(opened)
        fills = [t.buffer(0.02) for t in explode(thin)
                 if min_area < t.area < 8.0 and keep.contains(t)]
        if not fills:
            break
        total += len(fills)
        voids = unary_union([voids] + fills)
    out = []
    for q in explode(voids):
        out.append(("v", q))
    return out, total


def write_dxf(polys, PH, path):
    doc = ezdxf.new("R2010", setup=False)
    doc.units = units.MM
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 3
    doc.layers.add("OUTER_CUT", color=1)
    doc.layers.add("INNER_CUT", color=5)
    msp = doc.modelspace()
    b = math.tan(math.radians(90) / 4)
    pts = [(PR, 0, 0), (PW - PR, 0, b), (PW, PR, 0), (PW, PH - PR, b), (PW - PR, PH, 0),
           (PR, PH, b), (0, PH - PR, 0), (0, PR, b)]
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": "OUTER_CUT"})
    cx, cy = HOLE_INSET, PH - HOLE_INSET
    r = HOLE_D / 2
    msp.add_lwpolyline([(cx - r, cy, 1.0), (cx + r, cy, 1.0)], format="xyb", close=True,
                       dxfattribs={"layer": "OUTER_CUT"})
    for name, p in polys:
        ring = list(p.exterior.coords)[:-1]
        if not p.exterior.is_ccw:
            ring.reverse()
        msp.add_lwpolyline([(round(x, 3), round(y, 3)) for x, y in ring], close=True,
                           dxfattribs={"layer": "INNER_CUT"})
    doc.header["$EXTMIN"] = (0, 0, 0)
    doc.header["$EXTMAX"] = (PW, PH, 0)
    doc.header["$LIMMIN"] = (0, 0)
    doc.header["$LIMMAX"] = (PW, PH)
    from ezdxf import zoom
    zoom.extents(msp)
    for nm in ("Defpoints", "DEFPOINTS"):
        try:
            doc.layers.remove(nm)
        except Exception:
            pass
    doc.saveas(path)


def main():
    cuts, info = build()
    polys = clean_polys(cuts)
    polys, nfill = fill_thin_metal(polys, info["PH"])
    polys = clean_polys(polys)
    write_dxf(polys, info["PH"], OUT_DXF)
    print(f"filled thin metal spots: {nfill}")
    print(f"plate {PW:.1f} x {info['PH']:.1f} mm, polygons: {len(polys)}, row pitch {info['pitch']:.2f}")
    print("matrix rows:", [len(r) for r in info["rows"]], " gaps:", [round(g, 2) for g in info["matrix_gaps"]])


if __name__ == "__main__":
    main()
