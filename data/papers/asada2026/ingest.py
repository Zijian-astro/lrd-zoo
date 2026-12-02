"""Build objects.csv for Asada et al. 2026 (UV continuum and Balmer lines of 27 spectroscopic LRDs + 7 LBDs).

Raw file (in the directory given as argv[1]):
  src   arXiv LaTeX source of 2601.10573v4 (https://arxiv.org/e-print/2601.10573), a gzipped tar;
        member sample701.tex, deluxetable tab:sample_lrds "LRDs and LBDs used in this work"
        (DJA root, PID, DJA ID, RA, Dec, z_spec, L_UV, L_Halpha broad/narrow), split into an LRD block (27)
        and an LBD block (7, the paper's non-V-shaped broad-line control sample).

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("sample701.tex").read().decode("utf-8")

FIELD = [("capers-cos", "COSMOS"), ("cosmos", "COSMOS"), ("rubies-egs", "EGS"), ("capers-egs", "EGS"),
         ("ceers", "EGS"), ("rubies-uds", "UDS"), ("gto-wide-uds", "UDS"), ("jades-gds", "GOODS-S"),
         ("gds-", "GOODS-S"), ("jades-gdn", "GOODS-N"), ("uncover", "Abell2744"), ("nexus", "NEP"),
         ("macs1149", "MACS1149"), ("macs1423", "MACS1423"), ("abell370", "Abell370"), ("macsj0647", "MACS0647")]

i = tex.index(r"\label{tab:sample_lrds}")
body = tex[tex.index(r"\startdata", i) + len(r"\startdata"):tex.index(r"\enddata", i)]
rows, block = [], None
for chunk in body.split(r"\\"):
    chunk = " ".join(chunk.replace(r"\hline", " ").split())
    m = re.search(r"\\multicolumn\{9\}\{c\}\{(LRDs|LBDs)\}", chunk)
    if m:
        block = m.group(1)
        continue
    if not chunk:
        continue
    cells = [c.strip() for c in chunk.split("&")]
    assert len(cells) == 9, cells
    root, pid, sid, ra, dec, z = cells[:6]
    z = re.match(r"\$([0-9.]+)_", z).group(1)
    float(ra), float(dec), float(z)
    field = next(f for p, f in FIELD if root.startswith(p))
    rows.append((f"{root}_{pid}_{sid}", ra, dec, z, field, "1" if block == "LRDs" else "0"))
assert len(rows) == 34 and sum(r[5] == "1" for r in rows) == 27, len(rows)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "notes"])
    for sid, ra, dec, z, field, lrd in rows:
        w.writerow([sid, ra, dec, z, "spec", field, lrd, "NIRSpec/PRISM", "1",
                    "" if lrd == "1" else "LBD (compact broad-line, not V-shaped; control sample)"])
print(f"wrote {out} ({len(rows)} rows, {sum(r[5] == '1' for r in rows)} lrd=1)")
