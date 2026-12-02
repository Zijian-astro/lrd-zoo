"""Build objects.csv for Stone et al. 2026, "NEXUS: Spectral Variability of Little Red Dots and Blue Active
Galactic Nuclei at 2 < z < 6" (arXiv:2608.01647).

Raw file: arXiv source (https://arxiv.org/e-print/2608.01647), Table1.txt (input by sample701.tex)
  "Properties of the BLAGN/LRD Sample": Name (NEXUS EDR ID), DR1 ID, R.A., Decl., z, log L_Ha,
  Ha/Hb, normalization, max(|Delta F_Ha|), N_reliable -- in two blocks, "LRDs" and "BLAGNs".
lrd=1 for the LRD block, 0 for the BLAGN block; all rows are broad-line AGN (broad_line=1).
Bold names (objects in the Halpha variability analysis) and table notes a/b/c go to the notes; the
variability amplitude is noted but no variable flag is set.

Usage: python ingest.py <dir with Table1.txt>
"""
import csv
import re
import sys
from pathlib import Path

tex = (Path(sys.argv[1]) / "Table1.txt").read_text()
body = tex[tex.index(r"\startdata"):tex.index(r"\enddata") if r"\enddata" in tex else tex.index(r"\tablecomments")]
NOTES = {"a": "z corrected from Zhuang+25", "b": "LRD candidate in Zhuang+25, confirmed BLAGN by Pan+26",
         "c": "cool LRD in Pan+26"}
rows, lrd = [], None
for line in body.split("\n"):
    if "large LRDs" in line:
        lrd = "1"
        continue
    if "large BLAGNs" in line:
        lrd = "0"
        continue
    c = [x.strip() for x in line.rstrip().rstrip("\\").split("&")]
    if len(c) != 10:
        continue
    marks = re.findall(r"\\tablenotemark\{(\w)\}", line)
    name = re.sub(r"\\tablenotemark\{\w\}", "", c[0])
    bold = name.startswith(r"\textbf{")
    name = name.replace(r"\textbf{", "").rstrip("}")
    z = re.sub(r"\\tablenotemark\{\w\}", "", c[4]).strip()
    note = f"NEXUS DR1 ID {c[1]}"
    if bold:
        note += "; in the Halpha variability analysis"
    if c[8] != r"\nodata":
        note += f"; max|dF_Ha| = {c[8]}"
    note += f"; N_reliable {c[9]}"
    note += "".join(f"; {NOTES[m]}" for m in marks)
    rows.append([name, c[2], c[3], z, "spec", "NEP", lrd, "NIRSpec", "1", note])

print("LRDs", sum(r[6] == "1" for r in rows), "BLAGNs", sum(r[6] == "0" for r in rows))
assert len(rows) == len({r[0] for r in rows}) == 32
out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
