#!/usr/bin/env python3
"""Check arXiv (and VizieR, and optionally ADS) for new little-red-dot papers and keep
data/arxiv_inbox.json up to date.

Every paper whose title or abstract mentions "little red dot(s)" or "LRDs" is added to the
inbox. Its status is
  in_zoo   - its arXiv ID is in some data/papers/*/meta.yaml
  ignored  - listed in data/arxiv_ignore.yaml (theory papers, no object table, ...)
  todo     - still to be looked at
The web page shows the inbox, with a "may contain a sample" hint when the
abstract mentions a number of objects or a catalogue.

Two more sources feed the inbox:
  VizieR  - always. A keyword search finds catalogues about LRDs, and published papers in the inbox
            are looked up by their VizieR name (from the journal reference or the ADS bibcode). A paper
            with a VizieR table gets "vizier": [names]; the catalogues are listed under the top-level
            "vizier" key (with first_seen), including LRD catalogues that match no paper here. When CDS
            in Strasbourg does not answer (it took VizieR offline after a security incident on
            2026-11-30), the official mirrors at CfA and IDIA are used instead.
  ADS     - only when ADS_API_TOKEN is set. A full-text search finds papers that mention little red
            dots only in the body ("fulltext_only": true), and every inbox paper gets its
            journal bibcode and DOI, which make the VizieR lookup exact.

With GH_TOKEN and GITHUB_REPOSITORY set (as in GitHub Actions), the open pull requests of the repository
are checked too: a paper named by one (arXiv ID in the PR title, in its branch name, or in a
"<!-- lrdzoo-papers: ... -->" line of its body, which the weekly routine's batch PRs carry) gets
"pr": {number, url, title}, and the page shows it as "PR pending" instead of "To review".

If the arXiv search API fails (it has answered 403 Forbidden for days at a time), each request is retried a
few times and then the same search is run on arXiv's OAI-PMH interface. If that fails too, the arXiv part
of the inbox is left as it was (and "updated" keeps the date of the last successful check); VizieR and ADS
still run. A failing source prints a warning and never makes the script exit with an error.

Usage:
  python scripts/arxiv_monitor.py                 # last 30 days
  python scripts/arxiv_monitor.py --days 365      # backfill
  python scripts/arxiv_monitor.py --open-issues   # also open/label GitHub issues for new papers (see open_issues)
                                                  # (needs GH_TOKEN and GITHUB_REPOSITORY, as in GitHub Actions)
  python scripts/arxiv_monitor.py --backfill-issues 5
                                                  # also open issues for the 5 oldest "todo" papers that never
                                                  # had one (papers from before the monitor opened issues)
"""
import argparse
import datetime as dt
import email.utils
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
INBOX = ROOT / "data" / "arxiv_inbox.json"
IGNORE = ROOT / "data" / "arxiv_ignore.yaml"
API = "https://export.arxiv.org/api/query"
QUERY = ('(ti:"little red dot" OR ti:"little red dots" OR abs:"little red dot" OR abs:"little red dots" OR abs:LRDs)'
         ' AND (cat:astro-ph.GA OR cat:astro-ph.CO OR cat:astro-ph.HE OR cat:astro-ph.SR)')
ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
# Fallback: the same search on arXiv's OAI-PMH interface (arXivRaw records carry the v1 date)
OAI = "https://oaipmh.arxiv.org/oai"
OAI_NS = {"o": "http://www.openarchives.org/OAI/2.0/", "r": "http://arxiv.org/OAI/arXivRaw/"}
QUERY_CATS = {"astro-ph.GA", "astro-ph.CO", "astro-ph.HE", "astro-ph.SR"}
QUERY_TI_ABS = re.compile(r"\blittle[\s-]+red[\s-]+dots?\b", re.I)  # ti:/abs:"little red dot(s)"
QUERY_ABS = re.compile(r"\bLRDs?\b", re.I)  # abs:LRDs (arXiv's search also matches "LRD")
RETRY_CODES = {403, 429, 500, 502, 503, 504}
RETRY_DELAYS = (10, 30, 90)  # seconds before each retry of a failed arXiv request
SAMPLE_HINT = re.compile(
    r"\b(\d{2,5}|dozens|hundreds)\s+(?:\w+\s+){0,3}(LRDs?|little red dots?|sources|objects|candidates|AGNs?|galaxies)\b"
    r"|\bcatalog(?:ue)?s?\b|\bsample of\b|\bcensus\b",
    re.I,
)
MAX_ISSUES_PER_RUN = 10  # issues for new papers / tables / catalogues; --backfill-issues has its own limit
ARXIV_ID = re.compile(r"(?<![\d.])(\d{4}\.\d{4,5})(?:v\d+)?(?![\d.])")  # new-style arXiv IDs (all LRD papers)
PAPERS_MARKER = re.compile(r"<!--\s*lrdzoo-papers:(.*?)-->", re.S)  # the papers a batch PR adds or ignores
UA = {"User-Agent": "lrd-zoo-monitor/1.1 (https://github.com/Zijian-astro/lrd-zoo)"}

