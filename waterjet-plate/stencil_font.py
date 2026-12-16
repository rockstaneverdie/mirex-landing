"""
Геометрический трафаретный (stencil) шрифт для гидроабразивной резки.

Каждый глиф - это набор штрихов (центральные линии), которые "раздуваются"
на толщину реза S, объединяются в один контур и затем разрезаются
перемычками (bridges) шириной BR. Все глифы - сквозные вырезы (void):
любой замкнутый кусок металла внутри буквы (counter) обязан быть
соединён с листом перемычкой >= BR.

Система координат глифа: x вправо от левого края, y вверх от базовой линии.
"""
import math
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

# ---------------- базовые метрики (мм) ----------------
S = 0.9          # ширина реза-штриха (минимальная ширина прорези)
HS = S / 2
CAP = 5.0        # высота заглавных и цифр
XH = 4.4         # x-height строчных
ASC = CAP        # верх выносных элементов
DESC = 1.0       # глубина нижних выносных
BR = 1.6         # ширина перемычки (>= 1.5)
GAP = 1.55       # минимальный просвет между соседними глифами (>= 1.5)
SPACE = 2.6      # ширина пробела

l = HS
b = HS
t = CAP - HS
m = CAP / 2
tx = XH - HS
mx = XH / 2


def _chamfer(pts, closed=False):
    """pts: (x,y) или (x,y,r) - r = размер фаски (45°) в этой вершине."""
    n = len(pts)
    out = []
    for i, p in enumerate(pts):
        x, y = p[0], p[1]
        r = p[2] if len(p) > 2 else 0
        if r and (closed or 0 < i < n - 1):
            px, py = pts[(i - 1) % n][:2]
            nx, ny = pts[(i + 1) % n][:2]
            d1 = math.hypot(px - x, py - y)
            d2 = math.hypot(nx - x, ny - y)
            rr = min(r, 0.49 * d1, 0.49 * d2)
            out.append((x + (px - x) / d1 * rr, y + (py - y) / d1 * rr))
            out.append((x + (nx - x) / d2 * rr, y + (ny - y) / d2 * rr))
        else:
            out.append((x, y))
    return out


def stroke(pts, closed=False, w=None):
    w = S if w is None else w
    pp = _chamfer(pts, closed)
    if closed:
        pp = pp + [pp[0]]
    return LineString(pp).buffer(w / 2, cap_style="flat", join_style="mitre",
                                 mitre_limit=4.0)


def O(*pts, clip=None):
    return ("o", list(pts), clip)


def C(*pts):
    return ("c", list(pts), None)


def R(x0, y0, x1, y1):
    return ("r", (x0, y0, x1, y1), None)


def P(*pts):
    return ("p", list(pts), None)


def cut_v(x, y0, y1, w=BR):
    """вертикальная прорезь-перемычка (рассекает горизонтальные штрихи)"""
    return box(x - w / 2, y0, x + w / 2, y1)


def cut_h(y, x0, x1, w=BR):
    """горизонтальная перемычка (рассекает вертикальные штрихи)"""
    return box(x0, y - w / 2, x1, y + w / 2)


def cut_box(x0, y0, x1, y1):
    return box(x0, y0, x1, y1)


class Glyph:
    def __init__(self, w, items, cuts=(), clip=None, desc=None):
        self.w = w
        parts = []
        for it in items:
            kind, data, cl = it
            if kind == "o":
                g = stroke(data)
            elif kind == "c":
                g = stroke(data, closed=True)
            elif kind == "r":
                g = box(*data)
            elif kind == "p":
                g = Polygon(data)
            if cl is not None:
                g = g.intersection(box(*cl))
            parts.append(g)
        g = unary_union(parts)
        for c in cuts:
            g = g.difference(c)
        if clip is not None:
            g = g.intersection(box(*clip))
        self.geom = g


G = {}


def reg(ch, w, items, cuts=(), clip=None):
    G[ch] = Glyph(w, items, cuts, clip)


def rr(W):
    return W - HS


# ================= ЗАГЛАВНЫЕ =================
# A: купол с фасками, перемычка в вершине
W = 4.8
reg("A", W, [O((l, 0), (l, 2.45), (W / 2, 4.4), (rr(W), 2.45), (rr(W), 0)),
             O((l, 1.5), (rr(W), 1.5))],
    cuts=[cut_v(W / 2, 2.05, CAP + 0.6)])

