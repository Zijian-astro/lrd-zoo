"""Build objects.csv for Ma et al. 2026 (ground-based LRD candidates at 2<z<4 in the HSC-SSP UltraDeep fields).

Raw files (in the directory given as argv[1]):
  apjae4596t3_mrt.txt  ApJ 1000, 59 machine-readable Table "The sample of LRD candidates in the HSC-UltraDeep fields"
                       (https://content.cld.iop.org/journals/0004-637X/1000/1/59/revision1/apjae4596t3_mrt.txt):
                       HSC ID, RA, Dec (4 decimals), z_phot (max-likelihood and 16/50/84 quantiles), u..IRAC photometry.
  src                  arXiv LaTeX source of 2504.08032v1 (https://arxiv.org/e-print/2504.08032), a gzipped tar;
                       member main_update.tex, table "Photometric and Kinematic Measurements of DEEP23-z2LRD1"
                       (the spectroscopically confirmed candidate, in an HSC-Deep field, so not in the UltraDeep table).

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
t = Table.read(raw / "apjae4596t3_mrt.txt", format="ascii.cds")
assert len(t) == 182 and len(set(t["ID"])) == 182

# RA/Dec copied as printed in the fixed-width file (F8.4 / F7.4), not re-formatted from floats
text = (raw / "apjae4596t3_mrt.txt").read_text().splitlines()
start = max(i for i, l in enumerate(text) if l.startswith("-----")) + 1
printed = {l[0:17].strip(): (l[18:26].strip(), l[27:34].strip()) for l in text[start:] if l.strip()}
assert len(printed) == 182

with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("main_update.tex").read().decode("utf-8")
i = tex.index(r"\tablecaption{Photometric and Kinematic Measurements of \source}")
blk = tex[i:tex.index(r"\enddata", i)]
ra = re.search(r"^RA & deg & \$([0-9.]+)\$", blk, re.M).group(1)
dec = re.search(r"^Dec & deg & \$([-+0-9.]+)\$", blk, re.M).group(1)
zs = re.search(r"z_\\mathrm\{spec\}\$ & --- & \$([0-9.]+)\$", blk).group(1)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "notes"])
    for r in t:
        sid = str(r["ID"])
        pra, pdec = printed[sid]
        assert abs(float(pra) - r["RAdeg"]) < 1e-6 and abs(float(pdec) - r["DEdeg"]) < 1e-6
        field = "COSMOS" if r["RAdeg"] > 100 else "SXDS"
        w.writerow([f"HSC-{sid}", pra, pdec, f"{r['zPhot']:.4f}", "phot", field, "1", "", "", ""])
    w.writerow(["DEEP23-z2LRD1", ra, dec, zs, "spec", "DEEP23", "1", "ground", "1",
                "Magellan/FIRE broad Halpha (FWHM~2400 km/s); HSC-Deep field, not in the UltraDeep table"])
print(f"wrote {out} ({len(t) + 1} rows)")
