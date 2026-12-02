"""Build objects.csv for Zhang, J. et al. 2025 (broad Halpha emitters in GOODS-N from CONGRESS, FRESCO and JADES).

Raw file (in the directory given as argv[1]):
  src   arXiv LaTeX source of 2505.02895v2 (https://arxiv.org/e-print/2505.02895), a gzipped tar;
        Tables/Tab1_Congress.tex (10 broad Halpha emitters from the CONGRESS F444W grism: JADES DR2 ID, RA, Dec,
        z_spec, flux, FWHM, F356W) and Tables/Tab2_Fresco.tex (9 from the FRESCO F444W grism; ..., F444W).
Table note b marks the sources new in this paper; the others are from Covelo-Paz+24 (CONGRESS) or Matthee+24 (FRESCO).

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
rows = []
with tarfile.open(raw / "src") as tf:
    for member, survey, prev, mag_col in (("Tables/Tab1_Congress.tex", "CONGRESS", "Covelo-Paz+24", None),
                                          ("Tables/Tab2_Fresco.tex", "FRESCO", "Matthee+24", 8)):
        tex = tf.extractfile(member).read().decode("utf-8")
        body = tex[tex.index(r"\startdata") + len(r"\startdata"):tex.index(r"\enddata")]
        for chunk in body.split(r"\\"):
            chunk = " ".join(chunk.split())
            if not chunk:
                continue
            cells = [c.strip() for c in chunk.split("&")]
            new = r"\tablenotemark{b}" in cells[0]
            sid = cells[0].replace(r"\tablenotemark{b}", "").strip()
            assert re.fullmatch(r"GN-\d+", sid), cells
            ra, dec, z = cells[1], cells[2], cells[3]
            float(ra), float(dec), float(z)
            mag = cells[mag_col] if mag_col else ""
            if mag:
                float(mag)
            note = f"{survey} grism; " + ("new in this paper" if new else f"previously reported by {prev}")
            rows.append((f"JADES-{sid}", ra, dec, z, mag, note))
assert len(rows) == 19 and len({r[0] for r in rows}) == 19, len(rows)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "spec", "broad_line", "f444w", "notes"])
    for sid, ra, dec, z, mag, note in rows:
        w.writerow([sid, ra, dec, z, "grism", "GOODS-N", "NIRCam/grism", "1", mag, note])
print(f"wrote {out} ({len(rows)} rows)")
