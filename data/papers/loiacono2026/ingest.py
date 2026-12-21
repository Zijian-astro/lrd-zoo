"""Build objects.csv for Loiacono et al. 2026 (arXiv:2606.30253, v1, submitted to A&A),
"No evolution in the number density of little red dots from cosmic dawn to cosmic noon".
Authors: Loiacono, F., Gilli, R., Mignoli, M., Brusa, M., Calura, F., Chiaberge, M., Comastri, A., et al.

Raw file:
  arxiv_2606.30253.src   arXiv LaTeX source (tar.gz, v1), https://arxiv.org/e-print/2606.30253
                         SHA-256 86d1bd2075475aa6b6c032063e1fabd337051c9a38edf0f48d72dbf5c8995120
                         member main.tex, Table 1 (tab:sample) "The 18 point-like sources with
                         F200W-F356W > 0 ... excluding the X-ray detected AGNs"

Columns:
  RA/Dec   decimal degrees as published (5 decimals, ~0.04 arcsec)
  z        z_spec column (NIRCam/WFSS F356W grism line redshift, Sect. 3.2); "_" = none -> empty
  lrd      1 for BiRD (974), 8511, 9008 ("confirmed LRDs"), 0 for 3646 ("a confirmed LBD"),
           empty for 1017 ("intermediate properties") and all others (Table 1 caption, Sect. 3.3)
  broad_line  1 for the five boldface IDs (974, 1017, 3646, 8511, 9008); 0 for the six other line
           emitters ("no evidence for a broad line", Table 1 caption); empty for the seven without lines
  xray     nondet for the five broad-line emitters ("undetected in the X-rays", abstract; criterion (iii)
           Sect. 3.3); empty otherwise
  spec     NIRCam/grism for all rows (Sect. 3.2: WFSS spectra of all point-like sources analysed)

Usage: python -I ingest.py <rawdir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "arxiv_2606.30253.src") as tf:
    tex = tf.extractfile("main.tex").read().decode("utf-8")

N_STATED = 18  # Table 1 caption and Sect. 3.2: "The 18 point-like sources with F200W - F356W > 0"
assert r"\caption{The 18 point-like sources with $F200W-F356W > 0$" in tex
assert "The 18 point-like sources with $F200W - F356W > 0$ (after removing the X-ray AGNs) are listed" in tex
assert "confirmed LRDs (BiRD, ID 8511, ID 9008), a confirmed LBD (ID 3646)" in tex
assert "six line emitters for which there is no evidence for a broad line" in tex

seg = tex[tex.index(r"\label{tab:sample}"):]
seg = seg[seg.index(r"\begin{tabular}"):seg.index(r"\end{tabular}")]
body = seg.split(r"\hline")[2]

LINES = [(r"\Hei", "HeI"), (r"\Pag", "Pagamma"), (r"\Oiii", "[OIII]"), (r"\Oi", "[OI]"), (r"\Siii", "[SIII]"),
         (r"\Ha", "Halpha"), (r"\Hb", "Hbeta"), (r"$\rm Pa\delta$", "Padelta")]

LRD = {"974": "1", "8511": "1", "9008": "1", "3646": "0"}
rows = []
for line in body.split(r"\\"):
    line = re.sub(r"\[1mm\]", "", line).strip()
    if not line:
        continue
    c = [x.strip() for x in line.split("&")]
    assert len(c) == 8, c
    bold = c[0].startswith(r"\textbf{")
    m = re.fullmatch(r"(?:\\textbf\{)?(\d+)(?: \((\w+)\))?\}?(\$\^\{\(a\)\}\$)?", c[0])
    assert m, c[0]
    num, name, foot = m.groups()
    ra, dec = c[1], c[2]
    assert re.fullmatch(r"\d{3}\.\d{5}", ra) and re.fullmatch(r"\d\.\d{5}", dec), (ra, dec)
    lines = c[3]
    for k, v in LINES:
        lines = lines.replace(k, v)
    lines = lines.replace(" ,", ",").strip()
    has_lines = lines != r"\textunderscore"
    z = c[4]
    if z == r"\textunderscore":
        z = ""
    else:
        float(z)
    assert (z != "") == has_lines, c
    f356w = c[7].strip("$").split(r"\pm")[0]
    float(f356w)
    notes = []
    if name:
        notes.append(name)
    notes.append(f"lines: {lines}" if has_lines else "no line in WFSS spectrum")
    notes.append(f"F356W={f356w}")
    if foot:
        notes.append("object A8 of Kim+09 (HST/ACS i-dropout)")
    if num == "1017":
        notes.append("intermediate between LRD and LBD")
    if num == "6351":
        notes.append("broad component inconclusive (contaminated spectrum)")
    broad = "1" if bold else ("0" if has_lines else "")
    rows.append([f"J1030-{num}", ra, dec, z, "grism" if z else "", "J1030", LRD.get(num, ""),
                 "NIRCam/grism", broad, "nondet" if bold else "", "; ".join(notes)])

assert len(rows) == N_STATED, len(rows)
assert len({r[0] for r in rows}) == len(rows)
assert sorted(r[0] for r in rows if r[8] == "1") == ["J1030-1017", "J1030-3646", "J1030-8511", "J1030-9008", "J1030-974"]
assert sum(r[8] == "0" for r in rows) == 6 and sum(r[8] == "" for r in rows) == 7

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "xray", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows, {sum(r[6] == '1' for r in rows)} LRDs, "
      f"{sum(r[8] == '1' for r in rows)} broad-line)")
