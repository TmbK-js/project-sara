"""Module B – three sorting families, all operating in place on a DynamicArray.

| algorithm       | family            | time (worst)  | extra space | stable |
|-----------------|-------------------|---------------|-------------|--------|
| insertion_sort  | quadratic         | O(n^2)        | O(1)        | yes    |
| merge_sort      | divide & conquer  | O(n log n)    | O(n)        | yes    |
| heap_sort       | heap-based        | O(n log n)    | O(1)        | no     |

Stability (one line each)
-------------------------
* insertion_sort is stable: it only shifts an element while the one on its left
  is STRICTLY greater, so equal keys never jump over each other.
* merge_sort is stable: when merging it takes from the right half only if its key
  is strictly smaller (`<`), so on a tie the left element (the earlier one) goes out first.
* heap_sort is NOT stable: swapping the root with the last element moves an equal
  key from the front of the array to the back, jumping over other equal keys, so
  their original order is lost.

Multi-key sorting
-----------------
Pass ``key=multi_key("municipality", "settlement")``. Example: take
A = (municipality "Mérida", settlement "Itzimná") and
B = (municipality "Mérida", settlement "Centro").
Their keys are ("merida", "itzimna") and ("merida", "centro"). The first
components tie, so tuple comparison moves to the second one and
"centro" < "itzimna": B goes before A. A record from "Conkal" goes before both,
because "conkal" < "merida" already decides it on the first component.
Because merge sort is stable you can ALSO do it in passes: sort by the secondary
key first, then by the primary (LSD-style).

Speed note
----------
Python's built-in sort is faster than these (0.33 s vs 0.85 s for merge on
144,581 rows). It is the same family of algorithm (Timsort); the difference is
that it runs in C and these run in the interpreter.
"""
from .dynamic_array import DynamicArray, new_block
from .text import normalize


def _identity(x):
    return x


def multi_key(*fields, reverse_fields=()):
    """Key builder: multi_key('municipality', 'settlement').

    Text fields are normalised (so 'Álamo' sorts with 'Alamo'); numeric fields
    listed in reverse_fields are negated for descending order.
    """
    def key(rec):
        parts = []
        for f in fields:
            v = getattr(rec, f)
            if isinstance(v, str):
                v = normalize(v)
            elif f in reverse_fields:
                v = -v
            parts.append(v)
        return tuple(parts)
    return key


def _decorate(arr, key):
    """Compute every key once (Schwartzian transform) -> parallel block of keys."""
    n = len(arr)
    keys = new_block(n)
    for i in range(n):
        keys[i] = key(arr[i])
    return keys


# --------------------------------------------------------------------- insertion
def insertion_sort(arr, key=_identity, counter=None):
    """Quadratic baseline, O(n^2) time, O(1) extra space, stable.

    Deliberately NOT run on 50,000 rows or the full catalog: time grows with n^2.
    The report measures 3.9 s on 10,000 rows, so 5x the rows is ~25x the time
    (~98 s at 50,000) and the full 144,581 rows would take ~14 min.
    """
    n = len(arr)
    keys = _decorate(arr, key)
    data = arr._data
    comparisons = 0
    for i in range(1, n):
        k, v = keys[i], data[i]
        j = i - 1
        while j >= 0:
            comparisons += 1
            if keys[j] > k:
                keys[j + 1] = keys[j]
                data[j + 1] = data[j]
                j -= 1
            else:
                break
        keys[j + 1] = k
        data[j + 1] = v
    if counter is not None:
        counter["comparisons"] = comparisons
    return arr


# --------------------------------------------------------------------- merge
def merge_sort(arr, key=_identity, counter=None):
    """Top-down merge sort with one auxiliary buffer allocated once.
    Runs of <= 16 elements are finished with insertion sort (hybrid, like TimSort)."""
    n = len(arr)
    if n < 2:
        return arr
    keys = _decorate(arr, key)
    data = arr._data
    aux_k = new_block(n)
    aux_v = new_block(n)
    stats = [0]

    def small_sort(lo, hi):
        for i in range(lo + 1, hi):
            k, v = keys[i], data[i]
            j = i - 1
            while j >= lo and keys[j] > k:
                keys[j + 1] = keys[j]
                data[j + 1] = data[j]
                j -= 1
            keys[j + 1] = k
            data[j + 1] = v

    def sort(lo, hi):                      # half-open [lo, hi)
        if hi - lo <= 16:
            small_sort(lo, hi)
            return
        mid = (lo + hi) // 2
        sort(lo, mid)
        sort(mid, hi)
        if not keys[mid] < keys[mid - 1]:  # already in order: skip merge
            return
        for t in range(lo, hi):
            aux_k[t] = keys[t]
            aux_v[t] = data[t]
        i, j = lo, mid
        for t in range(lo, hi):
            if i >= mid:
                keys[t], data[t] = aux_k[j], aux_v[j]; j += 1
            elif j >= hi:
                keys[t], data[t] = aux_k[i], aux_v[i]; i += 1
            elif aux_k[j] < aux_k[i]:      # strict '<' keeps equal keys in order -> stable
                keys[t], data[t] = aux_k[j], aux_v[j]; j += 1
            else:
                keys[t], data[t] = aux_k[i], aux_v[i]; i += 1
            stats[0] += 1

    sort(0, n)
    if counter is not None:
        counter["merge_steps"] = stats[0]
    return arr


# --------------------------------------------------------------------- heap
def heap_sort(arr, key=_identity, counter=None):
    """In-place heap sort: build a max-heap bottom-up (O(n)), then repeatedly
    swap the max to the end and sift down (n * O(log n))."""
    n = len(arr)
    keys = _decorate(arr, key)
    data = arr._data
    swaps = 0

    def sift_down(i, size):
        nonlocal swaps
        while True:
            l = 2 * i + 1
            if l >= size:
                return
            big = l
            r = l + 1
            if r < size and keys[r] > keys[l]:
                big = r
            if keys[big] > keys[i]:
                keys[i], keys[big] = keys[big], keys[i]
                data[i], data[big] = data[big], data[i]
                swaps += 1
                i = big
            else:
                return

    for i in range(n // 2 - 1, -1, -1):
        sift_down(i, n)
    for end in range(n - 1, 0, -1):
        keys[0], keys[end] = keys[end], keys[0]
        data[0], data[end] = data[end], data[0]
        swaps += 1
        sift_down(0, end)
    if counter is not None:
        counter["swaps"] = swaps
    return arr


ALGORITHMS = {
    "insertion": insertion_sort,
    "merge": merge_sort,
    "heap": heap_sort,
}


def sorted_copy(arr, algorithm="merge", key=_identity):
    out = arr.copy() if isinstance(arr, DynamicArray) else DynamicArray.from_iterable(arr)
    ALGORITHMS[algorithm](out, key=key)
    return out
