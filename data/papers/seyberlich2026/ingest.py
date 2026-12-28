"""Build objects.csv for Seyberlich & Bosman 2026 (submitted to A&A; arXiv:2608.05267),
"Where did all the Little Red Dots go? The abundance of LRD analogues among objects with broad lines at z < 0.35"
(Seyberlich, L., Bosman, S. E. I.).

Raw file:
  arxiv_2608.05267.src   arXiv LaTeX source (tar.gz, v2), https://arxiv.org/e-print/2608.05267
      SHA-256 053d9edec6ea882fccdf36ce060a10cd26ce571d8063219abbb6fb9ef223c6e2
  main.tex Table "Basic properties of the selected local LRD analogues" (tab:analogues_props_basic):
  SDSS Name, RA, DEC (deg), z.

All nine are SDSS broad-line objects (parent catalogue Liu+19, SDSS DR7, z < 0.35) with SDSS/eBOSS
spectra; "all nine sources show ... clear broad Halpha lines" (Sect. 4.1 "General properties").

Usage: python -I ingest.py <rawdir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "arxiv_2608.05267.src") as tf:
    tex = tf.extractfile("main.tex").read().decode("utf-8")
assert "and identify nine local LRD analogues" in tex
assert "all nine sources show large Balmer decrements" in tex and "clear broad H$\\alpha$ lines" in tex

seg = tex[tex.index(r"\label{tab:analogues_props_basic}"):]
seg = seg[seg.index(r"\hline", seg.index("SDSS Name")) + len(r"\hline"):seg.index(r"\end{tabular}")]
rows = []
for line in seg.split(r"\\"):
    line = re.sub(r"(?<!\\)%.*", "", line).replace(r"\hline", "").strip()
    if not line:
        continue
    c = [x.strip().replace("$-$", "-") for x in line.split("&")]
    assert len(c) == 4, c
    name, ra, dec, z = c
    assert re.fullmatch(r"J\d{4}[+-]\d{4}", name), name
    notes = f"SDSS {name}; Table RA/Dec {ra} {dec}"
    if name == "J1025+1402":
        notes += "; previously known local LRD analogue 'The Egg' (Lin+25, Ji+25)"
    rows.append([name, f"{float(ra):.7f}", f"{float(dec):.7f}", z, "spec", "SDSS", "1", "ground", "1", notes])

assert len(rows) == 9, len(rows)
ids = [r[0] for r in rows]
assert len(set(ids)) == len(ids)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
