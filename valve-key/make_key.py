"""Плоский контур ключа (вид сверху) для гидроабразивной резки -> DXF R12 / AC1009 (проверено: открывается в AutoCAD 2008).
Все размеры в мм. Начало координат = центр паза 17x11. X вдоль ключа (к ручке), Y поперёк.
"""
import sys

OUT = sys.argv[1]
WITH_TANG = sys.argv[2] == "tang"

# ---- параметры (меняются тут) ----
SLOT_L, SLOT_W, SLOT_R = 17.0, 11.0, 3.0   # паз 17 (вдоль ключа) x 11 (поперёк)
X_TIP = -26.0          # левый торец ушка A
X_BLADE_END = 75.0     # где лезвие входит в ручку
HALF_HEAD = 10.5       # полуширина лезвия у головки (21 мм)
HALF_END = 9.5         # полуширина лезвия у ручки (19 мм)
TANG_LEN, TANG_HALF = 50.0, 6.0   # хвостовик в ручке (только вариант "tang")
TANG_R = 3.0
LUG_W, LUG_L = 9.0, 14.0   # оба ушка 9 x 14
LUG_B_XC = 6.4             # X середины основания ушка B на верхней кромке
LUG_B_ANG = 40.0           # наклон ушка B от нормали к кромке в сторону кончика, градусы
SHOULDER_BULGE = 0.4       # выпуклость «плеча» головки между ушками

import math
th = math.radians(LUG_B_ANG)
d = (-math.sin(th), math.cos(th))      # ось ушка B (от основания к торцу)
n = (math.cos(th), math.sin(th))       # поперёк ушка B
B = (LUG_B_XC, HALF_HEAD)              # центр основания на верхней кромке
T = (B[0] + LUG_L * d[0], B[1] + LUG_L * d[1])   # центр торца
TR = (T[0] + LUG_W / 2 * n[0], T[1] + LUG_W / 2 * n[1])
TL = (T[0] - LUG_W / 2 * n[0], T[1] - LUG_W / 2 * n[1])
BR = (B[0] + LUG_W / 2 * n[0], B[1] + LUG_W / 2 * n[1])
BL = (B[0] - LUG_W / 2 * n[0], B[1] - LUG_W / 2 * n[1])
# правая сторона ушка B пересекает верхнюю кромку (y = HALF_HEAD)
sj = (HALF_HEAD - BR[1]) / d[1]
PJ = (BR[0] + sj * d[0], HALF_HEAD)
# левая сторона ушка B: точка, где к нему подходит «плечо» головки
J = (BL[0] + 8.0 * d[0], BL[1] + 8.0 * d[1])
PA = (X_TIP + LUG_L, -HALF_HEAD + LUG_W)  # основание ушка A (14 вдоль лезвия)

# ---- наружный контур, против часовой, (x, y, bulge) ----
pts = [
    (X_TIP, -HALF_HEAD, 0),          # ушко A: нижний левый угол (заподлицо с нижней кромкой)
    (X_BLADE_END, -HALF_END, 0),     # нижняя кромка лезвия (небольшой конус)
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
    (PJ[0], PJ[1], 0),               # верхняя кромка до ушка B
    (TR[0], TR[1], 0),               # ушко B: правая сторона -> торец
    (TL[0], TL[1], 0),               # ушко B: торец 9 мм
    (J[0], J[1], SHOULDER_BULGE),    # ушко B: левая сторона, дальше дуга-«плечо»
    (PA[0], PA[1], 0),               # основание ушка A
    (X_TIP, PA[1], 0),               # ушко A: верхняя кромка 14 мм -> торец 9 мм вниз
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
