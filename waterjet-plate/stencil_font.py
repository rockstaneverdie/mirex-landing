"""
Геометрический трафаретный (stencil) шрифт для гидроабразивной резки (сопло 1.1 мм).

Монолинейный: все буквы - линии и настоящие дуги эллипсов, "раздутые" на ширину
реза S. Закрытые контуры (counter) разорваны перемычками шириной BR, поэтому
у каждого глифа нет замкнутых кусков металла. Просветы между штрихами внутри
буквы подобраны >= 1.5 мм.

Система координат глифа: x вправо от левого края, y вверх от базовой линии (мм).
"""
import math
import os
from shapely import affinity
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

# ---------------- базовые метрики (мм) ----------------
S = 1.5          # ширина прорези (штриха); сопло 1.1 -> рез ~1.2-1.3
HS = S / 2
CAP = 11.0       # высота заглавных и цифр
XH = 9.2         # x-height строчных
ASC = CAP        # верх выносных
DESC = 3.2       # глубина нижних выносных
BR = 2.0         # ширина перемычки (>= 1.5, с запасом)
GAP = 2.4        # просвет между соседними глифами
SPACE = 5.0      # ширина пробела

# ---- масштабирование для компактного варианта (переменные окружения; по умолчанию K=1 - как раньше)
K = float(os.environ.get("FONT_K", "1"))              # масштаб осевых линий
SC = float(os.environ.get("FONT_S", str(S)))          # реальная ширина прорези
BRC = float(os.environ.get("FONT_BR", str(BR)))       # реальная ширина перемычки
GAPC = float(os.environ.get("FONT_GAP", str(GAP)))    # просвет между знаками
SPACEC = float(os.environ.get("FONT_SPACE", str(SPACE)))
COMPACT = not (K == 1.0 and SC == S and BRC == BR)

h = HS
yt = CAP - h
ym = CAP / 2
yb = h
xt = XH - h
xm = XH / 2


# ------------------------------------------------------------------ примитивы
def arc(cx, cy, rx, ry, a0, a1, step=3.0):
    n = max(6, int(abs(a1 - a0) / step))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def path(*parts):
    """склейка участков (списки точек или одиночные точки) без дублей"""
    out = []
    for p in parts:
        pts = p if isinstance(p, list) else [p]
        for q in pts:
            if not out or abs(out[-1][0] - q[0]) > 1e-9 or abs(out[-1][1] - q[1]) > 1e-9:
                out.append(q)
    return out


def _sc(pts):
    return [(K * x, K * y) for x, y in pts]


def _scc(c):
    return None if c is None else tuple(K * v for v in c)


def stroke(pts, closed=False):
    if closed:
        pts = list(pts) + [pts[0]]
    return LineString(pts).buffer(SC / 2, cap_style="flat", join_style="mitre", mitre_limit=3.0,
                                  quad_segs=8)


def Str(*parts, clip=None):
    return ("s", _sc(path(*parts)), _scc(clip))


def Ring(cx, cy, rx, ry, clip=None):
    return ("c", _sc(arc(cx, cy, rx, ry, 0, 360)[:-1]), _scc(clip))


def R(x0, y0, x1, y1):
    d = (SC - S * K) / 2                 # прямоугольные "штрихи" догоняем до реальной ширины реза
    return ("r", (K * x0 - d, K * y0 - d, K * x1 + d, K * y1 + d), None)


def Pg(*pts):
    return ("p", _sc(list(pts)), None)


def cut_box(x0, y0, x1, y1):
    return box(K * x0, K * y0, K * x1, K * y1)


def _band_top():
    c = K * (CAP - h)
    return c - SC / 2 - 0.2, c + SC / 2 + 0.2


def _band_bot():
    c = K * h
    return c - SC / 2 - 0.2, c + SC / 2 + 0.2


def gap_top(xc, ytop, w=None):
    """вертикальная перемычка в верхней дуге/перекладине (ytop - внешний край штриха)"""
    w = BRC if w is None else w
    outer = K * ytop + (SC / 2 - K * h)
    return box(K * xc - w / 2, outer - SC - 0.9, K * xc + w / 2, outer + 0.2)


def gap_bot(xc, ybot, w=None):
    w = BRC if w is None else w
    outer = K * ybot + (K * h - SC / 2)
    return box(K * xc - w / 2, outer - 0.2, K * xc + w / 2, outer + SC + 0.9)


