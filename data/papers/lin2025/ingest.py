"""Build objects.csv for Lin et al. 2025 (ApJ, accepted; DOI 10.3847/1538-4357/ae1b9b; arXiv:2504.08039),
"Bridging Quasars and Little Red Dots: Insights into Broad-Line AGNs at z=5-8 from the First JWST
COSMOS-3D Dataset".

Raw files:
  arxiv_2504.08039.src   arXiv LaTeX source (tar.gz, v2 = accepted version), https://arxiv.org/e-print/2504.08039
                         SHA-256 3a056a22de95bf81524433d955905d15f65176e16e138fd00128826e5fa5bb52
                         member 03_Result.tex, Table "Broad Halpha and Hbeta emitters in this work" (tab:property):
                         ID, RA, Dec (decimal degrees, 4 decimals), z, F444W mag, FWHM, L_broad, M_BH, M_UV, beta_opt.

All 13 are broad-line AGN selected from NIRCam F444W grism spectra (Section "Sample selection", criteria 5-6: FWHM > 1000 km/s,
S/N > 5), so broad_line=1, spec=NIRCam/grism and z_type=grism. Section "Variability": none of the 13 shows
significant rest-UV variability between the COSMOS-Web and COSMOS-3D F115W epochs, so variable=0.
The sample is broader than LRDs: the paper only says that the 10 objects with beta_opt > 0 have SEDs "more
similar to LRDs" (Section "SED shapes" text and Conclusions); it does not classify individual objects as LRDs, so lrd is left
empty and beta_opt is given in notes.

Usage: python -I ingest.py <rawdir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "arxiv_2504.08039.src") as tf:
    tex = tf.extractfile("03_Result.tex").read().decode("utf-8")
assert "exhibit no significant variability" in tex

end = tex.index(r"\label{tab:property}")
start = tex.rindex(r"\begin{tabular}", 0, end)
seg = tex[start:tex.index(r"\end{tabular}", start)]
seg = seg[seg.index(r"\hline", seg.index("(km s")) + len(r"\hline"):]
rows = []
for line in seg.split(r"\\"):
    line = re.sub(r"(?<!\\)%.*", "", line).replace(r"\hline", "").strip()
    if not line:
        continue
    c = [x.strip() for x in line.split("&")]
    assert len(c) == 10, c
    star = r"^{\star}" in c[0]
    oid = c[0].replace(r"$^{\star}$", "").strip()
    assert oid.isdigit(), oid
    ra, dec, z = c[1], c[2], c[3]
    float(ra), float(dec), float(z)
    m = re.match(r"\$([0-9.]+)\\pm", c[4])
    f444w = m.group(1)
    beta = c[9].replace("$", "").replace(r"\pm", "+/-").replace(" ", "")
    line_name = "Hbeta" if star else "Halpha"
    notes = f"COSMOS-3D ID {oid}; broad {line_name}; beta_opt={beta}"
    if star:
        notes += "; C3D-z7AGN-1"
    rows.append([f"C3D-{oid}", ra, dec, z, "grism", "COSMOS", "", "NIRCam/grism", "1", "0", f444w, notes])

assert len(rows) == 13, len(rows)  # "We report the discovery of 13 broad-line AGNs" (abstract)
assert len({r[0] for r in rows}) == 13
assert sum("Hbeta" in r[-1] for r in rows) == 1  # 12 broad Halpha + 1 broad Hbeta (Section "Sample selection")
assert sum(not r[-1].split("beta_opt=")[1].startswith("-") for r in rows) == 10  # 10 with beta_opt > 0

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "variable", "f444w", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
