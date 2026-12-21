"""Build objects.csv for Yanagisawa et al. 2026 (submitted to ApJ; arXiv:2607.26269),
"ATLAS. II. Extremely High Incidence of Balmer Line Absorption with Predominant Blueshifts in LRDs:
Statistical Insights through Comparison with Type 1 AGNs"
(Yanagisawa, H., Ouchi, M., Kiyota, T., Ando, M., Harikane, Y., Kageura, Y., Nakane, M., Ono, Y., Takeda, Y.).

Raw file:
  arxiv_2607.26269.src   arXiv LaTeX source (tar.gz, v1), https://arxiv.org/e-print/2607.26269
      SHA-256 982390268ea8edad7c2eee166e2b1365f28cbaccb7b1d6b40816ca92f0c2a7fc
  Appendix Table "Reported Halpha Emission Properties of Balmer Absorbers" (emission_properties_table.tex,
  tab:balmer_emission_properties): ID, R.A., Decl. (deg), z, ..., Ref.

Only the rows with Ref = "this work" are kept: the 14 LRDs in which this paper detects Halpha
absorption (abstract: "14 objects exhibit Halpha absorption"). The other rows are a literature
compilation (JWST LRDs, local LRD analogues of Lin+25/26, and SDSS type-1 AGN of Shangguan+26).
z is the [OIII]5007 systemic redshift (Sect. 3). All 14 come from the broad-Halpha parent sample
observed with NIRSpec medium/high-resolution gratings (MSA or IFU), Sect. 2.

Usage: python -I ingest.py <rawdir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "arxiv_2607.26269.src") as tf:
    tex = tf.extractfile("emission_properties_table.tex").read().decode("utf-8")
    main = tf.extractfile("main.tex").read().decode("utf-8")
assert "Among 40 LRDs with broad H$\\alpha$ and [O~{\\sc iii}] obtained with medium- or high-resolution gratings, 14 objects exhibit H$\\alpha$ absorption" in main
assert "The systemic redshift is measured from [O\\,\\textsc{iii}]$\\lambda5007$" in main

body = tex[tex.index(r"\startdata") + len(r"\startdata"):tex.index(r"\enddata")]
rows = []
n_with_pos = 0
n_lrd_objects = 0
for line in body.split(r"\\"):
    line = re.sub(r"(?<!\\)%.*", "", line).strip()
    if not line:
        continue
    c = [x.strip() for x in line.split("&")]
    assert len(c) == 9, c
    if not c[1]:
        continue  # continuation row (other study / epoch of the object above)
    n_with_pos += 1
    n_lrd_objects += c[8] != "JS26"
    if c[8] != "this work":
        continue
    rows.append([c[0], f"{float(c[1]):.6f}", f"{float(c[2]):.6f}", c[3], "spec", "1", "NIRSpec/grating", "1",
                 f"Table 1 RA/Dec {c[1]} {c[2]} (5 decimals); Halpha absorption detected in this paper"])

# 14 this work + 31 literature LRD absorbers (JWST and local) + 6 SDSS type-1 AGN (JS26, comparison sample);
# Sect. 4.2: "the combined sample contains 46 absorption components in 45 unique objects"
assert n_with_pos == 51, n_with_pos
assert n_lrd_objects == 45, n_lrd_objects
assert len(rows) == 14, len(rows)
ids = [r[0] for r in rows]
assert len(set(ids)) == len(ids)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "lrd", "spec", "broad_line", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows, Halpha absorbers from 'this work')")
