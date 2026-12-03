import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW_DIR = os.path.join(ROOT, "data", "raw")


def default_dataset():
    """Prefer the official CPdescarga.txt if present, else the CSV mirror."""
    for name in ("CPdescarga.txt", "cpdescarga.txt", "sepomex_abril-2016.csv"):
        p = os.path.join(RAW_DIR, name)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(
        "No dataset found in data/raw – run: python scripts/download_data.py")
