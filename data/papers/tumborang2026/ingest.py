"""Build objects.csv for Tumborang et al. 2026 (Euclid Collaboration): scaled-up LRDs/LBDs at z>4 in COSMOS.

Raw file (in the directory given as argv[1]):
  src   arXiv LaTeX source of 2604.16178v1 (https://arxiv.org/e-print/2604.16178), a gzipped tar;
        member main.tex, table "table:lrd_candidates" (the 16 Euclid LRD/LBD candidates: ID, RA, Dec,
        z_phot, beta_red, beta_blue, log M*).
The paper does not say which of the 16 are LRDs and which are LBDs; beta_red is copied into the notes
(beta_red > 0 is the paper's stricter "Cut 1", the rest pass only "Cut 2", beta_red > -1).

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("main.tex").read().decode("utf-8")

i = tex.index(r"\label{table:lrd_candidates}")
body = tex[tex.index(r"\cline{1-7}", i):tex.index(r"\end{tabular}", i)]
rows = []
for line in body.split(r"\\"):
    line = line.replace(r"\cline{1-7}", "").replace(r"\hline", "").strip()
    if not line:
        continue
    cells = [c.strip().strip("$") for c in line.split("&")]
    assert len(cells) == 7 and cells[0].isdigit(), cells
    sid, ra, dec, z, bred, bblue, mass = cells
    float(ra), float(dec), float(z), float(bred)
    rows.append((sid, ra, dec, z, bred))
assert len(rows) == 16, len(rows)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "notes"])
    for sid, ra, dec, z, bred in rows:
        cut = "Cut 1" if float(bred) > 0 else "Cut 2 only"
        w.writerow([f"Euclid-COSMOS-{sid}", ra, dec, z, "phot", "COSMOS", f"beta_red={bred} ({cut})"])
print(f"wrote {out} ({len(rows)} rows)")