# VizieR at CDS, then official mirrors (CfA mirrors all of VizieR; IDIA can lag behind).
# The first host that answers moves to the front, so the rest of the run uses it directly.
VIZIER_HOSTS = ["https://vizier.cds.unistra.fr", "https://vizier.cfa.harvard.edu", "https://vizier.idia.ac.za"]
VIZIER_WORDS = ["little red dot", "LRDs"]  # -words searches catalogue titles, descriptions and authors
VIZIER_ANCHOR = "J/A+A/693/L2"  # a catalogue that exists, added to every -source lookup (see update_vizier)
ADS = "https://api.adsabs.harvard.edu/v1/search/query"
ADS_FULLTEXT = 'full:("little red dot" OR "little red dots") collection:astronomy'
# bibcode journal -> VizieR journal (VizieR names are J/<journal>/<volume>/<page>)
BIB_JOURNAL = {"A&A": "A+A", "ApJ": "ApJ", "ApJS": "ApJS", "AJ": "AJ", "MNRAS": "MNRAS", "PASJ": "PASJ", "PASP": "PASP"}
# journal_ref as authors type it on arXiv -> VizieR name; letters journals put an L before the page
JREF = [
    (re.compile(r"\bA&A,?\s+(\d+),?\s+(?:\(\d{4}\),?\s+)?([AL]?\d+)\b"), "A+A", ""),
    (re.compile(r"(?:\bApJL|\bApJ\s?Lett?\.?|\bAstrophys\.\s?J\.\s?Lett\.?|\bThe Astrophysical Journal Letters)"
                r",?\s+(\d+),?\s+(?:\(\d{4}\),?\s+)?(?:\d+,\s+)?L?(\d+)\b"), "ApJ", "L"),
    (re.compile(r"(?:\bApJS|\bAstrophys\.\s?J\.\s?Suppl\.?)"
                r",?\s+(\d+),?\s+(?:\(\d{4}\),?\s+)?(?:\d+,\s+)?(\d+)\b"), "ApJS", ""),
    (re.compile(r"(?:\bApJ|\bAstrophys\.\s?J\.|\bThe Astrophysical Journal)"
                r",?\s+(\d+),?\s+(?:\(\d{4}\),?\s+)?(?:\d+,\s+)?(\d+)\b"), "ApJ", ""),
    (re.compile(r"\bAJ,?\s+(\d+),?\s+(?:\(\d{4}\),?\s+)?(\d+)\b"), "AJ", ""),
]


