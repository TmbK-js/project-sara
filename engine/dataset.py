"""Record type + robust loader for the Correos de México / SEPOMEX catalog.

Supported inputs (auto-detected):
1. Official ``CPdescarga.txt``  – '|' separated, latin-1, 1 disclaimer line then
   header ``d_codigo|d_asenta|d_tipo_asenta|D_mnpio|d_estado|d_ciudad|...``
2. CSV mirrors (e.g. ``sepomex_abril-2016.csv``) with header
   ``idEstado,estado,idMunicipio,municipio,ciudad,zona,cp,asentamiento,tipo``

The loader is defensive (Surprise Round!): it trims whitespace, zero-pads
postal codes that lost their leading zero in Excel ('1000' -> '01000'),
rejects non-numeric / out-of-range codes, skips rows with missing names and can
drop exact duplicates.  Everything it does is counted in a LoadReport.
"""
import csv
import io

from .dynamic_array import DynamicArray
from .hash_table import HashTable
from .text import normalize


class Record:
    __slots__ = ("cp", "cp_int", "settlement", "settlement_type", "municipality",
                 "state", "city", "zone", "row_id")

    def __init__(self, cp, settlement, settlement_type, municipality, state,
                 city="", zone="", row_id=0):
        self.cp = cp
        self.cp_int = int(cp)
        self.settlement = settlement
        self.settlement_type = settlement_type
        self.municipality = municipality
        self.state = state
        self.city = city
        self.zone = zone
        self.row_id = row_id

    @property
    def mun_key(self):
        """Municipality names repeat across states (e.g. 'Benito Juárez'), so the
        unique key is state + municipality."""
        return normalize(self.state) + "|" + normalize(self.municipality)

    def dedupe_key(self):
        return self.cp + "|" + normalize(self.settlement) + "|" + normalize(self.municipality)

    def as_tuple(self):
        return (self.cp, self.settlement, self.settlement_type,
                self.municipality, self.state, self.city, self.zone)

    def __repr__(self):
        return f"<{self.cp} {self.settlement} ({self.settlement_type}), {self.municipality}, {self.state}>"


class LoadReport:
    def __init__(self):
        self.rows_read = 0
        self.loaded = 0
        self.bad_cp = 0
        self.padded_cp = 0
        self.missing_fields = 0
        self.duplicates = 0
        self.malformed = 0
        self.examples = DynamicArray()

    def note(self, msg):
        if len(self.examples) < 10:
            self.examples.append(msg)

    def as_dict(self):
        return {k: getattr(self, k) for k in ("rows_read", "loaded", "bad_cp",
                                              "padded_cp", "missing_fields",
                                              "duplicates", "malformed")}

    def __str__(self):
        d = self.as_dict()
        return ", ".join(f"{k}={v}" for k, v in d.items())


OFFICIAL_COLS = {"cp": "d_codigo", "settlement": "d_asenta", "type": "d_tipo_asenta",
                 "municipality": "D_mnpio", "state": "d_estado", "city": "d_ciudad",
                 "zone": "d_zona"}
MIRROR_COLS = {"cp": "cp", "settlement": "asentamiento", "type": "tipo",
               "municipality": "municipio", "state": "estado", "city": "ciudad",
               "zone": "zona"}


def clean_cp(raw, report):
    s = (raw or "").strip().strip('"').strip("'")
    if s.endswith(".0"):                         # Excel float artefact '97000.0'
        s = s[:-2]
    digits = "".join(ch for ch in s if not ch.isspace() and ch != "-")
    if not digits.isdigit() or not 1 <= len(digits) <= 5:
        return None
    if len(digits) < 5:
        report.padded_cp += 1
        digits = "0" * (5 - len(digits)) + digits
    if not 1000 <= int(digits) <= 99999:          # lowest real code is 01000 (CDMX)
        return None
    return digits


def _read_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def load_records(path, dedupe=True, limit=None):
    """Load the catalog into our own DynamicArray. Returns (records, report)."""
    text = _read_text(path)
    lines = text.splitlines()
    # find the header line (the official file has a disclaimer line first)
    start = 0
    for i in range(min(5, len(lines))):
        tokens = [t.strip().lower() for t in lines[i].replace("|", ",").split(",")]
        if "d_codigo" in tokens or "cp" in tokens:
            start = i
            break
    header_line = lines[start]
    delim = "|" if header_line.count("|") > header_line.count(",") else ","
    reader = csv.reader(io.StringIO("\n".join(lines[start:])), delimiter=delim)
    header = [h.strip() for h in next(reader)]
    cols = OFFICIAL_COLS if "d_codigo" in header else MIRROR_COLS
    idx = {}
    for name, col in cols.items():
        idx[name] = header.index(col) if col in header else -1
    if idx["cp"] < 0 or idx["settlement"] < 0 or idx["municipality"] < 0:
        raise ValueError(f"Unrecognised header: {header}")

    report = LoadReport()
    records = DynamicArray(1024)
    seen = HashTable(1 << 18) if dedupe else None
    width = len(header)

    def field(row, name):
        j = idx[name]
        return " ".join(row[j].split()) if 0 <= j < len(row) else ""

    for row in reader:
        if not row or (len(row) == 1 and not row[0].strip()):
            continue
        report.rows_read += 1
        if len(row) < min(width, max(idx.values()) + 1):
            report.malformed += 1
            report.note(f"malformed row {report.rows_read}: {row!r}")
            continue
        cp = clean_cp(row[idx["cp"]], report)
        if cp is None:
            report.bad_cp += 1
            report.note(f"bad cp row {report.rows_read}: {row[idx['cp']]!r}")
            continue
        settlement = field(row, "settlement")
        municipality = field(row, "municipality")
        state = field(row, "state")
        if not settlement or not municipality or not state:
            report.missing_fields += 1
            report.note(f"missing field row {report.rows_read}: {row!r}")
            continue
        rec = Record(cp, settlement, field(row, "type"), municipality, state,
                     field(row, "city"), field(row, "zone"), row_id=report.rows_read)
        if dedupe:
            k = rec.dedupe_key()
            if k in seen:
                report.duplicates += 1
                continue
            seen.put(k, True)
        records.append(rec)
        report.loaded += 1
        if limit is not None and report.loaded >= limit:
            break
    return records, report
