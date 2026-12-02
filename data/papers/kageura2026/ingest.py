"""Build objects.csv for Kageura et al. 2026, "ATLAS. IV. A JWST+MUSE Demographic Study of Lya Profiles in
Little Red Dots" (arXiv:2608.14534).

Raw file: arXiv source (https://arxiv.org/e-print/2608.14534), Kageura26b.tex
  tab:lrd_spectroscopic_sample  LRDs (JWST/NIRSpec and MUSE-DEEP/MUSE-WIDE): Field, ID, Program, R.A., Decl., z_sys, ...
  tab:type1_agn_sample          JWST type 1 (broad-line) AGN that are not LRDs
  tab:type2_agn_sample          JWST type 2 AGN -- not ingested (narrow-line AGN are outside the zoo's scope)
LRD rows get lrd=1; type 1 AGN rows lrd=0, broad_line=1. spec: NIRSpec for JWST program IDs, ground for MUSE.

Usage: python ingest.py <dir with Kageura26b.tex>
"""
import csv
import re
import sys
from pathlib import Path

tex = (Path(sys.argv[1]) / "Kageura26b.tex").read_text()


def block(label):
    i = tex.index(label)
    return tex[tex.index(r"\startdata", i):tex.index(r"\enddata", i)]


def clean(c):
    c = re.sub(r"\\raisebox\{[^}]*\}(\[[^]]*\])*\{([^}]*)\}", r"\2", c)
    return c.strip()


rows = []
for label, lrd in (("tab:lrd_spectroscopic_sample", "1"), ("tab:type1_agn_sample", "0")):
    body = block(label)[len(r"\startdata"):].replace(r"\lrdtableline", "")
    objs = []
    for line in body.split("\\\\"):
        cells = [clean(c) for c in line.split("&")]
        if len(cells) < 6:
            continue
        if cells[0]:  # new object: Field, ID, Program, R.A., Decl., z_sys, ..., Ref.
            objs.append({"field": cells[0], "id": cells[1], "prog": [cells[2]], "ra": cells[3], "dec": cells[4],
                         "z": cells[5], "ref": [cells[-1]] if cells[-1] else []})
        else:  # continuation line: rest of a split ID, another program (e.g. MUSE), more references
            o = objs[-1]
            if cells[1]:
                o["id"] += cells[1]
            if cells[2]:
                o["prog"].append(cells[2])
            if cells[-1]:
                o["ref"].append(cells[-1])
    for o in objs:
        float(o["ra"]), float(o["dec"]), float(o["z"])
        jwst = [p for p in o["prog"] if p not in ("DEEP", "WIDE")]
        spec = "NIRSpec" if jwst else "ground"
        note = "program " + "+".join(o["prog"]) + ("; ref " + ", ".join(o["ref"]) if o["ref"] else "")
        if lrd == "0":
            note += "; type 1 AGN (not LRD)"
        rows.append([o["id"], o["ra"], o["dec"], o["z"], "spec", o["field"], lrd, spec, "" if lrd == "1" else "1", note])

n_lrd = sum(r[6] == "1" for r in rows)
print("LRDs", n_lrd, "type 1 AGN", len(rows) - n_lrd)
assert len({(r[0], r[5]) for r in rows}) == len(rows)
out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
