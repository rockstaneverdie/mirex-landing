#!/usr/bin/env python3
"""
Отдельная пластина с алфавитом (для ручной сборки паролей), сопло 1.1 мм.

Тот же шрифт, толщина линии и перемычки, что и у основной таблички:
  - заглавные A-Z (2 ряда), строчные a-z (2 ряда), цифры 0-9, спецсимволы
  - группы разделены пунктирными линиями
  - монтажное отверстие O4.5 в левом верхнем углу, угловые метки в остальных
Запуск: python3 make_alphabet_plate.py -> mirex_alphabet_plate.dxf
"""
import os
import sys

from shapely import affinity
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_plate as MP  # noqa: E402
import stencil_font as F  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "mirex_alphabet_plate.dxf")

TRACK = 3.6        # расстояние между знаками (минимум 1.5 с большим запасом)
DIV = 12.0         # дополнительный зазор между группами (внутри - пунктирная линия)
CLEAR = 3.4        # минимальный вертикальный зазор между рядами

GROUPS = [
    ["ABCDEFGHIJKLM", "NOPQRSTUVWXYZ"],
    ["abcdefghijklm", "nopqrstuvwxyz"],
    ["0123456789"],
    ["!@#$%^&*()-_+=?.,"],
]


def row_width(s):
    return sum(F.G[c].w for c in s) + (len(s) - 1) * TRACK


def place_row(s, x_center, yb):
    w = row_width(s)
    x = x_center - w / 2
    out = []
    for c in s:
        out.append(affinity.translate(F.G[c].geom, x, yb))
        x += F.G[c].w + TRACK
    return out


def main():
    rows = [r for g in GROUPS for r in g]
    CW = round(max(row_width(r) for r in rows) + 1.0)
    MP.PW = CW + 2 * MP.M
    MP.X0, MP.X1 = MP.M, MP.M + CW
    xc = MP.PW / 2

    # равномерный шаг строк: минимум, при котором зазор между любыми соседними рядами >= CLEAR
    probe = [place_row(r, xc, 0.0) for r in rows]
    pitch = max(MP.row_offset_needed(a, b, CLEAR) for a, b in zip(probe[:-1], probe[1:]))

    items = []
    y = 0.0
    k = 0
    for gi, g in enumerate(GROUPS):
        if gi:
            y -= DIV
            rule_y = y + DIV / 2 + pitch - (F.CAP + 0.0)  # заполняется ниже
        for ri, r in enumerate(g):
            if k:
                y -= pitch
            items.append((f"row{k}", place_row(r, xc, y)))
            k += 1
        # пунктирный разделитель между группами рисуем после расчёта (по границам рядов)
    # разделители: по центру зазора между группами
    bounds = [unary_union(g).bounds for _, g in items]
    idx = 0
    cuts = []
    for gi, g in enumerate(GROUPS[:-1]):
        idx += len(g)
        above = bounds[idx - 1][1]
        below = bounds[idx][3]
        ry = (above + below) / 2
        items.append((f"rule{gi}", MP.dashed_rule(MP.X0 + 20, MP.X1 - 20, ry, dash=18.0, gap=3.0)))

    y_bottom = min(unary_union(g).bounds[1] for _, g in items)
    top_y = max(unary_union(g).bounds[3] for _, g in items)
    PH = (top_y - y_bottom) + 2 * MP.M
    shift = -y_bottom + MP.M
    for name, geoms in items:
        for g in geoms:
            cuts.append((name, affinity.translate(g, 0, shift)))

    arm, inset = 7.0, 4.0
    for (cx, cy, sx, sy) in [(MP.PW - inset, PH - inset, -1, -1), (inset, inset, 1, 1),
                             (MP.PW - inset, inset, -1, 1)]:
        cuts.append(("cornermark", MP.L_corner(cx, cy, sx, sy, arm, arm)))

    polys = MP.clean_polys(cuts)
    polys, nfill = MP.fill_thin_metal(polys, PH)
    polys = MP.clean_polys(polys)
    MP.write_dxf(polys, PH, OUT)
    print(f"alphabet plate {MP.PW:.1f} x {PH:.1f} mm, polygons {len(polys)}, filled wedges {nfill}, row pitch {pitch:.2f}")


if __name__ == "__main__":
    main()
