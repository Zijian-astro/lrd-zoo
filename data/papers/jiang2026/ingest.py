"""Build objects.csv for Jiang, D. et al. 2026 (COSMOS-3D: broad Paschen-line AGN at 1<z<3).

Raw file (in the directory given as argv[1]):
  apjae6cd7t5_mrt.txt   ApJ 1004, 92 machine-readable Table 5 "Measured Properties of the Paschen-line AGNs"
                        (https://content.cld.iop.org/journals/0004-637X/1004/1/92/revision1/apjae6cd7t5_mrt.txt):
                        COSMOS2025 ID, RA, Dec, z, Paschen line (PaA/PaB), F444W mag, line FWHM, line and AGN
                        luminosities, AGN fractions, L_bol, E(B-V), alpha_OX.
alpha_OX is "derived directly from the observed X-ray flux" (Sect. 6) and is given for 52 rows, the number the paper
reports as detected in the Chandra COSMOS Legacy catalogue, so xray=det for those rows and empty otherwise.

Usage: python ingest.py <raw dir>
"""
import csv
import sys
import warnings
from pathlib import Path

import numpy as np
from astropy.table import Table

warnings.simplefilter("ignore")  # the MRT's '10-7W' log-luminosity units do not parse; irrelevant here
raw = Path(sys.argv[1])
t = Table.read(raw / "apjae6cd7t5_mrt.txt", format="ascii.cds")
assert len(t) == 62 and len(set(t["ID"])) == 62, len(t)
lines = [str(x).strip() for x in t["LineID"]]
assert lines.count("PaA") == 44 and lines.count("PaB") == 18, (lines.count("PaA"), lines.count("PaB"))
has_x = ~np.ma.getmaskarray(t["alphaOX"])
assert has_x.sum() == 52, has_x.sum()

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "spec", "broad_line", "xray", "f444w", "notes"])
    for r, line, x in zip(t, lines, has_x):
        name = {"PaA": "Paalpha", "PaB": "Pabeta"}[line]
        w.writerow([f"COSMOS2025-{r['ID']}", f"{r['RAdeg']:.5f}", f"{r['DEdeg']:.5f}", f"{r['z']:.4f}", "grism", "COSMOS",
                    "NIRCam/grism", "1", "det" if x else "", f"{r['F444Wmag']:.3f}",
                    f"broad {name} FWHM {r['FWHM']} km/s"])
print(f"wrote {out} ({len(t)} rows, {has_x.sum()} with alpha_OX)")
