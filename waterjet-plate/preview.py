#!/usr/bin/env python3
"""Превью чертежа из DXF: чёрное = сквозной вырез. Опционально окно: preview.py out.png x0 y0 x1 y1"""
import os, sys
import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify import lw_to_points

HERE = os.path.dirname(os.path.abspath(__file__))
dxf = os.environ.get("PLATE_DXF", os.path.join(HERE, "mirex_crypto_plate.dxf"))
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "mirex_crypto_plate_preview.png")
win = [float(v) for v in sys.argv[2:6]] if len(sys.argv) >= 6 else None
doc = ezdxf.readfile(dxf)
allp = [lw_to_points(e) for e in doc.modelspace() if e.dxf.layer == "OUTER_CUT"]
PWm = max(x for pts in allp for x, _ in pts); PHm = max(y for pts in allp for _, y in pts)
fig = plt.figure(figsize=(12, 12 * (PHm + 4) / (PWm + 4)) if not win else (13, 13 * (win[3]-win[1]) / (win[2]-win[0])))
ax = fig.add_axes([0.01, 0.01, 0.98, 0.98])
for e in doc.modelspace():
    pts = lw_to_points(e)
    if e.dxf.layer == "OUTER_CUT":
        xs, ys = zip(*(pts + [pts[0]]))
        ax.plot(xs, ys, color="#d33", lw=1.2)
    elif e.dxf.layer == "ALPHABET":
        ax.fill(*zip(*pts), color="#8a8f98", lw=0)
    else:
        ax.fill(*zip(*pts), color="#111", lw=0)
ax.set_aspect("equal"); ax.axis("off")
if win:
    ax.set_xlim(win[0], win[2]); ax.set_ylim(win[1], win[3])
else:
    ax.set_xlim(-2, PWm + 2); ax.set_ylim(-2, PHm + 2)
fig.patch.set_facecolor("#e9e6df")
fig.savefig(out, dpi=140 if not win else 160, facecolor=fig.get_facecolor())