def gap_stem_top():
    """разрыв между стойкой и карманом в верхней перекладине (B D P R)"""
    y0, y1 = _band_top()
    x0 = K * h + SC / 2
    return box(x0, y0, x0 + BRC, y1)


def gap_stem_bot():
    y0, y1 = _band_bot()
    x0 = K * h + SC / 2
    return box(x0, y0, x0 + BRC, y1)


def gap_bar(xc, yc):
    """разрыв горизонтальной перекладины с осью yc в точке xc"""
    return box(K * xc - BRC / 2, K * yc - SC / 2 - 0.2, K * xc + BRC / 2, K * yc + SC / 2 + 0.2)


def cut_between(xc, y0c, y1c):
    """вырез вертикального штриха xc между двумя перекладинами (ось y0c и y1c)"""
    return box(K * xc - SC / 2 - 0.15, K * y0c + SC / 2, K * xc + SC / 2 + 0.15, K * y1c - SC / 2)


class Glyph:
    def __init__(self, w, items, cuts=(), clip=None, post=None):
        self.w = w
        parts = []
        for kind, data, cl in items:
            if kind == "s":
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
            g = g.intersection(box(*_scc(clip)))
        if post is not None:
            g = post(g)
        if COMPACT:
            b = g.bounds
            g = affinity.translate(g, -b[0], 0)
            self.w = b[2] - b[0]
        self.geom = g


G = {}


def reg(ch, w, items, cuts=(), clip=None, post=None):
    G[ch] = Glyph(w, items, cuts, clip, post)


def ell(W, H=CAP, y0=0.0):
    """центр и радиусы эллипса-кольца по центральной линии"""
    return W / 2, y0 + H / 2, W / 2 - h, H / 2 - h


# ================= ЗАГЛАВНЫЕ =================
# A: ножки сходятся в усечённую вершину; перемычка - разрыв перекладины
W = 11.0
_k = (W / 2 - 1.0) / (CAP + 1.0)
reg("A", W, [Str((1.0 - _k * 1.0, -1.0), (W / 2, CAP + 1.0)),
             Str((W - 1.0 + _k * 1.0, -1.0), (W / 2, CAP + 1.0)),
             Str((1.5, 3.3), (W - 1.5, 3.3))],
    cuts=[gap_bar(W / 2, 3.3)],
    clip=(0, 0, W, CAP))

# B: стойка + два кармана; перемычки между стойкой и карманами сверху и снизу
W = 9.4
_r = (yt - ym) / 2
_cx = W - h - _r
reg("B", W, [Str((h, 0), (h, CAP)),
             Str((h, yt), (_cx, yt), arc(_cx, yt - _r, _r, _r, 90, -90), (h, ym)),
             Str((h, ym), (_cx, ym), arc(_cx, ym - _r, _r, _r, 90, -90), (h, yb))],
    cuts=[gap_stem_top(), gap_stem_bot()])

W = 9.8
cx, cy, rx, ry = ell(W)
reg("C", W, [Str(arc(cx, cy, rx, ry, 40, 320))])

# D: стойка + полукруглый карман, перемычка сверху
W = 9.8
_rx = 4.4
_cx = W - h - _rx
reg("D", W, [Str((h, 0), (h, CAP)),
             Str((h, yt), (_cx, yt), arc(_cx, ym, _rx, yt - ym, 90, -90), (h, yb))],
    cuts=[gap_stem_top()])

W = 8.0
reg("E", W, [Str((h, 0), (h, CAP)), Str((h, yb), (W, yb)), Str((h, ym), (W - 1.0, ym)),
             Str((h, yt), (W, yt))])

W = 7.6
reg("F", W, [Str((h, 0), (h, CAP)), Str((h, yt), (W, yt)), Str((h, ym), (W - 1.0, ym))])

W = 10.0
cx, cy, rx, ry = ell(W)
reg("G", W, [Str(arc(cx, cy, rx, ry, 48, 360), (cx + 0.6, cy))])

W = 9.6
reg("H", W, [Str((h, 0), (h, CAP)), Str((W - h, 0), (W - h, CAP)), Str((h, ym), (W - h, ym))])

W = 7.2
reg("I", W, [Str((W / 2, 0), (W / 2, CAP)), Str((0, yt), (W, yt)), Str((0, yb), (W, yb))])

