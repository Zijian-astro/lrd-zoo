"""Build objects.csv for Leung et al. 2025 (SEDs of 88 LRDs with PRIMER MIRI imaging).

Raw file (in the directory given as argv[1]):
  apjadfccet2_mrt.txt  ApJ 992, 26 machine-readable Table 2 "SED results"
                       (https://content.cld.iop.org/journals/0004-637X/992/1/26/revision1/apjadfccet2_mrt.txt):
                       ID, RA, Dec, z_phot, z_spec (-1 = none), F770W, F1800W (negative = 5 sigma upper limit),
                       galaxy-only / AGN-only / hybrid SED-fit results.
The 88 rows match the published abstract. (The authors' GitHub file geneckleung/lrd_primer_miri, commit 5bd21110c5,
is an earlier 100-row version and is not used.)

Usage: python ingest.py <raw dir>
"""
import csv
import sys
import warnings
from pathlib import Path

from astropy.table import Table

warnings.simplefilter("ignore")
raw = Path(sys.argv[1])
t = Table.read(raw / "apjadfccet2_mrt.txt", format="ascii.cds")
assert len(t) == 88 and len(set(t["ID"])) == 88

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "notes"])
    for r in t:
        sid = str(r["ID"]).strip()
        field = {"COS": "COSMOS", "UDS": "UDS"}[sid.split("-")[0]]
        has_zs = float(r["zspec"]) > 0
        z, zt = (r["zspec"], "spec") if has_zs else (r["zphot"], "phot")
        f18 = float(r["F1800W"])
        note = "F1800W detected" if f18 > 0 else ""
        w.writerow([f"PRIMER-{sid}", f"{r['RAdeg']:.6f}", f"{r['DEdeg']:.6f}", f"{z:.2f}", zt, field, note])
print(f"wrote {out} ({len(t)} rows)")
