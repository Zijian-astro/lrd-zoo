"""Build objects.csv for Sneppen et al. 2026, "Inside the cocoon: a comprehensive explanation of the spectra
of Little Red Dots" (arXiv:2601.18864).

Raw file: arXiv source (https://arxiv.org/e-print/2601.18864), aa62819-26corr.tex
  Table tab:msaid_targets "NIRSpec target sample": ID (1-53), z, MSAID (DAWN JWST Archive mask_program_source),
  alpha (deg), delta (deg) -- positions printed to 4 decimals (~0.4 arcsec).
id = the DJA MSAID as printed (without the asterisk that marks G395H/G235H spectra); the paper's running
number and the grating go to the notes.

Usage: python ingest.py <dir with aa62819-26corr.tex>
"""
import csv
import re
import sys
from pathlib import Path

tex = (Path(sys.argv[1]) / "aa62819-26corr.tex").read_text()
i = tex.index(r"\label{tab:msaid_targets}")
body = tex[i:tex.index(r"\end{tabular}", i)]
row = re.compile(r"^\s*(\d+)\s*&\s*([0-9.]+)\s*&\s*(\S+)\s*&\s*([0-9.]+)\s*&\s*(-?[0-9.]+)\s*\\\\", re.M)
FIELDS = [("uds", "UDS"), ("abell2744", "Abell2744"), ("uncover", "Abell2744"), ("gds", "GOODS-S"), ("gdn", "GOODS-N"),
          ("egs", "EGS"), ("ceers", "EGS"), ("fresco-gn", "GOODS-N"), ("fresco-gs", "GOODS-S"), ("cos", "COSMOS"), ("glimpse", "AS1063"), ("macs", "MACS")]
rows = []
for m in row.finditer(body):
    n, z, msa, ra, dec = m.groups()
    msa = msa.replace("\\_", "_")
    hires = msa.endswith("$^*$")
    msa = msa.replace("$^*$", "")
    field = next((v for k, v in FIELDS if k in msa.split("_")[0]), "")
    note = f"ID {n} in the paper" + ("; G395H/G235H grating" if hires else "; G395M/G235M grating")
    rows.append([msa, ra, dec, z, "spec", field, "1", "NIRSpec/grating", note])

assert [int(r[8].split()[1].rstrip(';')) for r in rows] == list(range(1, 54)), len(rows)
out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
