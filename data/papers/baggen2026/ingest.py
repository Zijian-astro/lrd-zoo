"""Build objects.csv for Baggen et al. 2026, "Connecting the Dots: UV-Bright Companions of Little Red Dots as
Lyman-Werner Sources Enabling Direct Collapse Black Hole Formation" (ApJL 1002, L4; arXiv:2602.02702).

Raw file: arXiv source (https://arxiv.org/e-print/2602.02702), sample701_V2.tex
  Table 1 (tab:lrd_sample): LRD systems with candidate companions: ID, R.A., Decl., z, mu, N_comp, ...
  Appendix table (tab:appendix_table): sources with no identified companion: ID, RA, DEC, z
Every row is a spectroscopically confirmed LRD (the paper keeps only secure spectroscopic redshifts).
The three images of the triply lensed A2744 LRD (UNCOVER-13123/15383/16594, marked with a dagger) are
separate rows, as published.

Usage: python ingest.py <dir with sample701_V2.tex>
"""
import csv
import re
import sys
from pathlib import Path

tex = (Path(sys.argv[1]) / "sample701_V2.tex").read_text()
t1 = tex[tex.index(r"\begin{table*}[t]"):tex.index(r"\label{tab:lrd_sample}")]
t2 = tex[tex.index(r"\label{tab:lrd_sample}"):tex.index(r"\label{tab:appendix_table}")]
row = re.compile(r"^\s*([A-Za-z][\w-]*)(\$\^\{?(\\dagger|\*)\}?\$)?\s*&\s*([0-9.]+)\s*&\s*(-?[0-9.]+)\s*&\s*([0-9.]+)\s*(&.*)?\\\\", re.M)

FIELD = {"UNCOVER": "Abell2744", "A68": "Abell68", "A383": "Abell383", "GOODS": "GOODS-N", "J1148": "J1148",
         "J0100": "J0100", "J0148": "J0148", "J1120": "J1120"}
rows = []
for part, tab in ((t1, 1), (t2, 2)):
    for m in row.finditer(part):
        name, mark, ra, dec, z, rest = m.group(1), m.group(3), m.group(4), m.group(5), m.group(6), m.group(7)
        prefix = name.split("-")[0]
        field = FIELD.get(prefix, prefix)
        if prefix in ("GOODS", "JADES"):
            field = "GOODS-N" if float(dec) > 0 else "GOODS-S"
        if prefix == "CEERS":
            field = "EGS"
        note = f"Table {'1' if tab == 1 else 'A1 (no companion)'}"
        if tab == 1:
            cells = [c.strip() for c in rest.strip("& ").split("&")]
            note += f"; mu={cells[0]}; N_comp={cells[1]}"
        if mark == r"\dagger":
            note += "; image of the triply lensed A2744 LRD"
        if mark == "*":
            note += "; has additional confirmed companions (Torralba+26)"
        rows.append([name, ra, dec, z, "spec", field, "1", note])

ids = [r[0] for r in rows]
assert len(rows) == len(set(ids)) == 85, len(rows)
assert "A68-LRD1" in ids and "A383-LRD1" in ids
out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
