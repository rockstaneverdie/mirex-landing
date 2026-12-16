#!/usr/bin/env python3
"""
Генератор DXF для гидроабразивной резки: крипто-бэкап табличка 130 x 85 мм.

Запуск:  python3 make_plate.py            -> mirex_crypto_plate_130x85.dxf
         (+ preview PNG и report.txt рядом)

Слои:  OUTER_CUT  - контур пластины (R4) и монтажное отверстие O4.5
       INNER_CUT  - все внутренние сквозные вырезы (стенсил-шрифт, логотипы,
                    угловые засечки полей, разделители)
Только LWPOLYLINE (замкнутые), TEXT/MTEXT не используются.
"""
import math
import os
import sys

import ezdxf
from ezdxf import units
from shapely import affinity
from shapely.geometry import Point, Polygon, MultiPolygon, box, LineString
from shapely.ops import unary_union
from shapely.strtree import STRtree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stencil_font as F  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DXF = os.path.join(HERE, "mirex_crypto_plate_130x85.dxf")
OUT_PNG = os.path.join(HERE, "mirex_crypto_plate_130x85_preview.png")
OUT_REP = os.path.join(HERE, "report.txt")

# ------------------------------------------------------------------ геометрия пластины
PW, PH, PR = 130.0, 85.0, 4.0
HOLE_D, HOLE_INSET = 4.5, 6.0
HOLE_C = (HOLE_INSET, PH - HOLE_INSET)

X0, X1 = 3.9, 126.1          # рабочая ширина строк
CLR = 1.62                   # зазор между строками (>= 1.5)
Y_TOP = 82.4
HB = 6.4                     # высота шапки блока (логотип)
TITLE_SC = 1.1               # масштаб заголовков (cap = 5.5)
S = F.S


def plate_polygon(n=48):
    pts = []
    for cx, cy, a0 in [(PW - PR, PR, -90), (PW - PR, PH - PR, 0),
                       (PR, PH - PR, 90), (PR, PR, 180)]:
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + PR * math.cos(a), cy + PR * math.sin(a)))
    return Polygon(pts)


PLATE = plate_polygon()
HOLE = Point(*HOLE_C).buffer(HOLE_D / 2, quad_segs=32)


# ------------------------------------------------------------------ текст
def place_text(s, x, yb, sc=1.0):
    """Возвращает (список геометрий, ширина)."""
    out = []
    cx = x
    for i, ch in enumerate(s):
        if ch == " ":
            cx += F.SPACE * sc
            continue
        g = F.G[ch]
        geom = affinity.scale(g.geom, sc, sc, origin=(0, 0))
        out.append(affinity.translate(geom, cx, yb))
        cx += g.w * sc
        if i < len(s) - 1 and s[i + 1] != " ":
            cx += F.GAP * sc
    return out, cx - x


def text_w(s, sc=1.0):
    return F.text_width(s, sc)


# ------------------------------------------------------------------ угловые засечки
def L_corner(x, y, sx, sy, aH, aV, t=S):
    """L-образная засечка с углом в (x,y); sx,sy = +-1 направление внутрь поля."""
    h = box(min(x, x + sx * aH), min(y, y + sy * t), max(x, x + sx * aH), max(y, y + sy * t))
    v = box(min(x, x + sx * t), min(y, y + sy * aV), max(x, x + sx * t), max(y, y + sy * aV))
    return unary_union([h, v])


def bracket_frame(x0, y0, x1, y1, aH, aV):
    return [L_corner(x0, y0, 1, 1, aH, aV), L_corner(x1, y0, -1, 1, aH, aV),
            L_corner(x0, y1, 1, -1, aH, aV), L_corner(x1, y1, -1, -1, aH, aV)]


def dashed_rule(xa, xb, y, dash=12.0, gap=2.4, t=S):
    out = []
    x = xa
    while x + 3.0 <= xb:
        e = min(x + dash, xb)
        out.append(box(x, y - t / 2, e, y + t / 2))
        x = e + gap
    return out


# ------------------------------------------------------------------ логотип Apple
def apple_logo(x, y, height):
    """Силуэт яблока с укусом; листик отделён перемычкой >= 1.65 мм."""
    def circ(cx, cy, r):
        return Point(cx, cy).buffer(r, quad_segs=20)
    body = unary_union([circ(-1.05, 0.55, 1.55), circ(1.05, 0.55, 1.55),
                        circ(-0.85, -0.75, 1.65), circ(0.85, -0.75, 1.65)]).convex_hull
    body = body.difference(circ(0, 2.35, 0.85))          # впадина сверху
    body = body.difference(circ(0, -2.75, 0.5))          # выемка снизу
    body = body.difference(circ(2.55, 0.85, 0.95))       # укус
    best = None
    for dx in [0.2 + 0.1 * q for q in range(0, 18)]:
        for k in range(0, 90):
            dy = 2.6 + k * 0.05
            leaf = Point(0, 0).buffer(1.0, quad_segs=20)
            leaf = affinity.scale(leaf, 0.95, 0.40)
            leaf = affinity.rotate(leaf, 38, origin=(0, 0))
            leaf = affinity.translate(leaf, dx, dy)
            hgt = leaf.bounds[3] - body.bounds[1]
            sc = height / hgt
            if body.distance(leaf) * sc >= 1.7:
                if best is None or sc > best[1]:
                    best = (leaf, sc)
                break
    leaf, sc = best
    parts = [body, leaf]
    minx, miny = body.bounds[0], body.bounds[1]
    res = []
    for p in parts:
        p = affinity.translate(p, -minx, -miny)
        p = affinity.scale(p, sc, sc, origin=(0, 0))
        p = affinity.translate(p, x, y)
        res.append(p.simplify(0.004))
    width = (body.bounds[2] - body.bounds[0]) * sc
    return res, width


