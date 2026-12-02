"""Build objects.csv for Juodzbalis et al. 2026 (JADES: comprehensive census of broad-line AGN, 1.5<z<9).

Raw file (in the directory given as argv[1]):
  src   arXiv LaTeX source of 2504.03551v2 (https://arxiv.org/e-print/2504.03551), a gzipped tar;
        member mnras_template.tex, table tab:all_objecs "Summary of the key derived AGN properties for all objects
        in our catalog" (ID, RA, Dec, z, M_BH, L_bol, Eddington ratio, narrow Balmer decrement, A_V, Ref.),
        in three blocks: Robust (28), Tentative (2), Tentative Hbeta (4).
Ref. column: 1 = Maiolino+23, 2 = Matthee+24, 3 = Juodzbalis+24 (dormant BH), 4 = Juodzbalis+24b (Rosetta Stone).

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("mnras_template.tex").read().decode("utf-8")
i = tex.index(r"\label{tab:all_objecs}")
beg = tex.rindex(r"\begin{tabular}", 0, i)
body = tex[beg:tex.index(r"\end{tabular}", beg)]
REF = {"1": "Maiolino+23", "2": "Matthee+24", "3": "Juodzbalis+24 (dormant BH)", "4": "Juodzbalis+24b"}

rows, block = [], None
for chunk in body.split(r"\\"):
    chunk = " ".join(chunk.replace(r"\hline", " ").split())
    m = re.search(r"\\multicolumn\{10\}\{c\}\{(.*)\}", chunk)
    if m:
        block = {"Robust": "robust", "Tentative": "tentative", r"Tentative \Hbs": "tentative (broad Hbeta only)"}[m.group(1).strip()]
        continue
    cells = [c.strip() for c in chunk.split("&")]
    if len(cells) != 10 or not re.fullmatch(r"G[NS]-\d+", cells[0]):
        continue
    sid, ra, dec, z = cells[:4]
    float(ra), float(dec), float(z)
    ref = cells[9].rstrip(".").strip()
    assert ref in REF or ref in ("--", ""), cells[9]
    note = block + ("; previously in " + REF[ref] if ref in REF else "")
    rows.append((f"JADES-{sid}", ra, dec, z, "GOODS-N" if sid.startswith("GN") else "GOODS-S", note))
assert len(rows) == 34 and len({r[0] for r in rows}) == 34, len(rows)
assert sum(r[5].startswith("robust") for r in rows) == 28

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "spec", "broad_line", "notes"])
    for sid, ra, dec, z, field, note in rows:
        w.writerow([sid, ra, dec, z, "spec", field, "NIRSpec/grating", "1", note])
print(f"wrote {out} ({len(rows)} rows)")
