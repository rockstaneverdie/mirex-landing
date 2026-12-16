# Crypto-backup plate 130 x 85 mm (waterjet DXF)

- `mirex_crypto_plate_130x85.dxf` - ready-to-cut drawing (DXF R2010, mm, 1:1, `$INSUNITS = 4`)
  - `OUTER_CUT` - plate outline R4 + mounting hole O4.5 (6 mm from the top-left corner edges)
  - `INNER_CUT` - all through-cuts (stencil text, logos, field corner marks, dividers)
  - LWPOLYLINE only, all closed; no TEXT/MTEXT; every letter is a stencil outline with 1.6 mm bridges
- `mirex_crypto_plate_130x85_preview.png` - preview (black = cut out)
- `make_plate.py`, `stencil_font.py` - generator (`pip install ezdxf shapely matplotlib`)
- `verify.py` - independent re-check of the DXF; output in `report.txt`