# ------------------------------------------------------------------ логотип Google "G"
def google_logo(cx, cy, d):
    """Монолинейная "G": кольцо 1.15 мм, планка 0.9 мм, две перемычки 1.65 мм
    (стенсил-версия четырёх цветов логотипа)."""
    R = d / 2
    r = R - 1.15
    bt = 0.45                                           # половина толщины планки
    ring = Point(0, 0).buffer(R, quad_segs=40).difference(Point(0, 0).buffer(r, quad_segs=40))
    ring = ring.difference(box(0.0, bt, R + 1, bt + 1.65))    # "рот" G шириной 1.65
    bar = box(0.0, -bt, R, bt)
    g = unary_union([ring, bar])
    for ang in (180, 292):
        cut = box(r - 0.5, -0.825, R + 0.6, 0.825)
        cut = affinity.rotate(cut, ang, origin=(0, 0))
        g = g.difference(cut)
    g = affinity.translate(g, cx, cy)
    polys = list(g.geoms) if hasattr(g, "geoms") else [g]
    return [p.simplify(0.004) for p in polys]


# ------------------------------------------------------------------ матрица символов
def matrix_rows(chars, width, nrows):
    """DP-разбиение последовательности на nrows строк с ровными остатками."""
    n = len(chars)
    w = [F.G[c].w for c in chars]
    pre = [0.0]
    for v in w:
        pre.append(pre[-1] + v)

    def row_len(i, j):  # символы i..j-1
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
                slack = width - L
                cost = best[r - 1][i] + slack ** 2
                if cost < best[r][j]:
                    best[r][j] = cost
                    prev[r][j] = i
    assert best[nrows][n] < INF, "матрица не помещается в заданную ширину"
    cuts = []
    j = n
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


def min_row_pitch(rows_geoms, clear):
    """Минимальный равномерный шаг строк, при котором расстояния >= clear."""
    need = 0.0
    for a, b in zip(rows_geoms[:-1], rows_geoms[1:]):
        ua, ub = unary_union(a), unary_union(b)
        lo, hi = 0.0, 20.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if ua.distance(affinity.translate(ub, 0, -mid)) >= clear:
                hi = mid
            else:
                lo = mid
        need = max(need, hi)
    return need