W = 7.8
_r = 3.0
reg("J", W, [Str((W - h, CAP), (W - h, _r + h), arc(W - h - _r, _r + h, _r, _r, 0, -180))])

W = 9.8
reg("K", W, [Str((h, 0), (h, CAP)),
             Str((1.0, 4.2), (10.2, CAP + 2.0), clip=(0, 0, W, CAP)),
             Str((1.0, 6.3), (10.2, -1.6), clip=(0, 0, W, CAP))])

W = 7.8
reg("L", W, [Str((h, 0), (h, CAP)), Str((h, yb), (W, yb))])

W = 12.4
reg("M", W, [Str((h, 0), (h, CAP)), Str((W - h, 0), (W - h, CAP)),
             Str((1.2, CAP - 0.4), (W / 2, 3.0), (W - 1.2, CAP - 0.4))])

W = 10.0
reg("N", W, [Str((h, 0), (h, CAP)), Str((W - h, 0), (W - h, CAP)),
             Str((1.0, CAP - 0.9), (W - 1.0, 0.9))])

# O: кольцо, перемычки сверху и снизу
W = 10.6
cx, cy, rx, ry = ell(W)
reg("O", W, [Ring(cx, cy, rx, ry)], cuts=[gap_top(W / 2, CAP), gap_bot(W / 2, 0)])

W = 9.0
_pb = 3.5
_r = (yt - _pb) / 2
_cx = W - h - _r
reg("P", W, [Str((h, 0), (h, CAP)),
             Str((h, yt), (_cx, yt), arc(_cx, yt - _r, _r, _r, 90, -90), (h, _pb))],
    cuts=[gap_stem_top()])

W = 11.2
cx, cy, rx, ry = ell(10.6)
reg("Q", W, [Ring(cx, cy, rx, ry), Str((7.4, 3.0), (11.4, -1.5), clip=(0, -1.5, W, CAP))],
    cuts=[gap_top(10.6 / 2, CAP), gap_bot(10.6 / 2, 0)])

W = 9.4
_pb = 3.9
_r = (yt - _pb) / 2
_cx = W - h - _r
reg("R", W, [Str((h, 0), (h, CAP)),
             Str((h, yt), (_cx, yt), arc(_cx, yt - _r, _r, _r, 90, -90), (h, _pb)),
             Str((3.4, _pb), (W - 0.4, -0.8), clip=(0, 0, W, CAP))],
    cuts=[gap_stem_top()])

W = 9.2
_ry = (CAP - S) / 4
_rx = W / 2 - h
reg("S", W, [Str(arc(W / 2, ym + _ry, _rx, _ry, 38, 270), arc(W / 2, ym - _ry, _rx, _ry, 90, -142))])

W = 9.6
reg("T", W, [Str((0, yt), (W, yt)), Str((W / 2, 0), (W / 2, yt))])

W = 9.6
_r = W / 2 - h
reg("U", W, [Str((h, CAP), (h, yb + _r), arc(W / 2, yb + _r, _r, _r, 180, 360), (W - h, CAP))])

W = 10.4
reg("V", W, [Str((0.9, CAP), (W / 2, -0.3), (W - 0.9, CAP))], clip=(0, 0, W, CAP))

W = 15.2
reg("W", W, [Str((0.9, CAP), (4.1, -0.3), (W / 2, CAP - 0.2), (W - 4.1, -0.3), (W - 0.9, CAP))],
    clip=(0, 0, W, CAP))

W = 10.2
reg("X", W, [Str((-0.3, CAP + 0.4), (W + 0.3, -0.4)), Str((W + 0.3, CAP + 0.4), (-0.3, -0.4))],
    clip=(0, 0, W, CAP))

W = 10.2
reg("Y", W, [Str((-0.2, CAP + 0.6), (W / 2, 4.6), (W + 0.2, CAP + 0.6)),
             Str((W / 2, 0), (W / 2, 4.8))], clip=(0, 0, W, CAP))

W = 9.0
reg("Z", W, [Str((0, yt), (W, yt)), Str((W - 0.8, yt - 0.3), (0.8, yb + 0.3)), Str((0, yb), (W, yb))])

# ================= строчные =================
def bowl_cut_top(Wg):
    return gap_top(Wg / 2, XH)


