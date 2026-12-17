#!/usr/bin/env python3
"""
Независимая проверка готового DXF (читает файл заново, не доверяет генератору):
 - только LWPOLYLINE, слои OUTER_CUT / INNER_CUT, нет TEXT/MTEXT, INSUNITS=4
 - все контуры замкнуты, валидны, без самопересечений, без внутренних "островов"
 - минимальный просвет (перемычка) между любыми двумя контурами
 - просвет контуров до края пластины и до монтажного отверстия
 - сканирование тонких перемычек металла внутри глифов (морфологическое раскрытие)
"""
import math
import os
import sys

import ezdxf
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
DXF = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "mirex_crypto_plate.dxf")


def lw_to_points(e, n=48):
    """LWPOLYLINE (с дугами bulge) -> список точек."""
    pts = list(e.get_points("xyb"))
    out = []
    m = len(pts)
    for i in range(m):
        x0, y0, b = pts[i]
        x1, y1, _ = pts[(i + 1) % m]
        out.append((x0, y0))
        if abs(b) > 1e-12:
            dx, dy = x1 - x0, y1 - y0
            c = math.hypot(dx, dy)
            th = 4 * math.atan(b)
            R = c / (2 * math.sin(th / 2))
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            h = R * math.cos(th / 2)
            nx, ny = -dy / c, dx / c          # левая нормаль хорды
            cx, cy = mx + nx * h, my + ny * h  # b>0 (CCW) - центр слева; b<0 - h<0 -> справа
            a0 = math.atan2(y0 - cy, x0 - cx)
            for k in range(1, n):
                a = a0 + th * k / n
                out.append((cx + abs(R) * math.cos(a), cy + abs(R) * math.sin(a)))
    return out