# ------------------------------------------------------------------ сборка чертежа
def build():
    cuts = []                                 # (имя, геометрия)
    info = {}

    def add(name, geoms):
        for g in geoms:
            cuts.append((name, g))

    # --- Блок 1: Apple iCLOUD -------------------------------------------------
    hb_bot = Y_TOP - HB
    ap, apw = apple_logo(12.4, hb_bot, HB)
    add("apple_logo", ap)
    tx0 = 12.4 + apw + 3.2
    title_yb = hb_bot
    g, tw = place_text("iCLOUD", tx0, title_yb, TITLE_SC)
    add("title_icloud", g)
    # технический разделитель блока + индекс
    idx_g, idx_w = place_text("01", X1 - 0, title_yb + (5.5 - 5.0) / 2, 1.0)
    idx_g = [affinity.translate(q, -idx_w, 0) for q in idx_g]
    add("idx01", idx_g)
    rule_y = title_yb + 5.5 / 2
    add("rule1", dashed_rule(tx0 + tw + 2.8, X1 - idx_w - 2.8, rule_y))

    # email (минимальная ширина строки подгоняется под X0..X1)
    email = "rockstaneverdie@icloud.com"
    ew = text_w(email)
    yE = hb_bot - CLR - 5.95
    ex = X0 + (X1 - X0 - ew) / 2
    g, _ = place_text(email, ex, yE, 1.0)
    add("email", g)
    info["email_w"] = ew

    # поле Recovery Key: 7 групп по 4 знака (угловые засечки + тире)
    KH = 4.6
    key_top = yE - 0.85 - CLR
    key_bot = key_top - KH
    gap_slots = 5.4
    sw = ((X1 - X0) - 6 * gap_slots) / 7
    for k in range(7):
        sx0 = X0 + k * (sw + gap_slots)
        add(f"key{k}", bracket_frame(sx0, key_bot, sx0 + sw, key_top, 2.6, 1.5))
        if k < 6:
            dx = sx0 + sw + gap_slots / 2
            add(f"keydash{k}", [box(dx - 1.0, (key_top + key_bot) / 2 - S / 2,
                                    dx + 1.0, (key_top + key_bot) / 2 + S / 2)])

    # --- Блок 2: GOOGLE ---------------------------------------------------------
    hb2_top = key_bot - 1.7
    hb2_bot = hb2_top - HB
    gl = google_logo(12.4 + HB / 2, hb2_bot + HB / 2, HB)
    add("google_logo", gl)
    tx0b = 12.4 + HB + 3.2
    g, tw2 = place_text("GOOGLE", tx0b, hb2_bot, TITLE_SC)
    add("title_google", g)
    idx_g, idx_w = place_text("02", X1, hb2_bot + (5.5 - 5.0) / 2, 1.0)
    idx_g = [affinity.translate(q, -idx_w, 0) for q in idx_g]
    add("idx02", idx_g)
    add("rule2", dashed_rule(tx0b + tw2 + 2.8, X1 - idx_w - 2.8, hb2_bot + 5.5 / 2))

    # EMAIL / ID : подпись слева, поле справа
    yL1 = hb2_bot - CLR - 5.0
    lab1 = "EMAIL / ID"
    g, lw1 = place_text(lab1, X0, yL1, 1.0)
    add("label_email", g)
    fx0 = X0 + lw1 + 4.0
    add("field_email", bracket_frame(fx0, yL1 + 0.2, X1, yL1 + 0.2 + KH, 4.0, 1.5))

    # RECOVERY / 8-DIGIT : подпись над полем
    yL2 = yL1 - CLR - 5.0
    g, lw2 = place_text("RECOVERY / 8-DIGIT", X0, yL2, 1.0)
    add("label_recovery", g)
    f2_top = yL2 - CLR
    f2_bot = f2_top - KH
    add("field_recovery", bracket_frame(X0, f2_bot, X1, f2_top, 6.0, 1.5))

    # --- Блок 3: матрица -----------------------------------------------------
    up = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    lo = "abcdefghijklmnopqrstuvwxyz"
    dg = "0123456789"
    sy = "!@#$%^&*()-_+=?.,"
    seq = up + lo + dg + sy
    spans = matrix_rows(seq, X1 - X0, 4)
    rows_txt = [seq[i:j] for i, j in spans]
    rows0 = [justify_row(t, X0, X1, 0.0)[0] for t in rows_txt]
    pitch = min_row_pitch(rows0, 1.6)
    top = f2_bot - 1.7
    yb0 = top - F.CAP
    mat = []
    gaps = []
    for k, t in enumerate(rows_txt):
        gs, gp = justify_row(t, X0, X1, yb0 - k * pitch)
        mat += gs
        gaps.append(gp)
    add("matrix", mat)
    info.update(rows=rows_txt, pitch=pitch, matrix_gaps=gaps,
                matrix_bottom=yb0 - 3 * pitch - 1.0, y_layout=dict(
                    hb_bot=hb_bot, yE=yE, key=(key_bot, key_top), hb2=(hb2_bot, hb2_top),
                    yL1=yL1, yL2=yL2, f2=(f2_bot, f2_top), mat_top=top))
    return cuts, info


# ------------------------------------------------------------------ вспомогательное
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
            p = p.simplify(0.002, preserve_topology=True)
            # округление до 0.001 мм
            ring = [(round(x, 3), round(y, 3)) for x, y in p.exterior.coords[:-1]]
            q = Polygon(ring)
            if not q.is_valid:
                q = q.buffer(0)
            for qq in explode(q):
                polys.append((name, qq))
    return polys


def write_dxf(polys, path):
    doc = ezdxf.new("R2010", setup=False)
    doc.units = units.MM
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 3
    for nm in ("Defpoints", "DEFPOINTS"):
        try:
            doc.layers.remove(nm)
        except Exception:
            pass
    doc.layers.add("OUTER_CUT", color=1)   # красный
    doc.layers.add("INNER_CUT", color=5)   # синий
    msp = doc.modelspace()
    b = math.tan(math.radians(90) / 4)
    outer = [(PR, 0, b), (PW - PR, 0, 0), (PW, PR, 0)]
    pts = [(PR, 0, 0), (PW - PR, 0, b), (PW, PR, 0), (PW, PH - PR, b), (PW - PR, PH, 0),
           (PR, PH, b), (0, PH - PR, 0), (0, PR, b)]
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": "OUTER_CUT"})
    cx, cy = HOLE_C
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
    write_dxf(polys, OUT_DXF)
    print("polygons:", len(polys), " matrix bottom:", round(info["matrix_bottom"], 2),
          " pitch:", round(info["pitch"], 2))
    print("layout:", {k: (tuple(round(x, 2) for x in v) if isinstance(v, tuple) else round(v, 2))
                      for k, v in info["y_layout"].items()})
    print("rows:", [len(r) for r in info["rows"]], " gaps:", [round(g, 2) for g in info["matrix_gaps"]])


if __name__ == "__main__":
    main()
