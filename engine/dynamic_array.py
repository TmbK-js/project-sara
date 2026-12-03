"""Growable array built on top of a fixed-size block of slots.

The ONLY primitive we borrow from Python is ``[None] * capacity`` – a fixed,
contiguous block of references (the equivalent of ``malloc`` in C).  We never
call ``list.append``, ``list.insert``, ``list.sort`` etc.; growth, shrinking and
bounds checking are all done here.
"""


def new_block(capacity):
    """Allocate a fixed-size block of empty slots (our 'raw memory')."""
    return [None] * capacity


class DynamicArray:
    __slots__ = ("_data", "_size", "_cap")

    def __init__(self, capacity=8):
        self._cap = capacity if capacity > 0 else 1
        self._data = new_block(self._cap)
        self._size = 0

    # ---------- construction ----------
    @classmethod
    def from_iterable(cls, items):
        arr = cls()
        for x in items:
            arr.append(x)
        return arr

    def copy(self):
        arr = DynamicArray(self._size or 1)
        for i in range(self._size):
            arr._data[i] = self._data[i]
        arr._size = self._size
        return arr

    # ---------- capacity management ----------
    def _resize(self, new_cap):
        block = new_block(new_cap)
        data = self._data
        for i in range(self._size):
            block[i] = data[i]
        self._data = block
        self._cap = new_cap

    def append(self, value):
        if self._size == self._cap:
            self._resize(self._cap * 2)          # amortised O(1)
        self._data[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty DynamicArray")
        self._size -= 1
        value = self._data[self._size]
        self._data[self._size] = None
        if 0 < self._size < self._cap // 4 and self._cap > 8:
            self._resize(self._cap // 2)
        return value

    def clear(self):
        self._data = new_block(8)
        self._cap = 8
        self._size = 0

    # ---------- access ----------
    def _check(self, i):
        if i < 0:
            i += self._size
        if not 0 <= i < self._size:
            raise IndexError("DynamicArray index out of range")
        return i

    def __getitem__(self, i):
        return self._data[self._check(i)]

    def __setitem__(self, i, value):
        self._data[self._check(i)] = value

    def swap(self, i, j):
        d = self._data
        d[i], d[j] = d[j], d[i]

    def __len__(self):
        return self._size

    def __iter__(self):
        data = self._data
        for i in range(self._size):
            yield data[i]

    def __bool__(self):
        return self._size > 0

    def __repr__(self):
        shown = ", ".join(repr(self._data[i]) for i in range(min(self._size, 10)))
        more = ", ..." if self._size > 10 else ""
        return f"DynamicArray([{shown}{more}], size={self._size})"

    def slice(self, start, stop):
        out = DynamicArray(max(stop - start, 1))
        for i in range(max(start, 0), min(stop, self._size)):
            out.append(self._data[i])
        return out

    def to_list(self):
        """Export for printing / tests only (crosses into stdlib land)."""
        return [self._data[i] for i in range(self._size)]
