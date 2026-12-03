"""Hash table with open addressing + double hashing (Module A, exact lookup).

Design
------
* Table size is always a power of two, so ``h & (cap-1)`` replaces ``%``.
* Collision resolution: **double hashing**.  ``h1`` picks the home slot and
  ``h2`` (forced odd) picks the probe step.  Because the step is odd and the
  size is a power of two, the probe sequence visits every slot – no infinite
  loops – and it avoids the primary clustering that linear probing suffers
  from when many keys are consecutive (postal codes 97000, 97001, ... are!).
* Deletion uses tombstones; tombstones count towards the load factor and are
  purged on the next resize.
* Max load factor 0.60 → table doubles.
* Our own hash functions: FNV-1a (32 bit) for strings, a Fibonacci/multiplicative
  hash for ints.  Python's built-in ``hash()`` is NOT used.
"""
from .dynamic_array import new_block

_EMPTY = None


class _Tombstone:
    __slots__ = ()

    def __repr__(self):
        return "<deleted>"


_DELETED = _Tombstone()

_FNV_OFFSET = 2166136261
_FNV_PRIME = 16777619
_MASK32 = 0xFFFFFFFF


def fnv1a(text):
    h = _FNV_OFFSET
    for ch in text:
        h ^= ord(ch)
        h = (h * _FNV_PRIME) & _MASK32
    return h


def int_hash(x):
    # Knuth multiplicative hashing with the golden-ratio constant (64-bit).
    return (x * 11400714819323198485) & 0xFFFFFFFFFFFFFFFF


def hash_pair(key):
    """Return (h1, h2) for a key.  h2 is a second, independent mix of the key."""
    if isinstance(key, int):
        h = int_hash(key)
        return h >> 32, (h & _MASK32) | 1
    if not isinstance(key, str):
        key = repr(key)
    h = fnv1a(key)
    # second hash: re-mix with a different multiplier (murmur3 finaliser)
    g = h ^ (h >> 16)
    g = (g * 0x85EBCA6B) & _MASK32
    g ^= g >> 13
    g = (g * 0xC2B2AE35) & _MASK32
    g ^= g >> 16
    return h, g | 1


class HashTable:
    __slots__ = ("_keys", "_vals", "_cap", "_size", "_used", "max_load",
                 "probes", "lookups", "max_probe", "resizes")

    def __init__(self, capacity=16, max_load=0.60):
        cap = 8
        while cap < capacity:
            cap <<= 1
        self._cap = cap
        self._keys = new_block(cap)
        self._vals = new_block(cap)
        self._size = 0          # live keys
        self._used = 0          # live keys + tombstones
        self.max_load = max_load
        # statistics (for the report)
        self.probes = 0
        self.lookups = 0
        self.max_probe = 0
        self.resizes = 0

    # ------------------------------------------------------------ internals
    def _find_slot(self, key):
        """Return (index, found).  If not found, index is the best insert slot."""
        mask = self._cap - 1
        h1, h2 = hash_pair(key)
        i = h1 & mask
        keys = self._keys
        first_tomb = -1
        n = 1
        while True:
            k = keys[i]
            if k is _EMPTY:
                self._record(n)
                return (first_tomb if first_tomb >= 0 else i), False
            if k is _DELETED:
                if first_tomb < 0:
                    first_tomb = i
            elif k == key:
                self._record(n)
                return i, True
            i = (i + h2) & mask
            n += 1

    def _record(self, n):
        self.lookups += 1
        self.probes += n
        if n > self.max_probe:
            self.max_probe = n

    def _resize(self, new_cap):
        old_keys, old_vals, old_cap = self._keys, self._vals, self._cap
        self._cap = new_cap
        self._keys = new_block(new_cap)
        self._vals = new_block(new_cap)
        self._size = 0
        self._used = 0
        self.resizes += 1
        for j in range(old_cap):
            k = old_keys[j]
            if k is not _EMPTY and k is not _DELETED:
                self._insert_fresh(k, old_vals[j])

    def _insert_fresh(self, key, value):
        mask = self._cap - 1
        h1, h2 = hash_pair(key)
        i = h1 & mask
        while self._keys[i] is not _EMPTY:
            i = (i + h2) & mask
        self._keys[i] = key
        self._vals[i] = value
        self._size += 1
        self._used += 1

    # ------------------------------------------------------------ public API
    def put(self, key, value):
        if (self._used + 1) > self._cap * self.max_load:
            # grow if mostly live keys, otherwise just rebuild to clear tombstones
            self._resize(self._cap * 2 if self._size + 1 > self._cap * self.max_load / 2
                         else self._cap)
        i, found = self._find_slot(key)
        if found:
            self._vals[i] = value
            return
        if self._keys[i] is _EMPTY:
            self._used += 1
        self._keys[i] = key
        self._vals[i] = value
        self._size += 1

    def get(self, key, default=None):
        i, found = self._find_slot(key)
        return self._vals[i] if found else default

    def setdefault(self, key, factory):
        """Return value for key, inserting ``factory()`` first if missing."""
        i, found = self._find_slot(key)
        if found:
            return self._vals[i]
        value = factory()
        self.put(key, value)
        return value

    def contains(self, key):
        return self._find_slot(key)[1]

    def remove(self, key):
        i, found = self._find_slot(key)
        if not found:
            raise KeyError(key)
        value = self._vals[i]
        self._keys[i] = _DELETED
        self._vals[i] = None
        self._size -= 1
        return value

    def __len__(self):
        return self._size

    def __contains__(self, key):
        return self.contains(key)

    def __getitem__(self, key):
        i, found = self._find_slot(key)
        if not found:
            raise KeyError(key)
        return self._vals[i]

    def __setitem__(self, key, value):
        self.put(key, value)

    def keys(self):
        for j in range(self._cap):
            k = self._keys[j]
            if k is not _EMPTY and k is not _DELETED:
                yield k

    def items(self):
        for j in range(self._cap):
            k = self._keys[j]
            if k is not _EMPTY and k is not _DELETED:
                yield k, self._vals[j]

    def values(self):
        for _, v in self.items():
            yield v

    @property
    def capacity(self):
        return self._cap

    @property
    def load_factor(self):
        return self._size / self._cap

    def avg_probes(self):
        return self.probes / self.lookups if self.lookups else 0.0

    def stats(self):
        return {
            "size": self._size, "capacity": self._cap,
            "load_factor": round(self.load_factor, 3),
            "avg_probes": round(self.avg_probes(), 3),
            "max_probe": self.max_probe, "resizes": self.resizes,
        }