# a: двухэтажная - верхняя дуга + стойка + нижняя чаша с перемычкой снизу
W = 8.6
_cb, _ryb = W - h - 3.1, 2.0
reg("a", W, [Str(arc(W / 2, XH - h - 3.45, W / 2 - h, 3.45, 0, 160)),
             Str((W - h, XH - h - 3.45), (W - h, 0)),
             Ring(_cb, 2.75, 3.1, _ryb)],
    cuts=[gap_bot(_cb, 0)])
W = 8.2
cx, cy, rx, ry = ell(W, XH)
reg("b", W, [Ring(cx, cy, rx, ry), Str((h, 0), (h, ASC))], cuts=[bowl_cut_top(W)])

W = 7.8
cx, cy, rx, ry = ell(W, XH)
reg("c", W, [Str(arc(cx, cy, rx, ry, 42, 318))])

W = 8.2
cx, cy, rx, ry = ell(W, XH)
reg("d", W, [Ring(cx, cy, rx, ry), Str((W - h, 0), (W - h, ASC))], cuts=[bowl_cut_top(W)])

reg("e", W, [Str(arc(cx, cy, rx, ry, 0, 305)), Str((h, cy), (W - h, cy))],
    cuts=[gap_top(cx, XH)])

reg("f", W, [Str((h + 0.8, 0), (h + 0.8, yt - _r), arc(h + 0.8 + _r, yt - _r, _r, _r, 180, 90), (W, yt)),
             Str((0, 6.4), (h + 0.8 + 3.9, 6.4))])

W = 8.2
cx, cy, rx, ry = ell(W, XH)
_hk = -2.4
reg("g", W, [Ring(cx, cy, rx, ry),
             Str((W - h, XH - h), (W - h, _hk + 1.5), arc(W - h - 1.5, _hk + 1.5, 1.5, 1.5, 0, -90), (1.2, _hk))],
    cuts=[bowl_cut_top(W)])

W = 8.2
_r = W / 2 - h
reg("h", W, [Str((h, 0), (h, ASC)), Str((h, XH - h - _r), arc(W / 2, XH - h - _r, _r, _r, 180, 0), (W - h, 0))])

reg("i", S, [R(0, 0, S, 6.8), R(0, CAP - S, S, CAP)])

reg("j", 5.7, [Str((4.95, 6.8), (4.95, -0.9), arc(4.95 - 1.5, -0.9, 1.5, 1.5, 0, -90), (0.6, -2.4)),
               R(4.2, CAP - S, 5.7, CAP)])

W = 8.0
reg("k", W, [Str((h, 0), (h, ASC)),
             Str((1.0, 3.4), (8.6, XH + 1.6), clip=(0, 0, W, XH)),
             Str((1.0, 4.4), (8.6, -2.4), clip=(0, 0, W, XH))])

reg("l", S, [R(0, 0, S, ASC)])

_r = 2.65
reg("m", 4 * _r + S, [Str((h, 0), (h, XH)),
                      Str((h, XH - h - _r), arc(h + _r, XH - h - _r, _r, _r, 180, 0), (h + 2 * _r, 0)),
                      Str((h + 2 * _r, XH - h - _r), arc(h + 3 * _r, XH - h - _r, _r, _r, 180, 0), (h + 4 * _r, 0))])

W = 8.2
_r = W / 2 - h
reg("n", W, [Str((h, 0), (h, XH)), Str((h, XH - h - _r), arc(W / 2, XH - h - _r, _r, _r, 180, 0), (W - h, 0))])

W = 8.6
cx, cy, rx, ry = ell(W, XH)
reg("o", W, [Ring(cx, cy, rx, ry)], cuts=[gap_top(W / 2, XH), gap_bot(W / 2, 0)])

W = 8.2
cx, cy, rx, ry = ell(W, XH)
reg("p", W, [Ring(cx, cy, rx, ry), Str((h, XH), (h, -DESC))], cuts=[bowl_cut_top(W)])
reg("q", W, [Ring(cx, cy, rx, ry), Str((W - h, XH), (W - h, -DESC))], cuts=[bowl_cut_top(W)])

W = 6.8
_r = 3.2
reg("r", W, [Str((h, 0), (h, XH)), Str((h, XH - h - _r), arc(h + _r, XH - h - _r, _r, _r, 180, 52))])

W = 7.8
_ry = (XH - S) / 4
_rx = W / 2 - h
reg("s", W, [Str(arc(W / 2, XH / 2 + _ry, _rx, _ry, 55, 270), arc(W / 2, XH / 2 - _ry, _rx, _ry, 90, -125))])

