"""Build objects.csv for Barger & Cowie 2026, "Double Dots: Compact Pairs Mark Little Red Dots and
High-Redshift Broad-line AGNs" (arXiv:2605.27903).

Raw file: arXiv source (https://arxiv.org/e-print/2605.27903), ms.tex
  Table 1 (tab:full_data), Compact Pairs Sample: ID (0-61; even = primary, odd = its companion), offset,
  R.A., Decl., FWHM, z_phot, z_spec, Class (previously identified BLAGN or LRD), v shape (meets the
  Kocevski+25 LRD v-shape criterion).
Each member of a pair is one row (31 pairs, 62 rows), named DD<ID> as in the text. Redshifts are listed only
for the primary member; z = z_spec if given, else z_phot. lrd=1 if the member is v-shaped or was previously
classified as an LRD; otherwise empty (the paper does not call it a non-LRD).

Usage: python ingest.py <dir with ms.tex>
"""
import csv
import sys
from pathlib import Path

tex = (Path(sys.argv[1]) / "ms.tex").read_text()
i = tex.index(r"\label{tab:full_data}")
body = tex[tex.index(r"\startdata", i) + len(r"\startdata"):tex.index(r"\enddata", i)]
DOTS = r"$\cdots$"


def val(c):
    c = c.strip()
    return "" if c == DOTS else c.replace("$", "")


rows = []
for line in body.split("\\\\"):
    cells = [c.strip() for c in line.split("&")]
    if len(cells) != 9:
        continue
    n, off, ra, dec, fwhm, zp, zs, cls, vs = (val(c) for c in cells)
    float(ra), float(dec)
    z, zt = (zs, "spec") if zs else ((zp, "phot") if zp else ("", ""))
    lrd = "1" if (vs == "yes" or cls == "LRD") else ""
    note = ("primary" if int(n) % 2 == 0 else f"companion of DD{int(n) - 1}") + (f"; pair offset {off} arcsec" if off else "")
    note += f"; FWHM {fwhm} arcsec"
    if cls:
        note += f"; previously identified {cls}"
    if vs == "yes":
        note += "; v-shaped"
    rows.append([f"DD{n}", ra, dec, z, zt, "Abell2744", lrd, note])

assert len(rows) == 62 and [r[0] for r in rows] == [f"DD{k}" for k in range(62)]
out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
