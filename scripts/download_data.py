"""Fetch the postal catalog.

Preferred: the official Correos de México export (CPdescarga.txt) – download it
by hand from https://www.correosdemexico.gob.mx/SSLServicios/ConsultaCP/Descarga.aspx
(choose 'Formato TXT') and save it as data/raw/CPdescarga.txt; the loader
auto-detects that format.

Fallback (used for our benchmarks): a public GitHub mirror of the SEPOMEX
catalog (April 2016, 145,908 rows) that this script downloads.
"""
import os
import sys
import urllib.request

URL = "https://raw.githubusercontent.com/redrbrt/sepomex-zip-codes/master/sepomex_abril-2016.csv"
DEST = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "sepomex_abril-2016.csv")


def main():
    dest = os.path.abspath(DEST)
    if os.path.exists(dest):
        print("already present:", dest)
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    print("downloading", URL)
    urllib.request.urlretrieve(URL, dest)
    print("saved", dest, os.path.getsize(dest), "bytes")


if __name__ == "__main__":
    sys.exit(main())