W = 7.0
_r = 2.6
reg("t", W, [Str((h + 1.0, CAP - 0.6), (h + 1.0, yb + _r), arc(h + 1.0 + _r, yb + _r, _r, _r, 180, 270), (W, yb)),
             Str((0, xt), (h + 1.0 + 3.6, xt))])

W = 8.2
_r = W / 2 - h
reg("u", W, [Str((h, XH), (h, yb + _r), arc(W / 2, yb + _r, _r, _r, 180, 360), (W - h, XH)),
             Str((W - h, 0), (W - h, XH))])

W = 8.8
reg("v", W, [Str((0.9, XH), (W / 2, -0.3), (W - 0.9, XH))], clip=(0, 0, W, XH))

W = 13.0
reg("w", W, [Str((0.9, XH), (3.6, -0.3), (W / 2, XH - 0.2), (W - 3.6, -0.3), (W - 0.9, XH))],
    clip=(0, 0, W, XH))

W = 8.6
reg("x", W, [Str((-0.3, XH + 0.4), (W + 0.3, -0.4)), Str((W + 0.3, XH + 0.4), (-0.3, -0.4))],
    clip=(0, 0, W, XH))

W = 8.8
reg("y", W, [Str((0.9, XH), (W / 2 + 0.6, 0.0)),
             Str((W - 0.9, XH), (1.4, -DESC - 0.6))], clip=(0, -DESC, W, XH))

W = 7.8
reg("z", W, [Str((0, xt), (W, xt)), Str((W - 0.8, xt - 0.3), (0.8, yb + 0.3)), Str((0, yb), (W, yb))])


# ================= цифры =================
W = 8.6
cx, cy, rx, ry = ell(W)
reg("0", W, [Ring(cx, cy, rx, ry)], cuts=[gap_top(W / 2, CAP, w=BRC + 0.6), gap_bot(W / 2, 0, w=BRC + 0.6)])

W = 6.4
reg("1", W, [Str((W - 2.2, 0), (W - 2.2, CAP)), Str((0.4, 7.6), (W - 2.2, CAP - 0.2))],
    clip=(0, 0, W, CAP))

W = 8.8
_ry = 2.9
reg("2", W, [Str(arc(W / 2, CAP - h - _ry, W / 2 - h, _ry, 165, -35), (0.9, yb), (W, yb))])

W = 8.8
_ry = (CAP - S) / 4
reg("3", W, [Str(arc(4.1, ym + _ry, 3.3, _ry, 155, -90), arc(4.1, ym - _ry, 3.8, _ry, 90, -155))])

W = 9.6
reg("4", W, [Str((h, CAP), (h, 3.4), (W, 3.4)), Str((6.9, 0), (6.9, CAP))])

W = 8.6
_c5 = (4.1, 3.5, 3.5, 3.0)
_a0 = math.degrees(math.acos((1.5 - _c5[0]) / _c5[2]))
reg("5", W, [Str((W - 0.6, yt), (1.5, yt), (1.5, _c5[1] + _c5[3] * math.sin(math.radians(_a0)))),
             Str(arc(_c5[0], _c5[1], _c5[2], _c5[3], _a0, -150))])

W = 8.8
_cr = (W / 2, 3.5, W / 2 - h, 2.75)
reg("6", W, [Ring(*_cr),
             Str((h, 3.5), (h, 6.2), arc(W / 2, 6.2, W / 2 - h, yt - 6.2, 180, 52))],
    cuts=[gap_bot(W / 2, 0)])
G["9"] = Glyph(W, [R(0, 0, 0.001, 0.001)])
G["9"].w = G["6"].w
G["9"].geom = affinity.rotate(G["6"].geom, 180, origin=((G["6"].w / 2 if COMPACT else W / 2), K * ym))

W = 9.0
_r8 = (CAP - S) / 4
reg("8", W, [Ring(W / 2, ym + _r8, 3.3, _r8), Ring(W / 2, ym - _r8, 3.7, _r8)],
    cuts=[gap_top(W / 2, CAP), gap_bot(W / 2, 0)])

W = 8.8
reg("7", W, [Str((0, yt), (W - h, yt), (2.4, 0.0))], clip=(0, 0, W, CAP))

