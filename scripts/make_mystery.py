"""Rehearsal generator for the Surprise Round.

Creates 'mystery' variants of the catalog so the team can practise adapting
the engine in 20 minutes:

    python scripts/make_mystery.py dirty      -> data/mystery_dirty.csv
    python scripts/make_mystery.py dupes      -> data/mystery_dupes.csv
    python scripts/make_mystery.py large 10   -> data/mystery_large.csv   (10x rows)
    python scripts/make_mystery.py official   -> data/mystery_official.txt (pipe, latin-1)

Then e.g.:  python cli.py --data data/mystery_dirty.csv -c stats
"""
import csv
import os
import random
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from engine.config import default_dataset, ROOT          # noqa: E402
from engine.dataset import load_records                  # noqa: E402

HEADER = ["idEstado", "estado", "idMunicipio", "municipio", "ciudad", "zona", "cp", "asentamiento", "tipo"]


def rows(records):
    for r in records:
        yield ["", r.state, "", r.municipality, r.city, r.zone, r.cp, r.settlement, r.settlement_type]


def write_csv(path, it):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        n = 0
        for row in it:
            w.writerow(row)
            n += 1
    print(f"wrote {n:,} rows -> {path}")


def dirty(records, rnd):
    for row in rows(records):
        x = rnd.random()
        if x < 0.03:
            row[6] = row[6].lstrip("0")                 # Excel ate the leading zero
        elif x < 0.05:
            row[6] = row[6] + ".0"                      # float artefact
        elif x < 0.06:
            row[6] = rnd.choice(["N/A", "", "9700", "970000", "ABCDE", "-1"])
        elif x < 0.08:
            row[7] = "  " + row[7].upper() + "   "      # SHOUTING + padding
        elif x < 0.09:
            row[7] = ""                                 # missing name
        elif x < 0.10:
            row[3] = row[3].replace("á", "a").replace("é", "e")   # accents lost
        yield row


def dupes(records, rnd):
    for row in rows(records):
        yield row
        if rnd.random() < 0.2:
            yield list(row)
        if rnd.random() < 0.05:
            r2 = list(row)
            r2[7] = r2[7].lower()                       # near-duplicate, case only
            yield r2


def large(records, rnd, factor):
    for k in range(factor):
        for row in rows(records):
            if k:
                row[7] = f"{row[7]} Sección {k}"
            yield row


def main():
    kind = sys.argv[1] if len(sys.argv) > 1 else "dirty"
    records, _ = load_records(default_dataset())
    rnd = random.Random(99)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    if kind == "dirty":
        write_csv(os.path.join(ROOT, "data", "mystery_dirty.csv"), dirty(records, rnd))
    elif kind == "dupes":
        write_csv(os.path.join(ROOT, "data", "mystery_dupes.csv"), dupes(records, rnd))
    elif kind == "large":
        factor = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        write_csv(os.path.join(ROOT, "data", "mystery_large.csv"), large(records, rnd, factor))
    elif kind == "official":
        path = os.path.join(ROOT, "data", "mystery_official.txt")
        with open(path, "w", encoding="latin-1", errors="replace") as f:
            f.write("El Catálogo Nacional de Códigos Postales, es elaborado por Correos de México\n")
            f.write("d_codigo|d_asenta|d_tipo_asenta|D_mnpio|d_estado|d_ciudad|d_CP|c_estado|c_oficina|"
                    "c_CP|c_tipo_asenta|c_mnpio|id_asenta_cpcons|d_zona|c_cve_ciudad\n")
            for r in records:
                f.write("|".join([r.cp, r.settlement, r.settlement_type, r.municipality, r.state,
                                  r.city, r.cp, "", "", "", "", "", "", r.zone, ""]) + "\n")
        print("wrote", path)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