def main():
    doc = ezdxf.readfile(DXF)
    ok = True
    rep = []

    def check(cond, msg):
        nonlocal ok
        rep.append(("PASS " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    # ---- структура файла
    msp = doc.modelspace()
    kinds = {}
    for e in msp:
        kinds[e.dxftype()] = kinds.get(e.dxftype(), 0) + 1
    check(set(kinds) == {"LWPOLYLINE"}, f"только LWPOLYLINE в чертеже: {kinds}")
    check(doc.header["$INSUNITS"] == 4, f"$INSUNITS = {doc.header['$INSUNITS']} (4 = мм)")
    raw = open(DXF, encoding="utf-8", errors="ignore").read().replace("\r", "").split("\n")
    layers, in_tab = set(), False
    for k in range(0, len(raw) - 1, 2):          # пары код/значение
        if raw[k].strip() == "0" and raw[k + 1].strip() == "LAYER":
            nm = raw[k + 2 + raw[k + 2:k + 40:2].index("2") * 0 + 0] if False else None
            for q in range(k + 2, k + 40, 2):
                if raw[q].strip() == "2":
                    layers.add(raw[q + 1].strip()); break
    layers = sorted(layers - {"0"})
    check(layers in (["INNER_CUT", "OUTER_CUT"], ["ALPHABET", "INNER_CUT", "OUTER_CUT"]), f"слои в файле (кроме служебного 0): {layers} (ALPHABET - палитра, не режется)")
    check("TEXT" not in raw and "MTEXT" not in raw, "в файле нет TEXT/MTEXT")
    check(all(e.closed for e in msp), "все полилинии замкнуты")
    check(doc.dxfversion in ("AC1024", "AC1021", "AC1018", "AC1015"), f"версия DXF {doc.dxfversion} (R2010)")

    outer = [e for e in msp if e.dxf.layer == "OUTER_CUT"]
    inner = [e for e in msp if e.dxf.layer == "INNER_CUT"]
    check(len(outer) == 2, f"OUTER_CUT: {len(outer)} контура (пластина + отверстие)")
    plate = hole = None
    for e in outer:
        p = Polygon(lw_to_points(e))
        if p.area > 1000:
            plate = p
        else:
            hole = p
    xmin, ymin, xmax, ymax = plate.bounds
    PWv, PHv = xmax - xmin, ymax - ymin
    check(abs(xmin) < 1e-6 and abs(ymin) < 1e-6, f"габариты пластины {PWv:.3f} x {PHv:.3f} мм (начало в 0,0)")
    d = 2 * math.sqrt(hole.area / math.pi)
    hx, hy = hole.centroid.x, hole.centroid.y
    check(abs(d - 4.5) < 0.01, f"монтажное отверстие O{d:.3f}")
    check(abs(hx - 6) < 0.01 and abs(PHv - hy - 6) < 0.01,
          f"центр отверстия ({hx:.2f}; {hy:.2f}) -> отступ от краёв {hx:.2f} / {PHv - hy:.2f} мм")
    # радиус скругления: проверяем по площади угла
    corner_area = 4 * 4 - math.pi * 4 * 4 / 4
    exp_area = PWv * PHv - 4 * corner_area
    check(abs(plate.area - exp_area) < 0.5, f"скругление углов R4 (площадь {plate.area:.2f} vs {exp_area:.2f})")

    # ---- внутренние контуры
    polys = []
    bad_valid = bad_holes = 0
    for e in inner:
        pts = lw_to_points(e)
        p = Polygon(pts)
        if not p.is_valid:
            bad_valid += 1
        polys.append(p)
    check(bad_valid == 0, f"INNER_CUT: {len(polys)} контуров, невалидных/самопересекающихся: {bad_valid}")

    # островов нет: ни один вырез не содержит другой вырез и не пересекается с ним
    tree = STRtree(polys)
    overlaps = 0
    contains = 0
    min_d, min_pair = 1e9, None
    for i, p in enumerate(polys):
        for j in tree.query(p.buffer(3.0)):
            if j <= i:
                continue
            q = polys[j]
            if p.intersects(q):
                overlaps += 1
                continue
            dd = p.distance(q)
            if dd < min_d:
                min_d, min_pair = dd, (i, j)
    check(overlaps == 0, f"наложений/касаний контуров: {overlaps}")
    check(min_d >= 1.5, f"минимальная перемычка между соседними контурами = {min_d:.3f} мм (>= 1.5) "
                        f"около ({polys[min_pair[0]].centroid.x:.1f}; {polys[min_pair[0]].centroid.y:.1f})")

    # ---- края
    allv = unary_union(polys)
    edge_d = plate.exterior.distance(allv)
    hole_d = hole.distance(allv)
    check(edge_d >= 2.5, f"минимальный отступ вырезов от края пластины = {edge_d:.3f} мм")
    check(hole_d >= 3.0, f"минимальный отступ вырезов от монтажного отверстия = {hole_d:.3f} мм")
    check(all(plate.contains(p) for p in polys), "все вырезы внутри пластины")
    check(not any(hole.intersects(p) for p in polys), "вырезы не задевают отверстие")

    # ---- ширина прорези (сопло 1.1 мм): наименьший "диаметр вписанной окружности" по контурам
    minw, minw_at = 1e9, None
    for p in polys:
        lo_r, hi_r = 0.0, 20.0
        for _ in range(18):
            mid = (lo_r + hi_r) / 2
            if p.buffer(-mid).is_empty:
                hi_r = mid
            else:
                lo_r = mid
        if 2 * lo_r < minw:
            minw, minw_at = 2 * lo_r, p.centroid
    check(minw >= 1.25, f"минимальная ширина прорези = {minw:.2f} мм (сопло 1.1 мм; около ({minw_at.x:.1f}; {minw_at.y:.1f}))")

    # ---- трафарет: замкнутых кусков металла (островов) нет, если металл = пластина - вырезы - отверстие
    metal = plate.difference(hole).difference(allv)
    parts = list(metal.geoms) if hasattr(metal, "geoms") else [metal]
    check(len(parts) == 1, f"металл - единая связная деталь (изолированных островов: {len(parts) - 1})")
    if len(parts) > 1:
        areas = sorted((p.area for p in parts), reverse=True)[1:]
        rep.append(f"     площади островов: {[round(a, 2) for a in areas[:10]]}")
        for p in parts:
            if p.area < 200:
                rep.append(f"     остров у ({p.centroid.x:.1f}; {p.centroid.y:.1f}) S={p.area:.2f}")
    inner_rings = sum(len(p.interiors) for p in polys)
    check(inner_rings == 0, f"у вырезов нет внутренних колец (каждая буква без замкнутых контуров): {inner_rings}")

    # ---- тонкие перемычки металла внутри глифов (информативно)
    rep.append("")
    rep.append("Сканирование тонких мест металла (морфологическое раскрытие, площадь пятна > 0.12 мм2):")
    for web in (1.5, 1.3, 1.0):
        r = web / 2 - 0.001
        opened = metal.buffer(-r, join_style=2, mitre_limit=2).buffer(r, join_style=2, mitre_limit=2)
        thin = metal.difference(opened)
        cnt = 0
        pts = []
        for t in (thin.geoms if hasattr(thin, "geoms") else [thin]):
            if t.area > 0.12:
                cnt += 1
                pts.append((round(t.centroid.x, 1), round(t.centroid.y, 1)))
        rep.append(f"  перемычки металла < {web:.1f} мм: мест {cnt}" + (f"  {pts[:14]}" if web <= 1.3 else ""))
    rep.append("")
    print("\n".join(rep))
    print("\nИТОГ:", "ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ" if ok else "ЕСТЬ ЗАМЕЧАНИЯ")
    return rep, ok


if __name__ == "__main__":
    rep, ok = main()
    _name = os.path.splitext(os.path.basename(DXF))[0]
    _rep = "report.txt" if _name == "mirex_crypto_plate" else f"report_{_name}.txt"
    with open(os.path.join(HERE, _rep), "w") as f:
        f.write("\n".join(rep) + "\n\nИТОГ: " + ("ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ" if ok else "ЕСТЬ ЗАМЕЧАНИЯ") + "\n")