# B: два кармана, перемычки справа
W = 4.8
reg("B", W, [C((l, m), (l, t), (rr(W), t, 0.5), (rr(W), m, 0.5)),
             C((l, b), (l, m), (rr(W), m, 0.5), (rr(W), b, 0.5))],
    cuts=[cut_box(2 * HS, t - HS - 0.1, 2 * HS + BR, CAP + 0.2),
          cut_box(2 * HS, -0.2, 2 * HS + BR, b + HS + 0.1)])

W = 4.2
reg("C", W, [O((W, t), (l, t, 1.0), (l, b, 1.0), (W, b))])

W = 4.8
reg("D", W, [C((l, b), (l, t), (rr(W), t, 1.0), (rr(W), b, 1.0))],
    cuts=[cut_box(2 * HS, t - HS - 0.1, 2 * HS + BR, CAP + 0.2)])

W = 3.8
reg("E", W, [O((l, 0), (l, CAP)), O((l, b), (W, b)),
             O((l, m), (W - 0.6, m)), O((l, t), (W, t))])

W = 3.8
reg("F", W, [O((l, 0), (l, CAP)), O((l, t), (W, t)), O((l, m), (W - 0.6, m))])

W = 4.4
reg("G", W, [O((W, t), (l, t, 1.0), (l, b, 1.0), (rr(W), b, 1.0),
               (rr(W), m), (2.7, m))])

W = 4.4
reg("H", W, [O((l, 0), (l, CAP)), O((rr(W), 0), (rr(W), CAP)),
             O((l, m), (rr(W), m))])

W = 3.2
reg("I", W, [O((W / 2, 0), (W / 2, CAP)), O((0, t), (W, t)), O((0, b), (W, b))])

W = 3.6
reg("J", W, [O((rr(W), CAP), (rr(W), b, 1.0), (l, b, 1.0), (l, 1.9))])

W = 4.6
reg("K", W, [O((l, 0), (l, CAP)),
             O((0.9, 2.3), (4.7, 6.1), clip=(0, 0, W, CAP)),
             O((0.9, 2.7), (4.7, -1.1), clip=(0, 0, W, CAP))])

W = 3.6
reg("L", W, [O((l, 0), (l, CAP)), O((l, b), (W, b))])

W = 5.4
reg("M", W, [O((l, 0), (l, CAP)), O((rr(W), 0), (rr(W), CAP)),
             O((0.9, t), (W / 2, t - (W / 2 - 0.9)), (W - 0.9, t))])

W = 4.6
reg("N", W, [O((l, 0), (l, CAP)), O((rr(W), 0), (rr(W), CAP)),
             O((0.9, 4.5), (W - 0.9, 0.5))])

W = 4.4
reg("O", W, [C((l, b, 0.7), (l, t, 0.7), (rr(W), t, 0.7), (rr(W), b, 0.7))],
    cuts=[cut_v(W / 2, t - HS - 0.1, CAP + 0.2), cut_v(W / 2, -0.2, b + HS + 0.1)])

W = 4.6
reg("P", W, [C((l, m), (l, t), (rr(W), t, 0.5), (rr(W), m, 0.5)),
             O((l, 0), (l, m))],
    cuts=[cut_box(2 * HS, t - HS - 0.1, 2 * HS + BR, CAP + 0.2)])

W = 4.8
reg("Q", W, [C((l, b, 1.0), (l, t, 1.0), (rr(4.4), t, 1.0), (rr(4.4), b, 1.0)),
             O((3.0, 1.7), (5.2, -0.5), clip=(0, -0.45, W, CAP))],
    cuts=[cut_v(4.4 / 2, t - HS - 0.1, CAP + 0.2)])

W = 4.6
reg("R", W, [C((l, m), (l, t), (rr(W), t, 0.5), (rr(W), m, 0.5)),
             O((l, 0), (l, m)),
             O((2.2, m + 0.2), (4.7, -0.8), clip=(0, 0, W, CAP))],
    cuts=[cut_box(2 * HS, t - HS - 0.1, 2 * HS + BR, CAP + 0.2)])

W = 4.2
reg("S", W, [O((W, t), (l, t, 1.0), (l, m, 1.0), (rr(W), m, 1.0),
               (rr(W), b, 1.0), (0, b))])

W = 4.4
reg("T", W, [O((0, t), (W, t)), O((W / 2, 0), (W / 2, t))])

W = 4.4
reg("U", W, [O((l, CAP), (l, b, 1.0), (rr(W), b, 1.0), (rr(W), CAP))])

W = 4.8
reg("V", W, [O((l, CAP), (l, 3.3), (1.95, b), (W - 1.95, b), (rr(W), 3.3),
               (rr(W), CAP))])

