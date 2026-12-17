# Crypto-backup plate (waterjet DXF, nozzle 1.1 mm)

- `mirex_crypto_plate.dxf` - ready-to-cut drawing, DXF R2010, mm, 1:1, `$INSUNITS = 4`
  - `OUTER_CUT` - plate outline R4 + mounting hole O4.5 (6 mm from the top-left corner edges)
  - `INNER_CUT` - all through-cuts (stencil text, Apple / Google logos, field corner marks, dividers); no alphabet matrix
  - closed LWPOLYLINE only; no TEXT/MTEXT; line width 1.5 mm, stencil bridges 2.0 mm
- `mirex_crypto_plate_preview.png` - preview (black = cut out)
- `make_plate.py`, `stencil_font.py` - generator (`pip install ezdxf shapely matplotlib svgpathtools numpy`)
- `verify.py` - independent re-check of the DXF; output saved in `report.txt`

## Alphabet plate (separate part)

- `mirex_alphabet_plate.dxf` - A-Z, a-z, 0-9 and `! @ # $ % ^ & * ( ) - _ + = ? . ,` grouped in rows, same font, nozzle 1.1 mm rules and mounting hole as the main plate
- `mirex_alphabet_plate_preview.png`, generator `make_alphabet_plate.py`, check output `report_mirex_alphabet_plate.txt`
