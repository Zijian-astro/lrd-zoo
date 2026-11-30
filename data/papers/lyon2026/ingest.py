"""Build objects.csv for Lyon et al. 2026 (arXiv:2611.26710, not yet published),
"Little Red Dots at Cosmic Noon: Spectroscopic Identification and Broad-Line Properties"
(Lyon, D. J., Ma, Y., Labbe, I., Torralba, A., Greene, J. E., Matthee, J., et al.).

Raw files (put both in <rawdir>):
  arxiv_2611.26710.src   https://arxiv.org/e-print/2611.26710 (v1 LaTeX source, tar.gz)
                         SHA-256 48f6ffa728489bcb7d4fb87dd0672f06f2f73782ea9a99dd25142d9dd1303986
                         Values: Table "Observed target details" (Table: Targets, Sections/4_data.tex);
                         X-ray results: Table "Chandra X-ray fluxes" (Table: X-ray, Sections/5_4_x-ray.tex)
  arxiv_2611.26685.src   https://arxiv.org/e-print/2611.26685 (v1 LaTeX source, tar.gz)
                         SHA-256 62a08c60798c2f4937c52cb57b7d3ff2994fbedb9e3ee17133e8cb98d35e7d5c
                         Companion paper Ma et al. 2026; its Table tab:obs lists the same 24 targets.
                         Cross-check only (positions, z_phot, z_spec, broad-line flag); no value is
                         taken from it.

Per-row flags (all from the Lyon+26 text):
  lrd        1 for XMMLSS-z2LRD1, XMMLSS-z2LRD2, ECOSMOS-z2LRD1, DEEP23-z2LRD1 (Sect. 6, Conclusions);
             0 for XMMLSS-AGN-1 ("better described as an ordinary broad-line AGN") and XMMLSS-AGN-2
             ("We therefore do not class XMMLSS-AGN-2 as an LRD") (Sect. 6); empty for the other 18
             candidates, whose nature the paper leaves open.
  broad_line 1 for the six broad-Halpha detections (Sect. 5.1); 0 for XMMLSS-LAE-1 and XMMLSS-LAE-2
             (Halpha in coverage but not detected, Appendix); empty otherwise (Halpha out of coverage
             or coverage uncertain).
  xray       det / nondet from the bold (combined) rows of Table: X-ray; empty = no Chandra coverage.
  z, z_type  z_spec (ground-based Halpha or Lyalpha) -> spec; else z_phot (EAZY) -> phot.

Usage: python -I ingest.py <rawdir>
"""
import csv
import re
import sys
import tarfile
from pathlib import Path

import astropy.units as u
from astropy.coordinates import SkyCoord

raw = Path(sys.argv[1])


def read(tarname, member):
    with tarfile.open(raw / tarname) as tf:
        return tf.extractfile(member).read().decode("utf-8")


def strip_tex(s):
    return s.replace("$", "").replace("{", "").replace("}", "").strip()


data_tex = read("arxiv_2611.26710.src", "Sections/4_data.tex")
xray_tex = read("arxiv_2611.26710.src", "Sections/5_4_x-ray.tex")
disc_tex = read("arxiv_2611.26710.src", "Sections/6_discussion.tex")
appx_tex = read("arxiv_2611.26710.src", "Sections/8_appendix.tex")
abst_tex = read("arxiv_2611.26710.src", "Sections/2_abstract.tex")

# statements the per-row flags rest on
assert "we observe 24 and confirm broad H$\\alpha$ in 6" in abst_tex
assert ("Four of the six candidates show more properties consistent with LRDs: XMMLSS-z2LRD1, "
        "XMMLSS-z2LRD2, ECOSMOS-z2LRD1 and DEEP23-z2LRD1") in disc_tex
assert "XMMLSS-AGN-1 better described as an ordinary broad-line AGN" in disc_tex
assert "We therefore do not class XMMLSS-AGN-2 as an LRD" in disc_tex
assert "For XMMLSS-LAE-1 and XMMLSS-LAE-2, H$\\alpha$ falls within our coverage but is not detected" in appx_tex
LRD = {"XMMLSS-z2LRD1", "XMMLSS-z2LRD2", "ECOSMOS-z2LRD1", "DEEP23-z2LRD1"}
NOT_LRD = {"XMMLSS-AGN-1", "XMMLSS-AGN-2"}
BROAD = LRD | NOT_LRD
NO_BROAD = {"XMMLSS-LAE-1", "XMMLSS-LAE-2"}