W = 5.8
reg("W", W, [O((l, 0), (l, CAP)), O((rr(W), 0), (rr(W), CAP)),
             O((0.9, b), (W / 2, b + (W / 2 - 0.9)), (W - 0.9, b))])

W = 4.6
reg("X", W, [O((-0.2, CAP + 0.4), (W + 0.2, -0.4)),
             O((W + 0.2, CAP + 0.4), (-0.2, -0.4))], clip=(0, 0, W, CAP))

W = 4.6
reg("Y", W, [O((-0.1, 5.2), (W / 2, 2.7)) if False else
             O((0.0, 5.0 + 0.4), (W / 2, 2.6), (W, 5.0 + 0.4)),
             O((W / 2, 0), (W / 2, 2.8))], clip=(0, 0, W, CAP))

W = 4.2
reg("Z", W, [O((0, t), (W, t)), O((W - 0.6, t - 0.2), (0.6, b + 0.2)),
             O((0, b), (W, b))])

# ================= строчные =================
def bowl_ring_stem_right(W, y0=b, y1=tx, c=0.6):
    """замкнутая чаша слева, стойка справа; разрыв-перемычка BR в верхней перекладине слева"""
    ring = C((l, y0, c), (l, y1, c), (rr(W), y1), (rr(W), y0))
    cut = cut_box(l + c, y1 - HS - 0.1, l + c + BR, y1 + HS + 0.2)
    return ring, cut


def bowl_ring_stem_left(W, y0=b, y1=tx, c=0.6):
    ring = C((l, y0), (l, y1), (rr(W), y1, c), (rr(W), y0, c))
    cut = cut_box(rr(W) - c - BR, y1 - HS - 0.1, rr(W) - c, y1 + HS + 0.2)
    return ring, cut


# a - "малая A": домик с перекладиной и перемычкой в вершине (на высоте x-height)
W = 3.8
reg("a", W, [O((l, 0), (l, 2.05), (W / 2, 3.5), (rr(W), 2.05), (rr(W), 0)),
             O((l, 1.25), (rr(W), 1.25))],
    cuts=[cut_v(W / 2, 1.8, XH + 0.4)])

W = 4.0
_r, _c = bowl_ring_stem_left(W)
reg("b", W, [O((l, 0), (l, ASC)), _r], cuts=[_c])

W = 3.2
reg("c", W, [O((W, tx), (l, tx, 0.7), (l, b, 0.7), (W, b))])

W = 4.0
_r, _c = bowl_ring_stem_right(W)
reg("d", W, [O((rr(W), 0), (rr(W), ASC)), _r], cuts=[_c])

W = 3.4
reg("e", W, [O((W, b), (l, b, 0.7), (l, tx, 0.7), (rr(W), tx), (rr(W), 3.5)),
             O((l, mx), (rr(W), mx))])

W = 3.0
reg("f", W, [O((W, ASC - HS), (1.15, ASC - HS, 0.8), (1.15, 0)),
             O((0, 2.8), (2.6, 2.8))])

W = 4.0
_r, _c = bowl_ring_stem_right(W, 1.85, tx)
reg("g", W, [O((rr(W), tx), (rr(W), -0.5, 0.9), (0.9, -0.5)), _r], cuts=[_c])

W = 3.4
reg("h", W, [O((l, 0), (l, ASC)), O((l, tx), (rr(W), tx, 0.6), (rr(W), 0))])

reg("i", 0.9, [R(0, 0, 0.9, 2.5), R(0, CAP - 0.9, 0.9, CAP)])

reg("j", 2.4, [O((1.95, 2.5), (1.95, -0.5, 0.9), (0.0, -0.5)),
               R(1.5, CAP - 0.9, 2.4, CAP)])

W = 3.4
reg("k", W, [O((l, 0), (l, ASC)),
             O((0.9, 2.0), (4.4, 5.5), clip=(0, 0, W, XH)),
             O((0.9, 2.4), (4.4, -1.1), clip=(0, 0, W, XH))])

reg("l", 0.9, [R(0, 0, 0.9, ASC)])

W = 4.6
reg("m", W, [O((l, 0), (l, XH)),
             O((l, tx), (2.3, tx, 0.6), (2.3, 0)),
             O((2.3, tx), (rr(W), tx, 0.6), (rr(W), 0))])

W = 3.4
reg("n", W, [O((l, 0), (l, XH)), O((l, tx), (rr(W), tx, 0.6), (rr(W), 0))])

