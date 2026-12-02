"""Build objects.csv for Casey et al. 2026 (Local Red Dots: LRD-like quasars in SDSS DR16Q).

Raw file (in the directory given as argv[1]):
  apjaea419t1_mrt.txt   ApJ 1009, 220 machine-readable Table 1 "The photometrically selected LoRDs"
                        (https://content.cld.iop.org/journals/0004-637X/1009/2/220/revision1/apjaea419t1_mrt.txt):
                        SDSS name, z (DR16Q), log L_bol, V-shape flag (True/False/blank = too noisy), beta_UV,
                        beta_opt, log L_X (2-10 keV, XMM-Newton), upper-limit flag.
Positions come from the SDSS J-names (hhmmss.ss+ddmmss.s; SDSS truncates, so names sit <0.15" from the
catalogue position). lrd=1 for the 244 V-shaped LoRDs; others empty (V-shape result in the notes).
xray: det if log L_X is given and not an upper limit, nondet if an upper limit, empty if no XMM coverage.

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import warnings
from pathlib import Path

import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.table import Table

warnings.simplefilter("ignore")  # '[10-7W]' units do not parse; irrelevant here
raw = Path(sys.argv[1])
t = Table.read(raw / "apjaea419t1_mrt.txt", format="ascii.cds")
assert len(t) == 1295 and len(set(t["Name"])) == 1295

names = [str(n).strip() for n in t["Name"]]
parts = [re.fullmatch(r"SDSS J(\d{2})(\d{2})(\d{2}\.\d{2})([+-])(\d{2})(\d{2})(\d{2}\.\d)", n).groups() for n in names]
c = SkyCoord([f"{p[0]}h{p[1]}m{p[2]}s" for p in parts], [f"{p[3]}{p[4]}d{p[5]}m{p[6]}s" for p in parts], frame="icrs")

out = Path(__file__).with_name("objects.csv")
n_v = 0
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "xray", "notes"])
    for name, r, ra, dec in zip(names, t, c.ra.deg, c.dec.deg):
        v = str(r["VShape"])
        assert v in ("True", "False", "--"), v
        n_v += v == "True"
        sample = "red1" if r["z"] >= 0.68 else "red2"
        if r["logLX"] is None or str(r["logLX"]) == "--":
            xray = ""
        else:
            xray = "nondet" if str(r["UppLim"]) == "True" else "det"
        vs = {"True": "V-shaped (V-LoRD)", "False": "not V-shaped", "--": "SDSS spectrum too noisy for V-shape fit"}[v]
        w.writerow([name, f"{ra:.6f}", f"{dec:.6f}", f"{r['z']:.2f}", "spec", "SDSS",
                    "1" if v == "True" else "", "ground", xray, f"local {sample}; {vs}"])
print(f"wrote {out} ({len(t)} rows, {n_v} V-shaped lrd=1)")