# --- Table: Targets -------------------------------------------------------------------------
seg = data_tex[data_tex.index(r"\caption{Observed target details}"):]
seg = seg[seg.index(r"\midrule") + len(r"\midrule"):seg.index(r"\botrule")]
targets = []
for line in seg.split(r"\\"):
    line = re.sub(r"(?<!\\)%.*", "", line).strip()
    if not line:
        continue
    c = [x.strip() for x in line.split("&")]
    assert len(c) == 11, c
    targets.append(dict(name=c[0], tel=c[1], ra=c[2], dec=strip_tex(c[3]), zphot=c[4],
                        zspec=c[5], kmag=c[6], lines=strip_tex(c[9]).replace("\\alpha", "alpha"),
                        cov=c[10]))
assert len(targets) == 24, len(targets)  # paper: "we observe 24"
names = [t["name"] for t in targets]
assert len(set(names)) == 24
assert BROAD | NO_BROAD <= set(names)

# --- Table: X-ray (combined rows are bold) ---------------------------------------------------
xray = {}
for m in re.finditer(r"\\textbf\{([^}]+)\}\s*&([^\n]*)\\\\", xray_tex):
    name, rest = m.group(1).strip(), m.group(2)
    lx = rest.split("&")[-1].strip()
    xray[name] = "nondet" if "<" in lx else "det"
assert len(xray) == 7, xray  # "Seven targets fall on the detector"
assert {k for k, v in xray.items() if v == "det"} == {"XMMLSS-AGN-1", "XMMLSS-LAE-1", "XMMLSS-NOLINE-5"}, xray
assert set(xray) <= set(names)

# --- cross-check: Ma et al. 2026, Table tab:obs ----------------------------------------------
ma_tex = read("arxiv_2611.26685.src", "main.tex")
mseg = ma_tex[ma_tex.index(r"\label{tab:obs}"):]
mseg = mseg[mseg.index(r"\startdata") + len(r"\startdata"):mseg.index(r"\enddata")]
ma = {}
for line in mseg.replace(r"\hline", "").split(r"\\"):
    line = " ".join(line.split())
    if not line:
        continue
    c = [x.strip() for x in line.split("&")]
    assert len(c) == 11, c
    ma[c[9].replace("XMMLSS-AGN2", "XMMLSS-AGN-2")] = dict(
        catid=c[0], ra=c[1], dec=strip_tex(c[2]), zphot=strip_tex(c[4]), zspec=strip_tex(c[5]),
        bl="checkmark" in c[10])
assert set(ma) == set(names), set(ma) ^ set(names)
for t in targets:
    o = ma[t["name"]]
    assert (o["ra"], o["dec"]) == (t["ra"], t["dec"]), (t, o)
    assert o["zphot"] == t["zphot"], (t, o)
    assert o["zspec"] == (t["zspec"] if t["zspec"] != "--" else r"\nodata"), (t, o)
    assert o["bl"] == (t["name"] in BROAD), (t, o)

# --- write ------------------------------------------------------------------------------------
TEL = {"Keck": "Keck/NIRES", "VLT": "VLT/X-shooter", "Magellan": "Magellan/FIRE",
       "Keck+VLT": "Keck/NIRES + VLT/X-shooter"}
rows = []
coords = SkyCoord([t["ra"] for t in targets], [t["dec"] for t in targets], unit=(u.hourangle, u.deg))
for t, c in zip(targets, coords):
    n = t["name"]
    if t["zspec"] != "--":
        z, zt = t["zspec"], "spec"
    else:
        z, zt = t["zphot"], "phot"
    lrd = "1" if n in LRD else "0" if n in NOT_LRD else ""
    bl = "1" if n in BROAD else "0" if n in NO_BROAD else ""
    notes = [f"{TEL[t['tel']]}", f"K={t['kmag']}", f"z_phot={t['zphot']}"]
    if t["lines"] not in ("-", ""):
        notes.append(f"lines: {t['lines']}")
    notes.append(f"Halpha coverage: {t['cov']}")
    if n == "XMMLSS-z2LRD2":
        notes.append("also JWST/NIRSpec G235M (GO-3567) with broad Pabeta")
    if n == "XMMLSS-AGN-1":
        notes.append("not an LRD: X-ray detected, fails UV-slope cut; 'ordinary broad-line AGN' (Sect. 6)")
    if n == "XMMLSS-AGN-2":
        notes.append("not an LRD: just outside UV-slope limit, strong MIPS 24um (hot dust) (Sect. 6)")
    rows.append([n, f"{c.ra.deg:.7f}", f"{c.dec.deg:.7f}", z, zt, n.split("-")[0], lrd, "ground", bl,
                 xray.get(n, ""), "; ".join(notes)])

out = Path(__file__).with_name("objects.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "field", "lrd", "spec", "broad_line", "xray", "notes"])
    w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows: {sum(r[6] == '1' for r in rows)} lrd=1, "
      f"{sum(r[8] == '1' for r in rows)} broad, {sum(r[9] == 'det' for r in rows)} X-ray det)")