def http(url, data=None, headers=None, method=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def warn(msg):
    """A warning that GitHub Actions shows as an annotation on the run."""
    print(f"::warning::{msg}" if os.environ.get("GITHUB_ACTIONS") else f"warning: {msg}", flush=True)


def arxiv_http(url, timeout=120):
    """GET from arXiv, retrying refusals (403/429), server errors and network errors after a pause."""
    for delay in RETRY_DELAYS + (None,):
        try:
            return http(url, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code not in RETRY_CODES or delay is None:
                raise
            retry_after = str((e.headers or {}).get("Retry-After", ""))
            wait = max(delay, min(int(retry_after), 300)) if retry_after.isdigit() else delay
            print(f"  arXiv answered {e.code}; retrying in {wait} s", flush=True)
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if delay is None:
                raise
            print(f"  arXiv request failed ({e}); retrying in {delay} s", flush=True)
            time.sleep(delay)


def known_papers():
    """arXiv ID -> key and ADS bibcode -> key for every paper already in the zoo."""
    ids, bibs = {}, {}
    for meta in (ROOT / "data" / "papers").glob("*/meta.yaml"):
        m = yaml.safe_load(meta.read_text()) or {}
        if m.get("arxiv"):
            ids[str(m["arxiv"])] = m["key"]
        if m.get("ads_bibcode"):
            bibs[str(m["ads_bibcode"])] = m["key"]
    return ids, bibs


def ignored_ids():
    if not IGNORE.exists():
        return {}
    return {str(k): v for k, v in (yaml.safe_load(IGNORE.read_text()) or {}).items()}


# ---------- arXiv ----------

def parse_entry(e):
    published = dt.datetime.fromisoformat(e.findtext("a:published", namespaces=ATOM).replace("Z", "+00:00"))
    abstract = " ".join(e.findtext("a:summary", namespaces=ATOM).split())[:1500]
    p = {
        "arxiv": re.sub(r"v\d+$", "", e.findtext("a:id", namespaces=ATOM).rsplit("/abs/", 1)[-1]),
        "title": " ".join(e.findtext("a:title", namespaces=ATOM).split()),
        "authors": [a.findtext("a:name", namespaces=ATOM) for a in e.findall("a:author", ATOM)],
        "published": published.date().isoformat(),
        "primary": e.find("arxiv:primary_category", ATOM).get("term"),
        "journal_ref": e.findtext("arxiv:journal_ref", namespaces=ATOM),
        "sample_hint": bool(SAMPLE_HINT.search(abstract)),
        "abstract": abstract,
    }
    doi = e.findtext("arxiv:doi", namespaces=ATOM)
    if doi:
        p["doi"] = doi.strip()
    return p, published


def fetch(days):
    """Papers matching QUERY whose first version is from the last `days` days (arXiv search API)."""
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    out, start, page = [], 0, 100
    while True:
        params = urllib.parse.urlencode({"search_query": QUERY, "sortBy": "submittedDate",
                                         "sortOrder": "descending", "start": start, "max_results": page})
        entries = ET.fromstring(arxiv_http(f"{API}?{params}")).findall("a:entry", ATOM)
        if not entries:
            break
        for e in entries:
            p, published = parse_entry(e)
            if published < since:
                return out
            out.append(p)
        start += page
        time.sleep(3)  # arXiv API etiquette
    return out


def fetch_ids(ids, use_api=True):
    """arXiv metadata for specific IDs (papers found by ADS); from OAI-PMH when the API is down."""
    if not use_api:
        return fetch_ids_oai(ids)
    out = []
    for i in range(0, len(ids), 50):
        params = urllib.parse.urlencode({"id_list": ",".join(ids[i:i + 50]), "max_results": 50})
        out += [parse_entry(e)[0] for e in ET.fromstring(arxiv_http(f"{API}?{params}")).findall("a:entry", ATOM)
                if e.find("a:title", ATOM) is not None and e.find("arxiv:primary_category", ATOM) is not None]
        time.sleep(3)
    return out


# ---------- arXiv OAI-PMH (fallback when the search API refuses) ----------

LATEX_ACCENTS = {"'": "\u0301", "`": "\u0300", '"': "\u0308", "^": "\u0302", "~": "\u0303", "=": "\u0304",
                 ".": "\u0307", "u": "\u0306", "v": "\u030c", "H": "\u030b", "c": "\u0327", "r": "\u030a"}
LATEX_ACCENT = re.compile(r"\\([`'\"^~=.])\s*\{?\\?([A-Za-z])\}?|\\([uvHcr])\s*\{\\?([A-Za-z])\}")


def latex_name(s):
    """An author name as the search API gives it: TeX accents (St\\'ephane, \\"Ubler) as Unicode, no braces."""
    s = LATEX_ACCENT.sub(lambda m: (m.group(2) or m.group(4)) + LATEX_ACCENTS[m.group(1) or m.group(3)], s)
    return unicodedata.normalize("NFC", s.replace("{", "").replace("}", "")).strip()


def raw_authors(s):
    """'A. One, B. Two (1) and C. Three' -> ['A. One', 'B. Two', 'C. Three']."""
    s = re.sub(r"\s*\([^()]*\)", "", " ".join(s.split()))
    return [latex_name(a) for a in re.split(r",\s*(?:and\s+)?|\s+and\s+", s) if a.strip()]


def parse_raw(m):
    """Inbox entry from an OAI-PMH arXivRaw record, with the same fields as parse_entry."""
    text = lambda k: " ".join((m.findtext(f"r:{k}", namespaces=OAI_NS) or "").split())
    v1 = m.find("r:version[@version='v1']/r:date", OAI_NS)
    if v1 is None:  # (an Element without children is falsy, so no `or` here)
        v1 = m.find("r:version/r:date", OAI_NS)
    published = email.utils.parsedate_to_datetime(v1.text.strip())
    abstract = text("abstract")[:1500]
    p = {
        "arxiv": text("id"),
        "title": text("title"),
        "authors": raw_authors(m.findtext("r:authors", namespaces=OAI_NS) or ""),
        "published": published.date().isoformat(),
        "primary": (text("categories").split() or [""])[0],
        "journal_ref": text("journal-ref") or None,
        "sample_hint": bool(SAMPLE_HINT.search(abstract)),
        "abstract": abstract,
    }
    if text("doi"):
        p["doi"] = text("doi")
    return p, published


def oai_records(params):
    """arXivRaw metadata elements of an OAI-PMH request, following resumption tokens."""
    while True:
        root = ET.fromstring(arxiv_http(f"{OAI}?{urllib.parse.urlencode(params)}", timeout=300))
        err = root.find("o:error", OAI_NS)
        if err is not None:
            if err.get("code") in ("noRecordsMatch", "idDoesNotExist"):
                return
            raise RuntimeError(f"OAI-PMH error {err.get('code')}: {(err.text or '').strip()}")
        for m in root.iterfind(".//o:record/o:metadata/r:arXivRaw", OAI_NS):  # deleted records have no metadata
            yield m
        token = (root.findtext(".//o:resumptionToken", namespaces=OAI_NS) or "").strip()
        if not token:
            return
        params = {"verb": params["verb"], "resumptionToken": token}
        time.sleep(3)  # arXiv API etiquette


def fetch_oai(days):
    """The QUERY search done on OAI-PMH: astro-ph records changed in the last `days` days whose first
    version is that recent, in one of the QUERY categories, matching QUERY's title/abstract words."""
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    out = []
    for m in oai_records({"verb": "ListRecords", "metadataPrefix": "arXivRaw", "set": "physics:astro-ph",
                          "from": since.date().isoformat()}):
        p, published = parse_raw(m)
        full_abstract = " ".join((m.findtext("r:abstract", namespaces=OAI_NS) or "").split())
        cats = set((m.findtext("r:categories", namespaces=OAI_NS) or "").split())
        if published >= since and cats & QUERY_CATS and (QUERY_TI_ABS.search(f"{p['title']} {full_abstract}")
                                                         or QUERY_ABS.search(full_abstract)):
            out.append(p)
    return out


def fetch_ids_oai(ids):
    out = []
    for i in ids:
        out += [parse_raw(m)[0] for m in oai_records({"verb": "GetRecord", "metadataPrefix": "arXivRaw",
                                                      "identifier": f"oai:arXiv.org:{i}"})]
        time.sleep(3)
    return out


# ---------- ADS (optional) ----------

def ads_search(token, q, fl, rows=200):
    docs, start = [], 0
    while True:
        params = urllib.parse.urlencode({"q": q, "fl": fl, "rows": rows, "start": start, "sort": "entdate desc"})
        r = json.loads(http(f"{ADS}?{params}", headers={"Authorization": f"Bearer {token}"}))["response"]
        docs += r["docs"]
        start += rows
        if start >= r["numFound"] or not r["docs"]:
            return docs


def ads_arxiv_id(doc):
    for ident in doc.get("identifier", []):
        m = re.fullmatch(r"arXiv:(\d{4}\.\d{4,5})", ident)
        if m:
            return m.group(1)
    return None


def ads_fulltext(token, days):
    """arXiv IDs of papers ADS added in the last `days` days that mention LRDs anywhere in the text."""
    docs = ads_search(token, f"{ADS_FULLTEXT} entdate:[NOW-{days}DAYS TO *]", "bibcode,identifier")
    ids = {ads_arxiv_id(d) for d in docs}
    print(f"ADS full text: {len(docs)} records, {len(ids - {None})} with an arXiv ID")
    return sorted(ids - {None})


def ads_enrich(token, papers):
    """Add the journal bibcode, DOI and ADS data links (CDS = VizieR) to inbox papers."""
    by_id = {p["arxiv"]: p for p in papers}
    ids = list(by_id)
    for i in range(0, len(ids), 50):
        q = "identifier:(" + " OR ".join(f'"arXiv:{a}"' for a in ids[i:i + 50]) + ")"
        for d in ads_search(token, q, "bibcode,identifier,doi,data"):
            p = by_id.get(ads_arxiv_id(d))
            if not p:
                continue
            if "arXiv" not in d["bibcode"]:
                p["bibcode"] = d["bibcode"]
            if d.get("doi") and not p.get("doi"):
                p["doi"] = d["doi"][0]
            p["ads_cds"] = any(x.split(":")[0] in ("CDS", "Vizier") for x in d.get("data", []))
        time.sleep(1)


# ---------- VizieR ----------

def vizier_get(query, timeout=120):
    """GET viz-bin/asu-tsv from the first VizieR host that answers with ASU output ('#' header lines)."""
    errors = []
    for host in list(VIZIER_HOSTS):
        try:
            body = http(f"{host}/viz-bin/asu-tsv?{query}", timeout=timeout)
            if not body.lstrip().startswith(b"#"):  # e.g. an HTML maintenance page served with 200
                raise ValueError("not an ASU response")
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
            errors.append(f"{host}: {e}")
            continue
        if host != VIZIER_HOSTS[0]:
            print(f"  VizieR: {'; '.join(errors)}; using {host}")
            VIZIER_HOSTS.remove(host)
            VIZIER_HOSTS.insert(0, host)
        return body
    raise RuntimeError("no VizieR host answered (" + "; ".join(errors) + ")")


def vizier_meta(**params):
    """Catalogue-level metadata from VizieR's ASU interface (no table rows)."""
    q = urllib.parse.urlencode({"-meta": "", "-out.max": 0, **params})
    cats, cur, in_table = [], None, False
    for line in vizier_get(q).decode("utf-8", "replace").splitlines():
        if line.startswith("#RESOURCE="):
            cur, in_table = {}, False
            cats.append(cur)
        elif cur is None:
            continue
        elif line.startswith("#Table"):
            in_table = True
        elif not in_table and line.startswith("#Name:"):
            cur["name"] = line.split(":", 1)[1].strip()
        elif not in_table and line.startswith("#Title:"):
            cur["title"] = line.split(":", 1)[1].strip()
        elif not in_table and line.startswith("#INFO\t"):
            key, _, val = line[6:].partition("=")
            val = val.split("\t")[0].strip()
            if key == "creator":
                cur["creator"] = val
            elif key == "cites" and val.startswith("bibcode:"):
                cur.setdefault("bibcode", val[8:])
            elif key == "original_date":
                cur["year"] = int(val[:4]) if val[:4].isdigit() else None
            elif key == "publication_date":
                cur["published"] = val
    return [c for c in cats if c.get("name", "").startswith("J/")]


def vizier_name_from_bibcode(bib):
    """2025A&A...702A..57H -> J/A+A/702/A57; 2024ApJ...969L..13W -> J/ApJ/969/L13."""
    if len(bib) != 19:
        return None
    journal, vol = BIB_JOURNAL.get(bib[4:9].strip(".")), bib[9:13].strip(".")
    page = bib[13:18].strip(".") if bib[13].isdigit() else bib[13].strip(".") + bib[14:18].strip(".")
    return f"J/{journal}/{vol}/{page}" if journal and vol.isdigit() and page else None


def vizier_name_from_jref(jref):
    for rx, journal, letter in JREF:
        m = rx.search(jref or "")
        if m:
            page = m.group(2)
            return f"J/{journal}/{m.group(1)}/{letter if letter and page[0].isdigit() else ''}{page}"
    return None


def ascii_lower(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().strip()


def same_author_and_year(cat, author, year):
    """Is the VizieR creator ('de Graaff A.', 'Hviding R.E.') this first author, and the year plausible?"""
    toks = (cat.get("creator") or "").split()
    while len(toks) > 1 and re.fullmatch(r"(?:[A-Z][a-z]?\.-?)+|[A-Z]", toks[-1]):
        toks.pop()
    surname, a = ascii_lower(" ".join(toks)), ascii_lower(author)
    year_ok = cat.get("year") is not None and 0 <= cat["year"] - int(year) <= 2
    return bool(surname) and year_ok and (a == surname or a.endswith(" " + surname))


def update_vizier(registry, papers, zoo_bibs):
    """Search VizieR, add catalogues to `registry` (name -> info) and link each to a paper.

    Links, most exact first: the catalogue cites the paper's ADS bibcode; the catalogue name is the one
    derived from the paper's bibcode or journal reference, and the first author and year agree; the
    catalogue came from the LRD keyword search and exactly one inbox paper has the same first author and
    a plausible year.
    """
    found = {}
    for w in VIZIER_WORDS:
        for c in vizier_meta(**{"-words": w}):
            found[c["name"]] = {**c, "via": "keywords"}
        time.sleep(1)

    linked = {n for n, c in registry.items() if c.get("arxiv")}
    expected = {}  # VizieR name derived from the paper's bibcode or journal reference -> paper
    for p in papers:
        name = vizier_name_from_bibcode(p.get("bibcode") or "") or vizier_name_from_jref(p.get("journal_ref"))
        if name and not any(n in linked for n in p.get("vizier", [])):
            expected[name] = p
    names = sorted(set(expected) - set(found))
    for i in range(0, len(names), 40):
        # When none of the requested catalogues exists, VizieR falls back to a slow search that returns
        # hundreds of unrelated catalogues; one catalogue that does exist (Perger+25) prevents that.
        for c in vizier_meta(**{"-source": " ".join([VIZIER_ANCHOR] + names[i:i + 40])}):
            if c["name"] in expected:
                found.setdefault(c["name"], {**c, "via": "lookup"})
        time.sleep(1)
    # ADS says there is CDS data but the name could not be derived (other journals): exact bibcode search
    extra = [p for p in papers if p.get("ads_cds") and p.get("bibcode")
             and not any(c.get("bibcode") == p["bibcode"] for c in found.values())][:20]
    for p in extra:
        for c in vizier_meta(**{"-words": p["bibcode"]}):
            if c.get("bibcode") == p["bibcode"]:
                found.setdefault(c["name"], {**c, "via": "lookup"})
        time.sleep(1)

    today = dt.date.today().isoformat()
    for name, c in found.items():
        info = registry.setdefault(name, {"first_seen": today})
        info.update({k: c[k] for k in ("title", "creator", "bibcode", "year", "published") if c.get(k) is not None})

    by_bib = {p["bibcode"]: p for p in papers if p.get("bibcode")}
    by_zoo = {p["zoo_key"]: p for p in papers if p.get("zoo_key")}
    by_arxiv = {p["arxiv"]: p for p in papers}
    for name, info in registry.items():
        p = by_bib.get(info.get("bibcode")) or by_zoo.get(zoo_bibs.get(info.get("bibcode")))
        if p is None and name in expected:
            q = expected[name]
            p = q if q["authors"] and same_author_and_year(info, q["authors"][0], q["published"][:4]) else None
        if p is None and not info.get("arxiv") and found.get(name, {}).get("via") == "keywords":
            cands = [q for q in papers if q["authors"] and same_author_and_year(info, q["authors"][0], q["published"][:4])]
            p = cands[0] if len(cands) == 1 else None
        if p is not None:
            info["arxiv"] = p["arxiv"]
        zoo = zoo_bibs.get(info.get("bibcode")) or by_arxiv.get(info.get("arxiv"), {}).get("zoo_key")
        if zoo:
            info["zoo"] = zoo

    for p in papers:
        names = sorted(n for n, c in registry.items() if c.get("arxiv") == p["arxiv"])
        if names:
            p["vizier"] = names
        else:
            p.pop("vizier", None)


# ---------- GitHub issues ----------

def gh(method, path, data=None):
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GH_TOKEN")
    body = json.dumps(data).encode() if data is not None else None
    return json.loads(http(f"https://api.github.com/repos/{repo}/{path}", data=body, method=method, timeout=30,
                           headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}) or b"null")


def existing_issues():
    """arXiv ID or VizieR name -> issue, for every issue the monitor opened (open or closed)."""
    out, page = {}, 1
    while True:
        batch = gh("GET", f"issues?state=all&labels=new-paper&per_page=100&page={page}")
        for i in batch:
            m = re.match(r"\[(?:arXiv|VizieR) ([^\]]+)\]", i["title"])
            if m:
                out[m.group(1)] = i
        if len(batch) < 100:
            return out
        page += 1


def open_prs():
    """arXiv ID -> {number, url, title} of the open pull request that names it: in its title ("Add Smith+26
    (arXiv:2611.01234): ..."), its branch name (claude/ingest-ignore-2611.01234) or the
    "<!-- lrdzoo-papers: 2611.01234 2611.05678 -->" line of its body (the weekly routine's batch PRs). Other
    arXiv IDs in a body (cross-checks, skipped papers) do not count."""
    out, page = {}, 1
    while True:
        batch = gh("GET", f"pulls?state=open&per_page=100&page={page}")
        for pr in sorted(batch, key=lambda pr: pr["number"]):  # a paper named by two PRs gets the older one
            marker = PAPERS_MARKER.search(pr.get("body") or "")
            text = " ".join([pr["title"], pr["head"]["ref"], marker.group(1) if marker else ""])
            for arxiv in ARXIV_ID.findall(text):
                out.setdefault(arxiv, {"number": pr["number"], "url": pr["html_url"], "title": pr["title"]})
        if len(batch) < 100:
            return out
        page += 1


def mark_pending_prs(papers):
    """Set or clear each paper's "pr" from the open pull requests; keep last run's marks if GitHub fails."""
    if not (os.environ.get("GITHUB_REPOSITORY") and os.environ.get("GH_TOKEN")):
        print("GitHub: no GH_TOKEN / GITHUB_REPOSITORY; 'PR pending' marks are kept from the last run")
        return
    try:
        prs = open_prs()
    except Exception as e:
        warn(f"GitHub pull request check failed ({e}); 'PR pending' marks are kept from the last run")
        return
    for p in papers:
        if p["arxiv"] in prs:
            p["pr"] = prs[p["arxiv"]]
        else:
            p.pop("pr", None)
    pending = [p for p in papers if p.get("pr")]
    print(f"GitHub: {len(pending)} inbox paper(s) in an open pull request "
          f"({sum(p['status'] == 'todo' for p in pending)} still to review)")
    for p in pending:
        print(f"  {p['arxiv']}  PR #{p['pr']['number']}  {p['title'][:70]}")


def vizier_lines(names, registry):
    return "".join(f"- VizieR **{n}**: {registry[n].get('title', '')} "
                   f"https://vizier.cds.unistra.fr/viz-bin/VizieR?-source={n}\n" for n in names)


def issue_body(paper, registry, backlog=False):
    authors = ", ".join(paper["authors"][:6]) + (" et al." if len(paper["authors"]) > 6 else "")
    found = ("\n_Found by the ADS full-text search: the abstract does not mention little red dots._\n"
             if paper.get("fulltext_only") else "")
    old = (f"\n_From the backlog: in the inbox since {paper.get('first_seen', '?')}, opened by "
           f"`arxiv_monitor.py --backfill-issues`._\n" if backlog else "")
    tables = f"\nMachine-readable table(s):\n{vizier_lines(paper['vizier'], registry)}" if paper.get("vizier") else ""
    return (f"**{paper['title']}**\n{authors}\n\nhttps://arxiv.org/abs/{paper['arxiv']} "
            f"(submitted {paper['published']})\n{found}{old}{tables}\n> {paper['abstract'][:1200]}\n\n"
            f"- [ ] Does it list objects with coordinates? If yes, add `data/papers/<key>/` (see data/SCHEMA.md)\n"
            f"- [ ] Otherwise add `\"{paper['arxiv']}\": <reason>` to data/arxiv_ignore.yaml\n")


def issue_labels(paper):
    table = bool(paper.get("vizier"))
    return ["new-paper"] + (["has-sample"] if paper["sample_hint"] or table else []) + (["vizier"] if table else [])


def open_issues(new, with_table, unmatched, registry, backlog=(), backfill=0):
    """Open an issue for each new 'todo' paper (abstract match, or any paper with a VizieR table). A 'todo'
    paper with a VizieR table gets labels 'has-sample' + 'vizier' and a comment on its open issue, or a new
    issue if it never had one; an LRD catalogue on VizieR that matches no paper gets its own issue.
    Then, if backfill > 0, open issues for up to `backfill` papers of `backlog` (in its order) that never had
    one, with the same labels: papers from before the monitor opened issues, and new papers left over when a
    run hit MAX_ISSUES_PER_RUN. Each kind has its own limit, and every step checks the existing issues
    first, so nothing is opened twice and a run that hits a limit catches up later."""
    if not (os.environ.get("GITHUB_REPOSITORY") and os.environ.get("GH_TOKEN")):
        print("  (no GH_TOKEN / GITHUB_REPOSITORY; not opening issues)")
        return
    issues = existing_issues()
    limit, opened = {"new": MAX_ISSUES_PER_RUN, "backfill": backfill}, {"new": 0, "backfill": 0}

    def create(key, title, body, labels, kind="new"):
        if key in issues or opened[kind] >= limit[kind]:
            return
        if any(opened.values()):
            time.sleep(1)  # GitHub asks clients to pause between requests that create content
        issues[key] = gh("POST", "issues", {"title": title, "body": body, "labels": labels})
        opened[kind] += 1
        print(f"  opened issue {issues[key]['html_url']}{' (backlog)' if kind == 'backfill' else ''}")

    for p in with_table:
        issue = issues.get(p["arxiv"])
        if issue and issue["state"] == "open" and "vizier" not in {l["name"] for l in issue["labels"]}:
            gh("POST", f"issues/{issue['number']}/labels", {"labels": ["has-sample", "vizier"]})
            gh("POST", f"issues/{issue['number']}/comments",
               {"body": f"This paper has a table on VizieR:\n{vizier_lines(p['vizier'], registry)}"})
            print(f"  labelled issue #{issue['number']} (VizieR table)")
        create(p["arxiv"], f"[arXiv {p['arxiv']}] {p['title']}", issue_body(p, registry), ["new-paper", "has-sample", "vizier"])
    for p in new:
        if not p.get("fulltext_only"):
            create(p["arxiv"], f"[arXiv {p['arxiv']}] {p['title']}", issue_body(p, registry), issue_labels(p))
    for name in unmatched:
        c = registry[name]
        create(name, f"[VizieR {name}] {c.get('title', '')}",
               f"VizieR has a catalogue about little red dots that matches no paper in the inbox or the zoo:\n"
               f"{vizier_lines([name], registry)}\nADS: https://ui.adsabs.harvard.edu/abs/"
               f"{urllib.parse.quote(c.get('bibcode', ''))}\n\n"
               f"- [ ] Find the paper; if it lists objects with coordinates, add `data/papers/<key>/` (see data/SCHEMA.md)\n",
               ["new-paper", "has-sample", "vizier"])
    for p in backlog:
        if opened["backfill"] >= backfill:
            break
        create(p["arxiv"], f"[arXiv {p['arxiv']}] {p['title']}", issue_body(p, registry, backlog=True),
               issue_labels(p), "backfill")
    if backfill:
        print(f"  backlog: opened {opened['backfill']} issue(s); "
              f"{sum(p['arxiv'] not in issues for p in backlog)} 'todo' paper(s) still without an issue")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30, help="look back this many days (default 30)")
    ap.add_argument("--open-issues", action="store_true", help="open/label GitHub issues for new papers and tables")
    ap.add_argument("--backfill-issues", type=int, default=0, metavar="N",
                    help="also open issues for the N oldest 'todo' papers that never had one (default 0)")
    args = ap.parse_args()

    inbox = json.loads(INBOX.read_text()) if INBOX.exists() else {"papers": []}
    by_id = {p["arxiv"]: p for p in inbox["papers"]}
    registry = inbox.get("vizier", {})
    known, zoo_bibs = known_papers()
    ignored = ignored_ids()
    today = dt.date.today().isoformat()
    token = os.environ.get("ADS_API_TOKEN")

    try:
        found, source = fetch(args.days), "api"
    except Exception as e:
        warn(f"arXiv search API failed ({e}); running the same search on arXiv OAI-PMH")
        try:
            found, source = fetch_oai(args.days), "oai-pmh"
        except Exception as e2:
            warn(f"arXiv OAI-PMH failed too ({e2}); the arXiv part of the inbox is not updated today")
            found, source = [], None
    if source:
        print(f"arXiv ({source}): {len(found)} matching paper(s) from the last {args.days} days")
    # OAI-PMH gives TeX where the API gives Unicode (\sigma vs σ, parsed author strings): for papers already
    # in the inbox take only the journal reference and DOI from it, so the inbox does not flip between the two
    refresh = ("title", "authors", "journal_ref", "sample_hint", "abstract", "doi") if source == "api" else \
              ("journal_ref", "doi")

    new = []
    for p in found:
        if p["arxiv"] not in by_id:
            p["first_seen"] = today
            by_id[p["arxiv"]] = p
            new.append(p)
        else:
            by_id[p["arxiv"]].update({k: p[k] for k in refresh if k in p})
            by_id[p["arxiv"]].pop("fulltext_only", None)
    if token:
        try:
            for p in fetch_ids([i for i in ads_fulltext(token, args.days) if i not in by_id], use_api=source == "api"):
                p["first_seen"], p["fulltext_only"] = today, True
                by_id[p["arxiv"]] = p
                new.append(p)
        except Exception as e:  # ADS is optional; never let it stop the arXiv update
            print(f"ADS full-text search failed: {e}")

    for p in by_id.values():
        if p["arxiv"] in known:
            p["status"], p["zoo_key"] = "in_zoo", known[p["arxiv"]]
        elif p["arxiv"] in ignored:
            p["status"], p["ignore_reason"] = "ignored", ignored[p["arxiv"]]
        else:
            p["status"] = "todo"

    papers = sorted(by_id.values(), key=lambda p: (p["published"], p["arxiv"]), reverse=True)
    if token:
        try:
            ads_enrich(token, papers)
        except Exception as e:
            print(f"ADS bibcode lookup failed: {e}")
    before = {p["arxiv"]: set(p.get("vizier", [])) for p in papers}
    try:
        update_vizier(registry, papers, zoo_bibs)
    except Exception as e:  # keep last run's VizieR links
        warn(f"VizieR check failed ({e}); VizieR links in the inbox are kept from the last run")
    for p in papers:
        p.pop("ads_cds", None)
    mark_pending_prs(papers)

    # "updated" is the last day arXiv was actually checked (the page shows it as "last check")
    INBOX.write_text(json.dumps({"updated": today if source else inbox.get("updated", today), "query": QUERY,
                                 "ads": bool(token), "papers": papers,
                                 "vizier": dict(sorted(registry.items()))}, indent=1, ensure_ascii=False) + "\n")

    todo = [p for p in new if p["status"] == "todo"]
    print(f"{len(new)} new paper(s), {len(todo)} to review; inbox has {len(papers)} papers")
    for p in todo:
        tags = ("[sample?] " if p["sample_hint"] else "") + ("[VizieR] " if p.get("vizier") else "") + \
               ("[full text] " if p.get("fulltext_only") else "")
        print(f"  {p['arxiv']}  {tags}{p['title'][:90]}")
    flagged = [p for p in papers if set(p.get("vizier", [])) - before.get(p["arxiv"], set())]
    unmatched = [n for n, c in registry.items() if not c.get("arxiv") and not c.get("zoo")]
    with_table = [p for p in papers if p.get("vizier")]
    print(f"VizieR: {len(registry)} catalogue(s) known, {len(with_table)} inbox paper(s) with a table "
          f"({sum(p['status'] == 'todo' for p in with_table)} to review)")
    for p in flagged:
        print(f"  new table for {p['arxiv']}: {', '.join(p['vizier'])}  {p['title'][:70]}")
    for n in unmatched:
        print(f"  LRD catalogue matching no paper: {n}  {registry[n].get('title', '')}")
    # backlog for --backfill-issues: 'todo' papers that would get an issue if they were new, oldest first;
    # a paper already in an open pull request needs no issue
    backlog = sorted((p for p in papers if p["status"] == "todo" and not p.get("fulltext_only") and not p.get("pr")),
                     key=lambda p: (p["published"], p["arxiv"]))
    if args.open_issues:
        open_issues(todo, [p for p in with_table if p["status"] == "todo"], unmatched, registry,
                    backlog, args.backfill_issues)
    elif args.backfill_issues:
        open_issues([], [], [], registry, backlog, args.backfill_issues)


if __name__ == "__main__":
    main()
