"""Build objects.csv for Feeney, Kavanagh & Regan 2024 (arXiv:2409.13441, not published in a journal),
"Searching For JWST's Little Red Dots".

Raw files:
  arxiv_2409.13441.src   arXiv LaTeX source (tar.gz, v1, the only version), https://arxiv.org/e-print/2409.13441
                         SHA-256 689824f9f5b19643ecb01ad48b375f0aa9439831f3a1c1e59f329fc1775b6e86
                         member main.tex, Table tab:Coords "The Program ID, coordinates (measured in F277W),
                         redshift and AGN Fraction of our LRD candidates": PID, RA, DEC (decimal degrees),
                         z_phot (EAZY), CIGALE AGN fraction.

The table gives no object identifiers, so ids are F24-<row number in the table> (01-14); the JWST program
ID is kept in notes. All 14 are called (candidate) LRDs (abstract, Section "LRD Sample Selection"):
F444W-F277W > 1.5, compact, V-shaped SED; photometric redshifts only.

Usage: python -I ingest.py <rawdir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "arxiv_2409.13441.src") as tf:
    tex = tf.extractfile("main.tex").read().decode("utf-8")
assert "This resulted in 14 candidate LRDs across all datasets." in tex

end = tex.index(r"\label{tab:Coords}")
start = tex.rindex(r"\begin{tabular}", 0, end)
seg = tex[start:tex.index(r"\end{tabular}", start)]
seg = seg[seg.index(r"\hline", seg.index("AGN Fraction")) + len(r"\hline"):]
rows = []
for line in seg.split(r"\\"):
    line = re.sub(r"(?<!\\)%.*", "", line).replace(r"\hline", "").strip()
    if not line:
        continue
    c = [x.strip() for x in line.split("&")]
    assert len(c) == 5, c
    pid, ra, dec, z, fagn = c
    assert pid.isdigit(), pid
    float(ra), float(dec), float(z)
    n = len(rows) + 1
    notes = f"row {n} of the paper's Table (no ID given); JWST PID {pid}; CIGALE AGN fraction " + (
        fagn if fagn != "-" else "not given (SED not well fit)")
    rows.append([f"F24-{n:02d}", ra, dec, z, "phot", "1", notes])

assert len(rows) == 14, len(rows)  # "Overall, we identified 14 LRDs" (abstract)
assert len({(r[1], r[2]) for r in rows}) == 14
assert sum("not given" in r[-1] for r in rows) == 3  # three z_phot > 11 candidates could not be fit

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "lrd", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
