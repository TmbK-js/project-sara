"""Binary heap (array-backed) + Top-K (Module B).

``BinaryHeap`` is a MIN-heap on ``key(item)``.  For a max-heap pass
``key=lambda x: -score(x)``.  Every entry stores (key, seq, item); the
sequence number breaks ties so items never need to be comparable themselves
and equal keys come out FIFO.
"""
from .dynamic_array import DynamicArray


def _lt(a, b):
    """(priority, seq) ordering without allocating tuples."""
    return a[0] < b[0] or (a[0] == b[0] and a[1] < b[1])


class BinaryHeap:
    __slots__ = ("_a", "_key", "_seq")

    def __init__(self, key=None):
        self._a = DynamicArray()
        self._key = key if key is not None else (lambda x: x)
        self._seq = 0

    def __len__(self):
        return len(self._a)

    def is_empty(self):
        return len(self._a) == 0

    def push(self, item, priority=None):
        k = self._key(item) if priority is None else priority
        self._a.append((k, self._seq, item))
        self._seq += 1
        self._sift_up(len(self._a) - 1)

    def peek(self):
        if not self._a:
            raise IndexError("peek from empty heap")
        return self._a[0][2]

    def peek_priority(self):
        return self._a[0][0]

    def pop(self):
        a = self._a
        if not a:
            raise IndexError("pop from empty heap")
        top = a[0]
        last = a.pop()
        if a:
            a[0] = last
            self._sift_down(0)
        return top[2]

    def pop_with_priority(self):
        k = self._a[0][0]
        return k, self.pop()

    def replace_top(self, item, priority=None):
        """Pop the min and push `item` in one sift (used by Top-K)."""
        k = self._key(item) if priority is None else priority
        self._a[0] = (k, self._seq, item)
        self._seq += 1
        self._sift_down(0)

    def _sift_up(self, i):
        d = self._a._data
        entry = d[i]
        while i > 0:
            p = (i - 1) >> 1
            pe = d[p]
            if entry[0] < pe[0] or (entry[0] == pe[0] and entry[1] < pe[1]):
                d[i] = d[p]
                i = p
            else:
                break
        d[i] = entry

    def _sift_down(self, i):
        d = self._a._data
        n = len(self._a)
        entry = d[i]
        while True:
            l = 2 * i + 1
            if l >= n:
                break
            c = l
            r = l + 1
            if r < n and _lt(d[r], d[l]):
                c = r
            if _lt(d[c], entry):
                d[i] = d[c]
                i = c
            else:
                break
        d[i] = entry


def top_k(items, k, score):
    """The k items with the HIGHEST score, best first.  O(n log k) time, O(k) memory.

    Mental picture: a min-heap of size k, whose root is the WEAKEST of the
    champions. A new item only enters if it beats the root.
    Example, k=3: heap holds scores 50, 40, 30 (root = 30).
      * new item 45 > 30 -> it replaces the root; heap is now 50, 45, 40 (root = 40).
      * new item 20 <= 40 -> discarded with a single comparison.

    Why O(n log k) and not O(n log n): each of the n items costs one O(1)
    comparison against the root, and only the ones that win pay an O(log k)
    sift-down, since the heap never grows beyond k. Sorting everything first
    would cost O(n log n) time and O(n) memory.
    """
    if k <= 0:
        return DynamicArray()
    heap = BinaryHeap()
    for it in items:
        s = score(it)
        if len(heap) < k:
            heap.push(it, priority=s)
        elif s > heap.peek_priority():
            heap.replace_top(it, priority=s)
    out = DynamicArray(len(heap) or 1)
    while not heap.is_empty():
        out.append(heap.pop())          # ascending
    # reverse in place -> best first
    i, j = 0, len(out) - 1
    while i < j:
        out.swap(i, j)
        i += 1
        j -= 1
    return out
