"""Build objects.csv for Rinaldi et al. 2025 ("Not Just a Dot": UV morphology of 99 LRDs in the GOODS fields).

Raw file (in the directory given as argv[1]):
  src   arXiv LaTeX source of 2411.14383v2 (https://arxiv.org/e-print/2411.14383), a gzipped tar;
        member manuscript.tex, deluxetable tab:sources "List of the photometrically selected LRDs in the GOODS
        fields" (two side-by-side column blocks, GOODS-N then GOODS-S: JADES ID, NIRCam ID, redshift, RA, Dec;
        a '*' on the redshift marks a spectroscopic redshift).

Usage: python ingest.py <raw dir>
"""
import csv
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("manuscript.tex").read().decode("utf-8")
i = tex.index(r"\label{tab:sources}")
body = tex[tex.index(r"\startdata", i) + len(r"\startdata"):tex.index(r"\enddata", i)]

rows = []
for line in body.split(r"\\"):
    cells = [c.strip() for c in line.split("&")]
    if len(cells) != 10:
        continue
    for blk in (cells[:5], cells[5:]):
        if blk[0] == "---":
            continue
        name, nid, z, ra, dec = blk
        assert name.startswith(("JADES-GN+", "JADES-GS+")), blk
        spec = z.endswith("*")
        z = z.rstrip("*").strip()
        float(z), float(ra), float(dec)
        rows.append((name, nid, ra, dec, z, "spec" if spec else "phot", "GOODS-N" if "-GN+" in name else "GOODS-S"))
gn = sum(r[6] == "GOODS-N" for r in rows)
assert len(rows) == 99 and len({r[0] for r in rows}) == 99, (len(rows), gn)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "notes"])
    for name, nid, ra, dec, z, zt, field in rows:
        w.writerow([name, ra, dec, z, zt, field, f"NIRCam ID {nid}"])
print(f"wrote {out} ({len(rows)} rows: {gn} GOODS-N, {len(rows) - gn} GOODS-S)")
