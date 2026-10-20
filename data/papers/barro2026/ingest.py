"""Build objects.csv for Barro et al. 2026 (photometric selection of LRDs in the MIRI fields of PRIMER and JADES).

Raw files (in the directory given as argv[1]):
  apjae0704t2_mrt.txt  ApJ 997, 48 machine-readable Table 2 "The PRIMER-COSMOS, PRIMER-UDS and JADES field data sets"
                       (https://content.cld.iop.org/journals/0004-637X/997/1/48/revision1/apjae0704t2_mrt.txt):
                       172 F770W-detected LRDs (field, ID, RA, Dec, z_phot, z_spec, F770W, UV-NIR colour, masses).
  src                  arXiv LaTeX source of 2412.01887v1 (https://arxiv.org/e-print/2412.01887), a gzipped tar;
                       member tab1.tex, Table 1 (label tab:lrd18): the 17 F1800W-detected LRDs (ID, RA, Dec,
                       z_phot, z_spec, F770W, F1800W, colours), in three blocks: PRIMER-COSMOS, PRIMER-UDS, JADES.
The two tables are disjoint (checked). The ~59 LRDs not detected in MIRI are not tabulated in either.

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import tarfile
import warnings
from pathlib import Path

from astropy.table import Table

warnings.simplefilter("ignore")
raw = Path(sys.argv[1])
t = Table.read(raw / "apjae0704t2_mrt.txt", format="ascii.cds")
assert len(t) == 172
FIELD = {"UDS": ("PRIMER-UDS", "UDS"), "COSMOS": ("PRIMER-COSMOS", "COSMOS"), "JADES": ("JADES", "GOODS-S")}

rows = []
for r in t:
    prefix, field = FIELD[str(r["Field"]).strip()]
    zs = r["zSpec"]
    has_zs = zs is not None and str(zs) != "--"
    rows.append((f"{prefix}-{int(r['ID'])}", f"{r['RAdeg']:.8f}", f"{r['DEdeg']:.8f}",
                 f"{zs:.4f}" if has_zs else f"{r['zPhot']:.2f}", "spec" if has_zs else "phot", field,
                 "F770W detected (MRT Table 2)"))

with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("tab1.tex").read().decode("utf-8")
body = tex[tex.index(r"\hline") + len(r"\hline"):tex.index(r"\end{tabular}")]
blocks = [b for b in body.split(r"\hline") if "&" in b]
assert len(blocks) == 3
n1 = 0
for (prefix, field), blk in zip((FIELD["COSMOS"], FIELD["UDS"], FIELD["JADES"]), blocks):
    for line in blk.split(r"\\"):
        cells = [c.strip() for c in line.split("&")]
        if len(cells) != 9:
            continue
        sid = re.match(r"(\d+)", cells[0]).group(1)
        ra, dec, zp, zs = cells[1], cells[2], cells[3], cells[4]
        float(ra), float(dec), float(zp)
        n1 += 1
        rows.append((f"{prefix}-{sid}", ra, dec, zs if zs != "-" else zp, "spec" if zs != "-" else "phot", field,
                     "F770W and F1800W detected (Table 1, arXiv v1)"))
assert n1 == 17, n1
assert len({r[0] for r in rows}) == 189

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
