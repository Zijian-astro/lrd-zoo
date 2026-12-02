"""Build objects.csv for Comastri et al. 2026 (X-ray stacking of JWST-discovered AGN in the Chandra Deep Fields).

Raw file (in the directory given as argv[1]):
  src   arXiv LaTeX source of 2510.00112v1 (https://arxiv.org/e-print/2510.00112), a gzipped tar;
        member Draft.tex, appendix table Tab_phy_prop_type1 "Type 1 AGN sample" (ID, RA, Dec, z, Reference), in five
        blocks: GOODS-S from J25 (14), GOODS-N from M25 (9), the two GOODS-N LRDs of Xiao+25 (bib key Meng25, 2),
        GOODS-N from Zhang, J.+25 (12) and GOODS-N from J25 (13).
J25 = Juodzbalis+25 (arXiv:2504.03551, juodzbalis2026 here), M25 = Maiolino+25 "JWST meets Chandra" (MNRAS 538, 1921),
Zhang25 = Zhang, J.+25 (arXiv:2505.02895, zhang2026c here), Meng25 = Xiao, M.+25 (arXiv:2503.01945).
The Type 2 (narrow-line) table Tab_phy_prop_type2 is not ingested.
lrd=1 only for the two rows the table names LRD1 and LRD2; the paper gives no LRD classification for the others.
All 50 are individually undetected in X-rays (detected sources were removed, Sect. 2), and their stack is undetected.

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("Draft.tex").read().decode("utf-8")
i = tex.index(r"\label{Tab_phy_prop_type1}")
beg = tex.rindex(r"\begin{tabular}", 0, i)
body = tex[beg:tex.index(r"\end{tabular}", beg)]
REF = {r"\citetalias{Ignas25}": "Juodzbalis+25", r"\citetalias{Maiolino25}": "Maiolino+25",
       r"\cite{Meng25}": "Xiao+25", r"\cite{Zhang25}": "Zhang, J.+25"}

rows, block = [], 0
for chunk in body.split(r"\\"):
    if r"\hline" in chunk:
        block += chunk.count(r"\hline")
    chunk = " ".join(chunk.replace(r"\hline", " ").split())
    cells = [c.strip() for c in chunk.split("&")]
    if len(cells) != 5 or not re.fullmatch(r"\d+|z11|LRD[12]", cells[0]):
        continue
    sid, ra, dec, z, ref = cells
    ra, dec, z = float(ra), float(dec), float(z)
    m = re.match(r"(\\citetalias\{\w+\}|\\cite\{\w+\})\s*;?\s*(.*)", ref)
    src = REF[m.group(1)]
    alias = m.group(2).replace(r"\citetalias{Maiolino25}", "Maiolino+25").strip()
    field = "GOODS-S" if dec < -20 else "GOODS-N"
    if sid == "z11":
        name = "GN-z11"
    elif sid.startswith("LRD"):
        name = sid
    else:
        name = f"JADES-{'GS' if field == 'GOODS-S' else 'GN'}-{sid}"
    note = f"from {src}" + (f"; {alias}" if alias else "")
    if sid.startswith("LRD"):  # the table names these two LRD1/LRD2; Xiao+25 IDs checked against its arXiv source
        note += {"LRD1": " (their ID9094)", "LRD2": " (their ID2756)"}[sid]
    lrd = "1" if sid.startswith("LRD") else ""
    rows.append((name, cells[1], cells[2], cells[3], "grism" if src.startswith("Zhang") else "spec", field, lrd, note))

assert len(rows) == 50 and len({r[0] for r in rows}) == 50, len(rows)
assert sum(r[5] == "GOODS-S" for r in rows) == 14

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "broad_line", "xray", "notes"])
    for name, ra, dec, z, ztype, field, lrd, note in rows:
        w.writerow([name, ra, dec, z, ztype, field, lrd, "1", "nondet", note])
print(f"wrote {out} ({len(rows)} rows)")
