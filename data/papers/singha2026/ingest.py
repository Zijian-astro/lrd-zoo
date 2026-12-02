"""Build objects.csv for Singha, Nakazato & Tee 2026, "Black holes in little red and blue dots drive no
superwinds in the first 1.5 billion years" (arXiv:2611.34743).

Raw file: Zenodo record 24533555 (https://doi.org/10.5281/zenodo.24533555),
  BH_wind_paper_data_code.zip -> data/sources.csv
  157 rows: every LRD and LBD identifier used in the paper (LRDG, LBDG, NEW and LRDZ names) with
  class (LRD/LBD), RA, Dec, redshift (from the DAWN JWST Archive spectrum), DJA spectrum file and
  the supplementary tables in which the source appears.

Only the CSV is read; no code from the record is run.
lrd = 1 for cls == LRD, 0 for cls == LBD (little blue dot). spec from the DJA grating/prism in the file name.
44 sources appear twice in sources.csv with the same DJA spectrum file: 43 under an LRDG/LBDG catalogue name
and an LRDZ name, one (LRDG-0581) also as NEW-0011. 38 pairs have identical RA/Dec, the other 6 differ by
<0.15". They are merged into one row per object (113 rows): the LRDG/LBDG name is kept as id (with its RA, Dec
and z), the other name and its z go to the notes, and the table lists are combined.

Usage: python ingest.py <path to sources.csv>
"""
import csv
import math
import sys
from pathlib import Path

FIELDS = [("abell2744", "Abell2744"), ("uncover", "Abell2744"), ("gds", "GOODS-S"), ("gdn", "GOODS-N"),
          ("goodsn", "GOODS-N"), ("egs", "EGS"), ("ceers", "EGS"), ("uds", "UDS"), ("nexus", "NEP"), ("rxj2129", "RXJ2129"),
          ("cos", "COSMOS"), ("macs", "MACS"), ("j0910", "J0910"), ("j1007", "J1007"), ("j0100", "J0100")]


def field(spec_file):
    root = spec_file.split("_")[0]
    for key, name in FIELDS:
        if key in root:
            return name
    return ""


rows = []
with open(sys.argv[1], newline="") as fh:
    src = list(csv.DictReader(fh))
assert len(src) == 157, len(src)
for r in src:
    assert r["cls"] in ("LRD", "LBD"), r
    f = r["dja_spectrum"]
    spec = "NIRSpec/PRISM" if "_prism-" in f else "NIRSpec/grating"
    note = f"DJA {f}; tables {r['tables']}"
    if r["note"]:
        note += "; " + r["note"]
    rows.append([r["name"], f"{float(r['ra']):.6f}", f"{float(r['dec']):.6f}", r["z"], "spec", field(f),
                 "1" if r["cls"] == "LRD" else "0", spec, note, f])

merged = {}
for row in rows:
    k = row.pop()  # DJA spectrum file
    if k not in merged:
        merged[k] = row
        continue
    a, b = merged[k], row
    rank = lambda n: 0 if n.startswith(("LRDG", "LBDG")) else 1 if n.startswith("NEW") else 2
    if rank(b[0]) < rank(a[0]):
        a, b = b, a
    assert rank(a[0]) < rank(b[0]) and a[6] == b[6], (a, b)
    dra = (float(a[1]) - float(b[1])) * math.cos(math.radians(float(a[2])))
    assert math.hypot(dra, float(a[2]) - float(b[2])) * 3600 < 0.5, (a, b)
    tabs = sorted(set(a[8].split("; tables ")[1].split("; ")[0].split(";")) | set(b[8].split("; tables ")[1].split("; ")[0].split(";")))
    a[8] = a[8].split("; tables ")[0] + "; tables " + ";".join(tabs) + "".join("; " + x for x in a[8].split("; ")[2:]) + f"; also listed as {b[0]} (z={b[3]})"
    merged[k] = a
rows = list(merged.values())
assert len(rows) == 113, len(rows)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
