"""Booster – file-based index: query the catalog on disk without loading it.

build():   sorts the records by postal code (our merge sort) and writes
    <base>.dat  one record per line, '|' separated, ordered by cp
    <base>.idx  fixed-width entries "CCCCC OOOOOOOOOOOO\n" (19 bytes):
                one per DISTINCT postal code -> byte offset of its first line.
lookup(cp): binary search over the .idx file using seek() – O(log n) disk
    reads of 19 bytes each – then seek into .dat and read lines while the cp
    matches.  RAM used is O(1) regardless of file size, which is exactly what
    you want if the 'Surprise Round' hands you a 10x larger file.
"""
import os

from .dynamic_array import DynamicArray
from .dataset import Record
from .sorting import merge_sort

ENTRY = 19  # 5 cp + 1 space + 12 offset + 1 newline


def build(records, base):
    arr = records.copy()
    merge_sort(arr, key=lambda r: (r.cp_int, r.row_id))
    last = None
    with open(base + ".dat", "wb") as dat, open(base + ".idx", "wb") as idx:
        for r in arr:
            line = "|".join(f.replace("|", "/") for f in r.as_tuple()) + "\n"
            if r.cp != last:
                idx.write(f"{r.cp} {dat.tell():012d}\n".encode("ascii"))
                last = r.cp
            dat.write(line.encode("utf-8"))
    return base


class DiskIndex:
    def __init__(self, base):
        self.idx = open(base + ".idx", "rb")
        self.dat = open(base + ".dat", "rb")
        self.n = os.path.getsize(base + ".idx") // ENTRY
        self.reads = 0

    def close(self):
        self.idx.close()
        self.dat.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _entry(self, i):
        self.idx.seek(i * ENTRY)
        raw = self.idx.read(ENTRY)
        self.reads += 1
        return int(raw[:5]), int(raw[6:18])

    def _lower_bound(self, cp_int):
        lo, hi = 0, self.n
        while lo < hi:
            mid = (lo + hi) // 2
            if self._entry(mid)[0] < cp_int:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def _read_from(self, offset, stop_cp):
        self.dat.seek(offset)
        out = DynamicArray()
        while True:
            line = self.dat.readline()
            if not line:
                break
            parts = line.decode("utf-8").rstrip("\n").split("|")
            if int(parts[0]) > stop_cp:
                break
            out.append(Record(*parts))
        return out

    def lookup(self, cp):
        cp_int = int(cp)
        i = self._lower_bound(cp_int)
        if i >= self.n:
            return DynamicArray()
        key, off = self._entry(i)
        if key != cp_int:
            return DynamicArray()
        return self._read_from(off, cp_int)

    def range(self, lo, hi):
        i = self._lower_bound(lo)
        if i >= self.n:
            return DynamicArray()
        key, off = self._entry(i)
        if key > hi:
            return DynamicArray()
        return self._read_from(off, hi)
