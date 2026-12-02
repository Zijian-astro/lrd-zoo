"""Build objects.csv for Gupta et al. 2026, "A Rapid Evolution in the Observed Mbh/M* Relation at z > 3 Revealed
via Spectro-photometric SED-Modeling" (arXiv:2605.30414).

Raw file: arXiv source (https://arxiv.org/e-print/2605.30414), z-overmassive-agn.tex
  "BL AGN sample information" (29 rows): Source ID, R.A., Decl. (deg), z, LRD (1/0), log M_BH, ...
  "Source information for the literature BL AGN sample" (5 rows): Source ID, R.A., Decl., z, log M_BH,
  log M*, LRD, Reference -- comparison objects taken from other papers (reference in the notes).
lrd from the LRD column of each table. (The paper's Zenodo record 20419666 has the same tables.)

Usage: python ingest.py <dir with z-overmassive-agn.tex>
"""
import csv
import sys
from pathlib import Path

tex = (Path(sys.argv[1]) / "z-overmassive-agn.tex").read_text()
REFS = {"akins_strong_2025": "Akins+25", "arevalo-gonzalez_agn_2026": "Arevalo-Gonzalez+26"}
FIELD = {"CEERS": "EGS", "RUBIES-EGS": "EGS", "RUBIES-UDS": "UDS", "RUBIES": "UDS", "JADES": "", "COS": "COSMOS",
         "CAPERS": "", "UNCOVER": "Abell2744", "GN": "GOODS-N", "GS": "GOODS-S"}


def body(caption):
    i = tex.index(caption)
    return tex[tex.index(r"\startdata", i) + len(r"\startdata"):tex.index(r"\enddata", i)]


def field(sid, ra, dec):
    f = next((v for k, v in FIELD.items() if sid.startswith(k)), "")
    if not f:
        f = "GOODS-N" if dec > 60 else "GOODS-S" if dec < -27 else "COSMOS" if 149 < ra < 151 else "UDS" if 34 < ra < 35 else "EGS" if 214 < ra < 216 else ""
    return f


rows = []
for line in body("BL AGN sample information.").split("\\\\"):
    c = [x.strip() for x in line.split("&")]
    if len(c) < 5 or c[0] == r"\nodata":
        continue
    sid, ra, dec, z, lrd = c[:5]
    assert lrd in ("0", "1"), c
    rows.append([sid, ra, dec, z, "spec", field(sid, float(ra), float(dec)), lrd, "BL AGN sample"])
n_main = len(rows)
for line in body("Source information for the literature BL AGN sample.").split("\\\\"):
    c = [x.strip() for x in line.split("&")]
    if len(c) < 8 or c[0] == r"\nodata":
        continue
    sid, ra, dec, z, lrd = c[0], c[1], c[2], c[3], c[6]
    ref = c[7].replace(r"\citetalias{", "").rstrip("}")
    rows.append([sid, ra, dec, z, "spec", field(sid, float(ra), float(dec)), lrd, f"literature BL AGN sample ({REFS.get(ref, ref)})"])

print("main", n_main, "literature", len(rows) - n_main)
assert n_main == 29 and len(rows) == 34 and len({r[0] for r in rows}) == 34
out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
