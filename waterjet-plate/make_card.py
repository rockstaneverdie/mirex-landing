#!/usr/bin/env python3
"""
Один чертёж: КАРТОЧКА (компактная, под сопло 1.1 мм) + АЛФАВИТ для сборки паролей.

  - слои OUTER_CUT / INNER_CUT - то, что режется (карточка);
  - слой ALPHABET - палитра знаков СПРАВА ОТ КАРТОЧКИ (не режется): копируете
    нужные знаки в поля карточки, затем слой ALPHABET выключаете/удаляете.

Запуск: python3 make_card.py  ->  mirex_card_and_alphabet.dxf
"""
import importlib.util
import math
import os
import sys

import ezdxf
from ezdxf import units, zoom
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# --- компактный вариант шрифта: линия 1.3, перемычка 1.6, зазор 1.8
K = float(os.environ.get("CARD_K", "0.7"))
os.environ.update(FONT_K=str(K), FONT_S="1.3", FONT_BR="1.6", FONT_GAP="1.8", FONT_SPACE="3.6")
_spec = importlib.util.spec_from_file_location("stencil_font_compact", os.path.join(HERE, "stencil_font.py"))
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)

import make_plate as MP  # noqa: E402  (логотипы, засечки, заливка клиньев)

OUT = os.path.join(HERE, "mirex_card_and_alphabet.dxf")

S = F.S_A
CAP, XH, DESC = F.CAP_A, F.XH_A, F.DESC_A
PR = 4.0
HOLE_D, HOLE_INSET = 4.5, 6.0
M = 9.0                  # боковые/нижние поля
MT = 12.0                # верхнее поле (отверстие)
CW = float(os.environ.get("CARD_CW", "118.0"))   # ширина рабочей области карточки
PW = CW + 2 * M
CLR = 2.4                # зазор между строками текста
BLK = 8.0                 # зазор между блоками
LH = 12.0                # высота логотипов
TS = 1.2                 # масштаб заголовков
X0, X1 = M, M + CW
LINE = CAP + DESC        # высота строки с выносными


def place_text(s, x, yb, sc=1.0):
    out, cx = [], x
    for i, ch in enumerate(s):
        if ch == " ":
            cx += F.SPACE_A * sc
            continue
        g = F.G[ch]
        out.append(affinity.translate(affinity.scale(g.geom, sc, sc, origin=(0, 0)), cx, yb))
        cx += g.w * sc
        if i < len(s) - 1 and s[i + 1] != " ":
            cx += F.GAP_A * sc
    return out, cx - x


def bounds_of(geoms):
    return unary_union(geoms).bounds


def build_card():
    items = []
    y = [0.0]

    def place_row(name, make, gap=CLR):
        pb = bounds_of(make(0.0))
        yb = (y[0] - gap if items else y[0]) - pb[3]
        geoms = make(yb)
        y[0] = bounds_of(geoms)[1]
        items.append((name, geoms))

    def header(name, logo, title, gap):
        def make(yb):
            lg, lw = logo(yb)
            tbase = yb + (LH - XH * TS) / 2
            tx = X0 + lw + 6.0
            tt, tw = place_text(title, tx, tbase, TS)
            rule = MP.dashed_rule(tx + tw + 6.0, X1, yb + LH / 2, dash=14.0, gap=2.6, t=S)
            return lg + tt + rule
        place_row(name, make, gap=gap)

    FH = 2 * LINE + 3.0     # поле на 2 строки знаков

    def label_field(name, label, gap, lines=2):
        place_row(name + "_label", lambda yb: place_text(label, X0, yb)[0], gap=gap)
        fh = lines * LINE + (lines - 1) * 3.0

        def field(yb):
            return MP.bracket_frame(X0, yb, X1, yb + fh, 6.0, 5.0)
        place_row(name + "_field", field, gap=3.0)

    parts = os.environ.get("CARD_PARTS", "both")
    # --- iCloud
    if parts in ("both", "icloud"):
      header("hdr_icloud", lambda yb: MP.apple_logo(X0, yb, LH, gap_min=2.2), "icloud", 0)
    if parts in ("both", "icloud"):
      place_row("email_icloud1", lambda yb: place_text("rockstaneverdie", X0, yb)[0], gap=5.0)
      place_row("email_icloud2", lambda yb: place_text("@icloud.com", X0, yb)[0])
      label_field("pw_icloud", "password", 7.0)
      label_field("key_icloud", "recovery key", 6.0)

    # --- Google
    if parts in ("both", "google"):
      header("hdr_google", lambda yb: MP.google_logo(X0, yb, LH, bridge=F.BR_A), "google", BLK if parts == "both" else 0)
      place_row("email_google1", lambda yb: place_text("rockstaneverdie", X0, yb)[0], gap=5.0)
      place_row("email_google2", lambda yb: place_text("@gmail.com", X0, yb)[0])
      label_field("pw_google", "password", 7.0)

    y_bottom = min(bounds_of(g)[1] for _, g in items)
    top_y = max(bounds_of(g)[3] for _, g in items)
    PH = (top_y - y_bottom) + M + MT
    shift = -y_bottom + M
    cuts = []
    for name, geoms in items:
        for g in geoms:
            cuts.append((name, affinity.translate(g, 0, shift)))
    # маленькие угловые метки (3 угла; в 4-м - монтажное отверстие)
    arm, inset = 4.0, 3.2
    for (cx, cy, sx, sy) in [(PW - inset, PH - inset, -1, -1), (inset, inset, 1, 1), (PW - inset, inset, -1, 1)]:
        cuts.append(("cornermark", MP.L_corner(cx, cy, sx, sy, arm, arm, t=S)))
    return cuts, PH


