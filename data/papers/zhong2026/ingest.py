"""Build objects.csv for Zhong et al. 2026 (arXiv:2603.13736; accepted for publication in ApJL),
"Blackbody Quasar and Radio Source (BBQSORS): A Candidate of Transitional Little Red Dots with a
T~10^4 K Blackbody Spectrum" (Zhong, Y., Chen, X., Ichikawa, K., Kong, Y., Aoki, K., Yamada, S., Nagao, T., et al.).

Raw files:
  arxiv_2603.13736.src   arXiv e-print (tar.gz, v2), https://arxiv.org/e-print/2603.13736
                         SHA-256 8aa5765358e0f2757d811b4669c5ec7bec4d805cd77503a2a47a778716aa8d66
    ms.tex               Table tab:properties "Summary of the fitting results and physical properties":
                         header rows give z_CIII = 1.715 and the centroid RA = 214.79836, Dec = 52.09600 (deg)

Single object (selection: individual). The paper reports an XMM-Newton detection (Sect. "XMM-Newton X-ray
Analysis": 3.42 sigma in pn; 4XMM ~3 sigma) -> xray=det. The broad lines are CIII] and MgII (not Balmer), so
broad_line is left empty.

Usage: python -I ingest.py <rawdir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "arxiv_2603.13736.src") as tf:
    tex = tf.extractfile("ms.tex").read().decode("utf-8")

assert r"\newcommand{\target}{BBQSORS\xspace}" in tex
assert "the source is detected at a significance of $3.42\\sigma$" in tex

seg = tex[tex.index(r"\caption{Summary of the fitting results and physical properties}"):]
seg = seg[:seg.index(r"\label{tab:properties}")]
pos = re.findall(r"\\mathrm\{RA\}=([\d.]+)\$,\s*\$\\mathrm\{Dec\}=([+-]?[\d.]+)\^\{\(b\)\}", seg)
zs = re.findall(r"\\tnr\{z\}\{CIII\}=([\d.]+)\^\{\(a\)\}", seg)
assert len(pos) == 1 and len(zs) == 1, (pos, zs)  # one object: the table header row (footnote b: "Centroid of BBQSORS")
assert "$^{(b)}$Centroid of \\target." in seg
ra, dec = (float(x) for x in pos[0])
z = zs[0]

rows = [["BBQSORS", f"{ra:.6f}", f"{dec:.6f}", z, "spec", "1", "ground", "det",
         "Blackbody Quasar and Radio Source; SDSS quasar, radio-loud in UNIONS-VLASS; z from CIII] (z=1.720 from broad MgII); "
         "Subaru/PFS spectrum; position = centroid of BBQSORS (tab:properties note b; PFS fiber centroid 0.2 arcsec off); "
         "companion galaxy 0.7 arcsec away; candidate transitional LRD at z=1.7, not a JWST object"]]
assert len(rows) == 1
ids = [r[0] for r in rows]
assert len(set(ids)) == len(ids)

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "lrd", "spec", "xray", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} row: {rows[0][0]} at {rows[0][1]}, {rows[0][2]}, z={rows[0][3]})")
