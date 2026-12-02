"""Build objects.csv for Brooks et al. 2025, "Here There Be (Dusty) Monsters: High Redshift AGN are Dustier
Than Their Hosts" (ApJ 986, 177; arXiv:2410.07340).

Raw file: arXiv source (https://arxiv.org/e-print/2410.07340), main.tex
  Table "BL AGN Sample": Name, R.A. [deg], DEC [deg], z_spec (29 broad-line AGN in CEERS, JADES and RUBIES).
All rows are broad-line AGN with NIRSpec spectra (broad Halpha fitted in this paper); the paper gives no LRD flags.

Usage: python ingest.py <dir with main.tex>
"""
import csv
import sys
from pathlib import Path

tex = (Path(sys.argv[1]) / "main.tex").read_text()
i = tex.index(r"\tablecaption{BL AGN Sample}")
body = tex[tex.index(r"\startdata", i) + len(r"\startdata"):tex.index(r"\enddata", i)]
FIELD = {"CEERS": "EGS", "RUBIES-EGS": "EGS", "RUBIES-UDS": "UDS", "JADES-GN": "GOODS-N", "JADES-GS": "GOODS-S"}
rows = []
for line in body.split("\\\\"):
    c = [x.strip() for x in line.split("&")]
    if len(c) != 4:
        continue
    name, ra, dec, z = c
    note = ""
    if name.endswith("*"):
        name = name.rstrip("*")
        note = "same source as CEERS-02782 (Harikane+23)"
    float(ra), float(dec), float(z)
    rows.append([name, ra, dec, z, "spec", next(v for k, v in FIELD.items() if name.startswith(k)), "NIRSpec", "1", note])

assert len(rows) == len({r[0] for r in rows}) == 29
out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "spec", "broad_line", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
