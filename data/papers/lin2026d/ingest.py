"""Build objects.csv for Lin, X. et al. 2026 (large-scale environments of 28 low-luminosity AGN at 3.9<z<6 in GOODS-N).

Raw file (in the directory given as argv[1]):
  src   arXiv LaTeX source of 2505.02896v2 (https://arxiv.org/e-print/2505.02896), a gzipped tar;
        member 02_DataSample.tex, two tables:
          tab:broadline_agn  "The broad-line selected AGN sample in this work" (23 rows: 19 selected from the
                             CONGRESS/FRESCO NIRCam grism, 4 from JADES NIRSpec): JADES DR3 ID, RA, Dec, z_spec,
                             selection (WFSS/NIRSpec), broad Halpha luminosity and FWHM, M_BH, beta_UV, beta_opt.
          tab:vshaped_agn    "The V-shaped SED-selected AGNs in this work" (5 rows): ID, RA, Dec, z_spec, selection,
                             beta_UV, beta_opt.
Per the captions, z_spec is from the NIRCam grism for every row; broad-line properties of the WFSS rows are from
Zhang, J. et al. (zhang2026c) and those of the NIRSpec rows from Maiolino+23.

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("02_DataSample.tex").read().decode("utf-8")


def table(label):
    i = tex.index(r"\label{" + label + "}")
    beg = tex.rindex(r"\begin{tabular}", 0, i)
    body = tex[beg:tex.index(r"\end{tabular}", beg)]
    out = []
    for chunk in body.split(r"\\"):
        cells = [c.strip() for c in " ".join(chunk.replace(r"\hline", " ").split()).split("&")]
        if cells and re.fullmatch(r"\d{7}", cells[0]):
            out.append(cells)
    return out


rows = []
for cells in table("tab:broadline_agn"):
    sid, ra, dec, z, sel = cells[:5]
    assert sel in ("WFSS", "NIRSpec"), sel
    float(ra), float(dec), float(z)
    if sel == "WFSS":
        note = "broad Halpha in the NIRCam grism (line measurements from Zhang, J.+26)"
    else:
        note = "broad Halpha in NIRSpec (Maiolino+23); z from the NIRCam grism"
    if sid == "9994014":
        note += "; not in JADES DR3 (diffraction-spike mask), reported in Matthee+24"
    rows.append((sid, ra, dec, z, "1", note))
n_bl = len(rows)
for cells in table("tab:vshaped_agn"):
    sid, ra, dec, z, sel = cells[:5]
    assert sel == "V-shaped SED", sel
    float(ra), float(dec), float(z)
    rows.append((sid, ra, dec, z, "", "selected by a V-shaped SED (blue UV, red optical slope); broad line not required"))

assert n_bl == 23 and len(rows) == 28 and len({r[0] for r in rows}) == 28, (n_bl, len(rows))

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "spec", "broad_line", "notes"])
    for sid, ra, dec, z, bl, note in rows:
        w.writerow([f"JADES-GN-{sid}", ra, dec, z, "grism", "GOODS-N", "NIRCam/grism", bl, note])
print(f"wrote {out} ({len(rows)} rows: {n_bl} broad-line, {len(rows) - n_bl} V-shaped)")