W = 3.8
reg("o", W, [C((l, b, 0.4), (l, tx, 0.4), (rr(W), tx, 0.4), (rr(W), b, 0.4))],
    cuts=[cut_v(W / 2, tx - HS - 0.1, XH + 0.2), cut_v(W / 2, -0.2, b + HS + 0.1)])

W = 4.0
_r, _c = bowl_ring_stem_left(W)
reg("p", W, [O((l, XH), (l, -DESC)), _r], cuts=[_c])

W = 4.0
_r, _c = bowl_ring_stem_right(W)
reg("q", W, [O((rr(W), XH), (rr(W), -DESC)), _r], cuts=[_c])

W = 2.6
reg("r", W, [O((l, 0), (l, XH)), O((l, tx), (W, tx))])

W = 3.2
reg("s", W, [O((W, tx), (l, tx, 0.7), (l, mx, 0.7), (rr(W), mx, 0.7),
               (rr(W), b, 0.7), (0, b))])

W = 2.8
reg("t", W, [O((1.15, ASC), (1.15, b, 0.8), (W, b)), O((0, tx), (2.5, tx))])

W = 3.4
reg("u", W, [O((l, XH), (l, b, 0.6), (rr(W), b, 0.6), (rr(W), XH))])

W = 3.6
reg("v", W, [O((l, XH), (l, 3.2), (1.4, b), (W - 1.4, b), (rr(W), 3.2),
               (rr(W), XH))])

W = 5.2
reg("w", W, [O((l, 0), (l, XH)), O((rr(W), 0), (rr(W), XH)),
             O((0.9, b), (W / 2, b + (W / 2 - 0.9)), (W - 0.9, b))])

W = 3.8
reg("x", W, [O((-0.2, XH + 0.4), (W + 0.2, -0.4)),
             O((W + 0.2, XH + 0.4), (-0.2, -0.4))], clip=(0, 0, W, XH))

W = 3.8
reg("y", W, [O((0.0, XH + 0.4), (W / 2, 2.4), (W, XH + 0.4)),
             O((W / 2, 2.6), (W / 2, -DESC))], clip=(0, -DESC, W, XH))

W = 3.4
reg("z", W, [O((0, tx), (W, tx)), O((W - 0.6, tx - 0.2), (0.6, b + 0.2)),
             O((0, b), (W, b))])

# ================= цифры =================
W = 3.8
reg("0", W, [C((l, b, 1.0), (l, t, 1.0), (rr(W), t, 1.0), (rr(W), b, 1.0))],
    cuts=[cut_h(m, -0.2, l + HS + 0.1), cut_h(m, rr(W) - HS - 0.1, W + 0.3)])

W = 3.0
reg("1", W, [O((1.9, 0), (1.9, CAP)), O((-0.4, 3.2), (2.0, 5.6))],
    clip=(0, 0, W, CAP))

W = 4.0
reg("2", W, [O((l, 3.7), (l, t, 0.8), (rr(W), t, 0.8), (rr(W), m, 0.8),
               (l, m, 0.8), (l, b, 0.8), (W, b))])

W = 4.0
reg("3", W, [O((0, t), (rr(W), t, 0.8), (rr(W), b, 0.8), (0, b)),
             O((1.3, m), (rr(W), m))])

W = 4.4
reg("4", W, [O((l, CAP), (l, 1.8), (W, 1.8)), O((3.3, 0), (3.3, CAP))])

W = 4.0
reg("5", W, [O((W, t), (l, t), (l, m, 0.8), (rr(W), m, 0.8), (rr(W), b, 0.8),
               (0, b))])

# 6: стойка, верхняя перекладина, нижняя чаша; перемычка в нижней перекладине
W = 4.0
reg("6", W, [O((W, t), (l, t, 0.6), (l, b, 0.6), (rr(W), b, 0.6), (rr(W), m, 0.6),
               (l, m))],
    cuts=[cut_v(W / 2, -0.2, b + HS + 0.1)])

W = 4.0
reg("7", W, [O((0, t), (rr(W), t)), O((3.6, t - 0.2), (1.2, -0.5))],
    clip=(0, 0, W, CAP))

W = 4.0
reg("8", W, [C((l, m, 0.6), (l, t, 0.6), (rr(W), t, 0.6), (rr(W), m, 0.6)),
             C((l, b, 0.6), (l, m, 0.6), (rr(W), m, 0.6), (rr(W), b, 0.6))],
    cuts=[cut_v(W / 2, t - HS - 0.1, CAP + 0.2),
          cut_v(W / 2, -0.2, b + HS + 0.1)])

