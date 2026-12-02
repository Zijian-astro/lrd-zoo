"""Build objects.csv for Baccus & Xu 2026 (JWST/NIRSpec census of 227 broad-line AGN).

Raw file (in the directory given as argv[1]):
  apjae7de7t1_mrt.txt   ApJ 1006, 165 machine-readable Table 1 "Broad-line AGN Properties in Our Sample"
                        (https://content.cld.iop.org/journals/0004-637X/1006/2/165/revision1/apjae7de7t1_mrt.txt):
                        ObjID (Survey_Program_Object), RA, Dec, z, Halpha broad FWHM, M_BH, L_bol, Eddington ratio,
                        grating, LRD ("LRD" = known little red dot), literature references.
lrd=1 where the table's LRD column says "LRD"; otherwise empty (the column marks known LRDs, it does not
classify the others as non-LRDs).

Usage: python ingest.py <raw dir>
"""
import csv
import sys
import warnings
from pathlib import Path

from astropy.table import Table

warnings.simplefilter("ignore")  # the MRT's '[10-7W]' unit does not parse; irrelevant here
raw = Path(sys.argv[1])
t = Table.read(raw / "apjae7de7t1_mrt.txt", format="ascii.cds")
assert len(t) == 227 and len(set(t["ObjID"])) == 227

out = Path(__file__).with_name("objects.csv")
n_lrd = 0
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "ra", "dec", "z", "z_type", "lrd", "spec", "broad_line", "notes"])
    for r in t:
        flag = str(r["LRD"]).strip() if r["LRD"] is not None and str(r["LRD"]) != "--" else ""
        assert flag in ("", "LRD"), flag
        n_lrd += flag == "LRD"
        w.writerow([str(r["ObjID"]).strip(), f"{r['RAdeg']:.6f}", f"{r['DEdeg']:.6f}", f"{r['z']:.4f}", "spec",
                    "1" if flag else "", "NIRSpec/grating", "1", f"grating {str(r['Grating']).strip()}"])
print(f"wrote {out} ({len(t)} rows, {n_lrd} lrd=1)")