# ================= символы =================
reg("!", S, [R(0, 0, S, S), R(0, 4.2, S, CAP)])
reg(".", 2.0, [R(0, 0, 2.0, 2.0)])
reg(",", 2.4, [Pg((0.3, 2.0), (2.1, 2.0), (2.1, 0.0), (0.9, -2.3), (0.0, -1.6), (0.6, 0.0))])
reg("-", 5.6, [R(0, ym - h, 5.6, ym + h)])
reg("_", 7.0, [R(0, -2.2, 7.0, -2.2 + S)])
reg("+", 8.0, [Str((0, ym), (8.0, ym)), Str((4.0, ym - 4.0), (4.0, ym + 4.0))])
reg("=", 7.6, [R(0, 2.6, 7.6, 2.6 + S), R(0, 6.8, 7.6, 6.8 + S)])
reg("/", 5.6, [Str((-0.6, -1.0), (6.2, CAP + 1.0))], clip=(0, 0, 5.6, CAP))

W = 7.8
reg("?", W, [Str(arc(W / 2, 7.3, W / 2 - h, 2.45, 165, -70), (W / 2, 4.9)),
             R(W / 2 - h, 0, W / 2 + h, S)])

reg("^", 8.0, [Str((0.8, 4.6), (4.0, 9.4), (7.2, 4.6))])

reg("*", 8.4, [Str((4.2, 1.8), (4.2, 9.6)),
               Str((0.8, 3.45), (7.6, 7.95)),
               Str((0.8, 7.95), (7.6, 3.45))])

reg("(", 4.2, [Str(arc(5.2, 4.6, 4.45, 7.2, 128, 232))])
reg(")", 4.2, [Str(arc(-1.0, 4.6, 4.45, 7.2, 52, -52))])

W = 8.2
_ry = (CAP - S) / 4
reg("$", W, [Str(arc(W / 2, ym + _ry, W / 2 - h, _ry, 38, 270), arc(W / 2, ym - _ry, W / 2 - h, _ry, 90, -142)),
             R(W / 2 - h, CAP - 0.4, W / 2 + h, CAP + 2.0), R(W / 2 - h, -2.0, W / 2 + h, 0.4)])

W = 10.4
reg("#", W, [Str((3.2, 0), (3.2, CAP)), Str((7.2, 0), (7.2, CAP)),
             Str((0, 3.2), (W, 3.2)), Str((0, 7.3), (W, 7.3))],
    cuts=[cut_between(3.2, 3.2, 7.3)])

W = 12.0
reg("%", W, [Pg(*arc(2.1, CAP - 2.1, 1.9, 1.9, 0, 360)[:-1]), Pg(*arc(W - 2.1, 2.1, 1.9, 1.9, 0, 360)[:-1]),
             Str((1.2, -0.6), (W - 1.2, CAP + 0.6))], clip=(0, 0, W, CAP))

W = 11.4
reg("&", W, [Ring(4.0, 7.55, 2.45, 2.0),
             Str(arc(4.6, 3.0, 3.85, 2.25, 62, 335), (W + 0.2, -0.3), clip=(0, -0.3, W, CAP))],
    cuts=[gap_top(4.0, 7.55 + 2.0 + h)])

# @ : внешнее кольцо с разрывом внизу справа + внутренняя "a" (кольцо со стойкой)
W = 14.0
_c = W / 2
_R = 6.25
_cy = ym
_ri = 2.0

reg("@", W, [Str(arc(_c, _cy, _R, _R, -12, 294)), Ring(_c, _cy, _ri, _ri),
             Str((_c + _ri, _cy + 1.2), (_c + _ri, _cy - 1.6))],
    cuts=[gap_top(_c, _cy + _ri + h)])


def text_width(s, scale=1.0, gap=None):
    gap = GAPC if gap is None else gap
    w = 0.0
    for i, ch in enumerate(s):
        if ch == " ":
            w += SPACEC * scale
            continue
        w += G[ch].w * scale
        if i < len(s) - 1 and s[i + 1] != " ":
            w += gap * scale
    return w


# ---- фактические метрики (с учётом масштаба) для раскладки
S_A, BR_A, GAP_A, SPACE_A = SC, BRC, GAPC, SPACEC
CAP_A = G["H"].geom.bounds[3]
XH_A = G["x"].geom.bounds[3]
DESC_A = -G["p"].geom.bounds[1]