W = 4.0
reg("9", W, [O((0, b), (rr(W), b, 0.6), (rr(W), t, 0.6), (l, t, 0.6), (l, m, 0.6),
               (rr(W), m))],
    cuts=[cut_v(W / 2, t - HS - 0.1, CAP + 0.2)])

# ================= символы =================
reg("!", 0.9, [R(0, 0, 0.9, 0.9), R(0, 2.5, 0.9, CAP)])
reg(".", 1.1, [R(0, 0, 1.1, 1.1)])
reg(",", 1.3, [P((0.2, 1.1), (1.3, 1.1), (1.3, -0.1), (0.6, -1.0), (0.0, -0.8),
                 (0.3, -0.1))])
reg("-", 3.0, [R(0, 2.05, 3.0, 2.95)])
reg("_", 4.0, [R(0, -0.9, 4.0, 0.0)])
reg("+", 4.0, [O((0, m), (4.0, m)), O((2.0, 0.5), (2.0, 4.5))])
reg("=", 4.0, [R(0, 0.9, 4.0, 1.8), R(0, 3.4, 4.0, 4.3)])
reg("/", 3.0, [O((-0.3, -0.4), (3.3, CAP + 0.4))], clip=(0, 0, 3.0, CAP))

W = 3.8
reg("?", W, [O((l, 3.9), (l, t, 0.8), (rr(W), t, 0.8), (rr(W), 2.8, 0.8), (1.9, 2.8)),
             R(1.45, 0, 2.35, 0.75)])

reg("^", 3.8, [O((0.45, 3.0), (1.9, 4.45), (3.35, 3.0))])

reg("*", 4.4, [O((2.2, 0.3), (2.2, 4.7)),
               O((0.1, 1.2), (4.3, 3.8)),
               O((0.1, 3.8), (4.3, 1.2))])

W = 2.4
reg("(", W, [O((2.0, CAP), (0.45, 3.6), (0.45, 1.4), (2.0, 0.0))],
    clip=(0, 0, W, CAP))
reg(")", W, [O((0.4, CAP), (1.95, 3.6), (1.95, 1.4), (0.4, 0.0))],
    clip=(0, 0, W, CAP))

W = 4.0
reg("$", W, [O((W, t), (l, t, 0.8), (l, m, 0.8), (rr(W), m, 0.8),
               (rr(W), b, 0.8), (0, b)),
             R(W / 2 - 0.45, CAP, W / 2 + 0.45, CAP + 0.9),
             R(W / 2 - 0.45, -0.9, W / 2 + 0.45, 0.0)])

W = 5.4
reg("#", W, [O((1.45, 0), (1.45, CAP)), O((3.95, 0), (3.95, CAP)),
             O((0, 1.2), (W, 1.2)), O((0, 3.8), (W, 3.8))],
    cuts=[cut_box(1.0, 1.65, 1.9, 3.35)])

W = 6.0
reg("%", W, [R(0, CAP - 1.2, 1.2, CAP), R(W - 1.2, 0, W, 1.2),
             O((0.8, -0.5), (5.2, CAP + 0.5))], clip=(0, 0, W, CAP))

# & : "8" со срезами сверху/снизу + диагональный хвост
W = 5.4
reg("&", W, [C((l, m, 0.6), (l, t, 0.6), (3.2, t, 0.6), (3.2, m, 0.6)),
             C((l, b, 0.6), (l, m, 0.6), (3.7, m, 0.6), (3.7, b, 0.6)),
             O((3.4, 2.9), (5.6, -0.4))],
    clip=(0, 0, W, CAP),
    cuts=[cut_v(1.85, t - HS - 0.1, CAP + 0.2), cut_v(2.1, -0.2, b + HS + 0.1)])

# @ : внешнее кольцо с разрывом внизу справа + внутренний "a" (кольцо с перемычкой)
W = 6.8
R_ = W - HS
reg("@", W, [O((R_, 1.0), (R_, 5.5, 1.4), (l, 5.5, 1.4), (l, -0.4, 1.4), (4.2, -0.4)),
             C((2.15, 1.3, 0.4), (2.15, 3.8, 0.4), (R_, 3.8), (R_, 1.3))],
    cuts=[cut_box(1.4, 1.75, 2.9, 3.35)])


def text_width(s, scale=1.0, gap=GAP):
    w = 0.0
    for i, ch in enumerate(s):
        if ch == " ":
            w += SPACE * scale
            continue
        w += G[ch].w * scale
        if i < len(s) - 1 and s[i + 1] != " ":
            w += gap * scale
    return w