def build_alphabet(x_left, y_top):
    """Палитра знаков (тот же размер, что и в карточке); возвращает полигоны."""
    TRACK = 2.8
    groups = ["ABCDEFGHIJKLM", "NOPQRSTUVWXYZ", "abcdefghijklm", "nopqrstuvwxyz",
              "0123456789", "!@#$%^&*()-_+=?.,"]
    widths = [sum(F.G[c].w for c in r) + (len(r) - 1) * TRACK for r in groups]
    wmax = max(widths)
    out = []
    y = y_top - CAP
    for r, w in zip(groups, widths):
        x = x_left + (wmax - w) / 2
        for c in r:
            out.append(affinity.translate(F.G[c].geom, x, y))
            x += F.G[c].w + TRACK
        y -= LINE + 3.4
    return out, wmax


def write_dxf(card_polys, PH, alpha_polys, path):
    doc = ezdxf.new("R2010", setup=False)
    doc.units = units.MM
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.layers.add("OUTER_CUT", color=1)       # красный - режется
    doc.layers.add("INNER_CUT", color=5)       # синий - режется
    doc.layers.add("ALPHABET", color=8)        # серый - палитра, НЕ режется
    msp = doc.modelspace()
    b = math.tan(math.radians(90) / 4)
    pts = [(PR, 0, 0), (PW - PR, 0, b), (PW, PR, 0), (PW, PH - PR, b), (PW - PR, PH, 0),
           (PR, PH, b), (0, PH - PR, 0), (0, PR, b)]
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": "OUTER_CUT"})
    cx, cy = HOLE_INSET, PH - HOLE_INSET
    r = HOLE_D / 2
    msp.add_lwpolyline([(cx - r, cy, 1.0), (cx + r, cy, 1.0)], format="xyb", close=True,
                       dxfattribs={"layer": "OUTER_CUT"})

    def add_poly(p, layer):
        ring = list(p.exterior.coords)[:-1]
        if not p.exterior.is_ccw:
            ring.reverse()
        msp.add_lwpolyline([(round(x, 3), round(y, 3)) for x, y in ring], close=True,
                           dxfattribs={"layer": layer})

    for _, p in card_polys:
        add_poly(p, "INNER_CUT")
    for p in alpha_polys:
        add_poly(p, "ALPHABET")
    zoom.extents(msp)
    for nm in ("Defpoints", "DEFPOINTS"):
        try:
            doc.layers.remove(nm)
        except Exception:
            pass
    doc.saveas(path)


def main():
    MP.PW, MP.M = PW, M
    cuts, PH = build_card()
    polys = MP.clean_polys(cuts)
    polys, nfill = MP.fill_thin_metal(polys, PH, web=1.1)
    polys = MP.clean_polys(polys)

    alpha, aw = build_alphabet(PW + 25.0, PH - 2.0)
    alpha_polys = [p for g in alpha for p in MP.explode(g)]
    write_dxf(polys, PH, alpha_polys, OUT)
    print(f"card {PW:.1f} x {PH:.1f} mm, polygons {len(polys)}, filled wedges {nfill}; "
          f"alphabet palette width {aw:.0f} mm placed right of the card")
    print(f"cap {CAP:.2f}  x-height {XH:.2f}  desc {DESC:.2f}  stroke {S}")


if __name__ == "__main__":
    main()
