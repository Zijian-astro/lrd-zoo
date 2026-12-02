"""Build objects.csv for Yanagisawa et al. 2026, "ATLAS. I. A Scaling Relation of LRDs between Broad Halpha
and Bolometric Luminosities" (arXiv:2606.09726).

Raw files: arXiv source (https://arxiv.org/e-print/2606.09726)
  sample_table_lrd.tex     "LRDs in this study": ID, Program, RA, Dec (sexagesimal), z_spec, L_Ha,broad, ... (37 rows)
  sample_table_nonlrd.tex  "non-LRDs in this study": same columns (23 rows)
All 60 objects are broad-line sources with NIRSpec spectra (broad_line=1); lrd=1 for the LRD table, 0 for the
non-LRD table. Sexagesimal positions converted with astropy. LaTeX comments inside the ID cells are dropped;
one LRD printed as a bare number (159717, a BlackTHUNDER target) is written JADES-GS-159717.

Usage: python ingest.py <dir with sample_table_lrd.tex and sample_table_nonlrd.tex>
"""
import csv
import re
import sys
from pathlib import Path

from astropy.coordinates import SkyCoord
import astropy.units as u

raw = Path(sys.argv[1])
FIELD = {"JADES-GN": "GOODS-N", "JADES-GS": "GOODS-S", "GOODS-N": "GOODS-N", "GOODS-S": "GOODS-S", "GN-": "GOODS-N",
         "GS-": "GOODS-S", "UNCOVER": "Abell2744", "J1148": "J1148",
         "RUBIES-EGS": "EGS", "RUBIES-UDS": "UDS", "EGS": "EGS", "CEERS": "EGS", "UDS": "UDS"}
rows = []
for fname, lrd in (("sample_table_lrd.tex", "1"), ("sample_table_nonlrd.tex", "0")):
    tex = (raw / fname).read_text()
    body = tex[tex.index(r"\startdata") + len(r"\startdata"):tex.index(r"\enddata")]
    body = re.sub(r"(?<!\\)%.*", "", body)  # drop LaTeX comments (some IDs are followed by a commented alias)
    n = 0
    for line in body.split("\\\\"):
        cells = [c.strip() for c in line.split("&")]
        if len(cells) < 5:
            continue
        sid, prog, ra, dec, z = cells[:5]
        note = f"program {prog}"
        if sid.isdigit():  # printed as a bare JADES number (BlackTHUNDER target in GOODS-S)
            note += f"; printed as {sid}"
            sid = f"JADES-GS-{sid}"
        dec = dec.replace("$-$", "-").replace("$+$", "+").replace("$", "")
        c = SkyCoord(ra, dec, unit=(u.hourangle, u.deg))
        field = next((v for k, v in FIELD.items() if sid.startswith(k)), "")
        rows.append([sid, f"{c.ra.deg:.6f}", f"{c.dec.deg:.6f}", z, "spec", field, lrd, "NIRSpec", "1", note])
        n += 1
    print(fname, n)

assert len(rows) == 60 and sum(r[6] == "1" for r in rows) == 37
assert len({r[0] for r in rows}) == 60
out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
