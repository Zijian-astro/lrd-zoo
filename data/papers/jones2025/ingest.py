"""Build objects.csv for Jones et al. 2025 (M_BH-M* relation of broad-line AGN at 3<z<7).

Raw file (in the directory given as argv[1]):
  src   arXiv LaTeX source of 2510.07376v1 (https://arxiv.org/e-print/2510.07376), a gzipped tar;
        member main.tex, Table 1 "Properties of Our Sample of Broad-line AGN" (label tab:MBH_results)
        and its continuation: ID, RA, Dec, z_spec, broad Halpha flux/FWHM, log M_BH, log M*, LRD flag.
The table is grouped by the paper each AGN was first reported in (Kocevski+23, Harikane+23, Maiolino+23,
Kocevski+25, Taylor+25); that origin goes into the notes. LRD flag: 1/0 as printed (Kocevski+25 criteria).

Usage: python ingest.py <raw dir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

raw = Path(sys.argv[1])
with tarfile.open(raw / "src") as tf:
    tex = tf.extractfile("main.tex").read().decode("utf-8")

FIELD = {"CEERS": "EGS", "RUBIES-EGS": "EGS", "RUBIES-UDS": "UDS", "JADES-GN": "GOODS-N", "JADES-GS": "GOODS-S"}
rows = []
pos = 0
for _ in range(2):  # Table 1 and "Table 1 (continued)"
    beg = tex.index(r"\caption{Properties of Our Sample of Broad-line AGN", pos)
    end = tex.index(r"\end{tabular}", beg)
    pos = end
    origin = None
    for chunk in tex[beg:end].split(r"\\"):
        chunk = " ".join(chunk.replace(r"\hline", " ").split())
        m = re.search(r"\\multicolumn\{9\}\{c\}\{(.*)\}", chunk)
        if m:
            origin = m.group(1).replace("~", " ").replace("(", "").replace(")", "").replace(" et al.", "+").strip()
            continue
        cells = [c.strip() for c in chunk.split("&")]
        if len(cells) != 9 or not re.match(r"(CEERS|JADES|RUBIES)", cells[0]):
            continue
        name = cells[0].split()
        sid = f"{name[0]}-{name[1]}"
        ra, dec, z, lrd = cells[1], cells[2], cells[3], cells[8]
        float(ra), float(dec), float(z)
        assert lrd in ("0", "1"), cells
        rows.append((sid, ra, dec, z, FIELD[name[0]], lrd, origin))
assert len(rows) == 69, len(rows)  # the text says 70 AGN, the table lists 69
assert len({r[0] for r in rows}) == 69

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "notes"])
    for sid, ra, dec, z, field, lrd, origin in rows:
        w.writerow([sid, ra, dec, z, "spec", field, lrd, "NIRSpec/grating", "1", f"from {origin}"])
print(f"wrote {out} ({len(rows)} rows, {sum(r[5] == '1' for r in rows)} lrd=1)")
