"""Плоский контур ключа (вид сверху) для гидроабразивной резки -> DXF R12 / AC1009 (проверено: открывается в AutoCAD 2008).
Все размеры в мм. Начало координат = центр паза 17x11. X вдоль ключа (к ручке), Y поперёк.
Контур головки снят с фото сверху (масштаб по пазу 11x17), размеры ушек 9x14 заданы пользователем.
Запуск: python3 make_key.py out.dxf tang|notang
"""
import sys

OUT = sys.argv[1]
WITH_TANG = sys.argv[2] == "tang"

# ---- параметры (меняются тут) ----
SLOT_L, SLOT_W, SLOT_R = 17.0, 11.0, 3.0   # паз 17 (вдоль ключа) x 11 (поперёк)
X_BLADE_END = 75.0     # где лезвие входит в ручку
HALF_HEAD = 11.7       # полуширина лезвия у головки (23,4 мм, по фото)
HALF_END = 11.2        # полуширина лезвия у ручки (22,4 мм)
TANG_LEN, TANG_HALF = 50.0, 6.0   # хвостовик в ручке (только вариант "tang")
TANG_R = 3.0

LUG_W, LUG_L = 9.0, 14.0   # оба ушка 9 x 14
# ушко A: на конце, заподлицо с нижней кромкой лезвия
X_SHOULDER_A = -17.7       # где плечо головки подходит к ушку A (по фото)
X_TIP = -19.2 - (LUG_L - 9.4)   # торец ушка A в развёртке: 19,2 в плане по фото + подогнутая часть (14 - 9,4)
A_STEP = X_SHOULDER_A - X_TIP   # прямой участок верхней стороны ушка A до плеча
# ушко B: сбоку, строго перпендикулярно кромке
LUG_B_XC = 8.0             # X середины ушка B
B_CHAMFER = (2.0, 3.3)     # скос у основания ушка B со стороны ручки (по x, по y)
# плечо головки между ушками (выпуклая дуга)
J_Y = 18.5                 # на какой высоте плечо входит в левую сторону ушка B
SHOULDER_BULGE = 0.2

bx0, bx1 = LUG_B_XC - LUG_W / 2, LUG_B_XC + LUG_W / 2
b_top = HALF_HEAD + LUG_L
a_top = -HALF_HEAD + LUG_W

# ---- наружный контур, против часовой, (x, y, bulge) ----
pts = [
    (X_TIP, -HALF_HEAD, 0),          # ушко A: нижний левый угол (заподлицо с нижней кромкой)
    (X_BLADE_END, -HALF_END, 0),     # нижняя кромка лезвия
]
if WITH_TANG:
    xe = X_BLADE_END + TANG_LEN
    pts += [
        (X_BLADE_END, -TANG_HALF, 0),
        (xe - TANG_R, -TANG_HALF, 0.4142),   # скругление 90° (bulge на начальной вершине дуги)
        (xe, -TANG_HALF + TANG_R, 0),
        (xe, TANG_HALF - TANG_R, 0.4142),
        (xe - TANG_R, TANG_HALF, 0),
        (X_BLADE_END, TANG_HALF, 0),
    ]
pts += [
    (X_BLADE_END, HALF_END, 0),
    (bx1 + B_CHAMFER[0], HALF_HEAD, 0),            # верхняя кромка до скоса ушка B
    (bx1, HALF_HEAD + B_CHAMFER[1], 0),            # скос -> правая сторона ушка B
    (bx1, b_top, 0),                               # ушко B: торец 9 мм (длина 14 от кромки)
    (bx0, b_top, 0),
    (bx0, J_Y, SHOULDER_BULGE),                    # левая сторона ушка B, затем дуга-«плечо»
    (X_TIP + A_STEP, a_top, 0),                    # плечо входит к ушку A
    (X_TIP, a_top, 0),                             # ушко A: верх 9 мм от нижней кромки
]

# ---- слот ----
a, b = SLOT_L / 2, SLOT_W / 2
r = SLOT_R
k = 0.41421356
slot = [
    (-a + r, -b, 0), (a - r, -b, k), (a, -b + r, 0), (a, b - r, k),
    (a - r, b, 0), (-a + r, b, k), (-a, b - r, 0), (-a, -b + r, k),
]

# ---- ручная запись DXF R12 (AC1009): минимум секций, максимум совместимости ----
L = []
def g(code, val):
    L.append(f"{code:3d}")
    L.append(str(val))

def poly(points, layer="CUT"):
    g(0, "POLYLINE"); g(8, layer); g(66, 1); g(10, 0.0); g(20, 0.0); g(30, 0.0); g(70, 1)  # 70=1 замкнутая
    for x, y, bl in points:
        g(0, "VERTEX"); g(8, layer); g(10, f"{x:.4f}"); g(20, f"{y:.4f}"); g(30, "0.0")
        if bl:
            g(42, f"{bl:.6f}")
    g(0, "SEQEND"); g(8, layer)

g(0, "SECTION"); g(2, "HEADER")
g(9, "$ACADVER"); g(1, "AC1009")
g(0, "ENDSEC")
g(0, "SECTION"); g(2, "TABLES")
g(0, "TABLE"); g(2, "LTYPE"); g(70, 1)
g(0, "LTYPE"); g(2, "CONTINUOUS"); g(70, 0); g(3, "Solid line"); g(72, 65); g(73, 0); g(40, "0.0")
g(0, "ENDTAB")
g(0, "TABLE"); g(2, "LAYER"); g(70, 2)
g(0, "LAYER"); g(2, "0"); g(70, 0); g(62, 7); g(6, "CONTINUOUS")
g(0, "LAYER"); g(2, "CUT"); g(70, 0); g(62, 7); g(6, "CONTINUOUS")
g(0, "ENDTAB")
g(0, "ENDSEC")
g(0, "SECTION"); g(2, "ENTITIES")
poly(pts)
poly(slot)
g(0, "ENDSEC")
g(0, "EOF")

with open(OUT, "w", newline="") as f:
    f.write("\r\n".join(L) + "\r\n")
print("saved", OUT)
