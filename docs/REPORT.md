---
title: "Yucatán Data Labs – Postal Code Search Engine"
subtitle: "Technical report"
---

# 1. Goal and dataset

The current system answers every question about Mexico's postal catalog by scanning every row. We
replaced that scan with one hand-built data structure per type of question and measured the result
at n = 1,000 / 10,000 / 50,000 / 144,581 rows.

**Data.** We used the SEPOMEX catalog (April 2016 GitHub mirror, 145,908 rows). The loader also reads
the official `CPdescarga.txt` format (pipe-separated, latin-1). While loading, the cleaning report found
that **1,309 Mexico City codes had lost their leading zero** (`1000` instead of `01000`) and that there were
**1,327 duplicate rows**. We repaired the first and dropped the second, which leaves **144,581 clean rows**,
32,467 distinct postal codes, 78,498 distinct settlement names and 2,457 municipalities.

**Rule.** No `dict`, `set`, `sorted`, `heapq`, `bisect` or `collections` inside our structures. The only
primitive we borrow is a fixed block `[None]*n`. Python's built-ins appear in the benchmark as a baseline.

# 2. Design decisions

| Module | Structure | Key decision and why |
|---|---|---|
| A – storage | `DynamicArray` | Doubles when full and halves at ¼ load, so append is amortized O(1). Every other index stores references into it, so each record exists once. |
| A – exact | `HashTable` | Open addressing with **double hashing**. Postal codes are consecutive, and linear probing would form primary clusters on them. An odd step over a power-of-two table visits every slot. Own FNV-1a and Knuth hashes, tombstones for deletes, max load 0.6. Measured: **1.8 average probes**. |
| A – range | `AVLTree` (and plain `BST`) | Values are kept in buckets, so a postal code shared by several settlements is one node. The range walk is iterative and pruned, O(log n + k). It uses AVL because the catalog ships sorted (see §4). |
| A – autocomplete | `Trie` | First-child/next-sibling nodes keep each node at a fixed size and the siblings sorted, so results come out alphabetically for free. Names are normalized (case and accents). 616,629 nodes. |
| B – sorting | insertion / merge / heap | Merge sort is hybrid (insertion sort for runs of 16 or fewer) and skips the merge when the halves are already in order. Multi-key sorting uses a tuple of normalized fields, computed once per element. |
| B – Top-K | `BinaryHeap` | A min-heap of size K: a new item enters only if it beats the root. O(n log K) time, O(K) memory. |
| C – graph | adjacency lists | See §3. |
| D – history | 2 `Stack`s + `Queue` | Same undo/redo semantics as a text editor; a new query clears the redo stack. Failed queries are never recorded. One failing batch item does not abort the batch. |
| Booster | `LRUCache` | Our hash table plus a doubly linked list with sentinels, so get and put are O(1). |
| Booster | fuzzy search | One Levenshtein row per trie node, shared by every word below it. A subtree is pruned once min(row) > d. |
| Booster | `DiskIndex` | The catalog sorted by postal code is written to disk, plus a 19-byte fixed-width index with one entry per code. Binary search uses `seek()`, so RAM stays O(1). |

# 3. Graph model

* **Node:** a municipality, keyed by `state|municipality` because 7 states each have a "Benito Juárez".
* **Local edge:** two municipalities that own codes in the same **3-digit postal district**. Correos
  assigns a district to one contiguous delivery area, so sharing one means sharing a delivery route.
  This produces 9,801 edges and needs no coordinates.
* **Trunk edges (572):** district edges alone left 524 disconnected islands. Mail moves through a
  hierarchy, so we connect the *hub* of each district (the municipality with the most distinct codes)
  to the hub of the next district in the same state, and each state's hub to the hub of every state it
  shares a land border with (a 32-state table). The hubs this picks are real regional centers: Mérida,
  Monterrey, Guadalajara, Othón P. Blanco (Chetumal), and so on. Result: **1 connected component**.
* **Weight:** `1 + |median_cp(a) − median_cp(b)|`. Codes are assigned along delivery routes, so the
  numeric gap is a stand-in for route length. It is never negative, which Dijkstra requires.
* **Algorithms:** BFS (our `Queue`) for "within N hops", and Dijkstra (our `BinaryHeap`, lazy deletion,
  stops early at the target) for shortest paths. Example: Mérida → Benito Juárez (Cancún) takes 5 hops
  through Chetumal.

# 4. Complexity

| Operation | Brute force | Our structure | Extra memory |
|---|---|---|---|
| Exact lookup by postal code | O(n) | O(1) expected | O(n) |
| Range [lo, hi] | O(n) | O(log n + k) | O(n) |
| Autocomplete (prefix p, k results) | O(n·L) | O(\|p\|·σ + visited nodes) | O(total characters) |
| Fuzzy, distance d | O(U·L²) for U names | O(trie nodes reached before pruning × L) | – |
| Top-K | O(n + m log m) | O(m log K) | O(K) |
| Sort | – | insertion O(n²), merge O(n log n), heap O(n log n) | O(1) / O(n) / O(1) |
| BFS / Dijkstra | – | O(V+E) / O((V+E) log V) | O(V) |
| Undo, redo, enqueue, dequeue, LRU get/put | – | O(1) | O(history) |
| Disk lookup | – | O(log C) seeks | O(1) RAM |

# 5. Benchmark results

All times are means over 10–200 random queries, using `time.perf_counter`. Memory is the
`tracemalloc` peak while building. Python 3.13. Full tables are in `results/benchmark.md`.

![Brute force vs index (log-log)](../results/queries.png)

| Full catalog (144,581 rows) | Brute force | Our index | Speed-up |
|---|---:|---:|---:|
| Exact lookup | 5.93 ms | 1.6 µs | **3,797×** |
| Range (300 codes, ~694 rows returned) | 7.26 ms | 0.18 ms | **40×** |
| Autocomplete (10 results) | 185 ms | 0.10 ms | **1,781×** |
| Fuzzy search, distance ≤ 2 | 1.06 s | 15 ms | **69×** |
| Top-10 postal codes by number of settlements | 1.31 s (recount + sort) / 94 ms (sort only) | 18 ms | **72× / 5×** |

**Reading the results.** Brute-force times grow linearly with n. The hash lookup stays flat at about 1–2 µs.
Autocomplete grows only with the number of trie nodes it visits. Range has the smallest speed-up because
the query is *output-sensitive*: it has to copy about 694 records, so the k term dominates. Python's `dict`
is still about 20× faster than our hash table (0.08 µs against 1.6 µs) because it is written in C, while
our table pays interpreter overhead on every probe. The algorithm is the same.

**Sorting** by (municipality, settlement), 144,581 rows: merge sort 0.85 s, heap sort 1.09 s, Python
`sorted()` 0.33 s. Insertion sort took 3.9 s for 10k rows. Scaling by n², it would take about
98 s for 50k and about 14 minutes for the full catalog, so we skipped it there.

![Sorting](../results/sorting.png)

**Index cost (full catalog):** hash table 0.30 s and 6 MiB, AVL 0.71 s and 7 MiB, trie 2.6 s and 52 MiB,
graph 1.4 s and 6 MiB. The trie is the most expensive index because it stores one node per distinct
character path.

## Booster results

* **AVL vs BST.** On sorted keys the plain BST becomes a linked list: height = n, and at 8,000 keys it
  builds 23× slower and answers lookups 180× slower than the AVL. On the **real catalog in file order**
  (grouped by state), the BST reaches height **2,657** and takes **8.6 s** to build. The AVL has height
  **17** and builds in **0.57 s**.

![BST vs AVL](../results/bst_vs_avl.png)

* **LRU cache.** We ran 20,000 queries drawn from a Zipf distribution (s = 1.1) over 3,000 distinct
  queries, mixing lookup, range, autocomplete and fuzzy. Hit rate: 36% with 16 entries, 77% with 256,
  **90.5% with 1,024** (total time 3.07 s → 0.32 s, 9.6× less). Going to 4,096 entries only reaches 92%,
  which suggests about 1,024 is enough.
* **Fuzzy.** With pruning, a distance-2 search over 78k names takes 15 ms, against 1.06 s for computing
  the edit distance to every name.
* **Disk index.** Data file 9.9 MiB, index 602 KiB. A lookup takes 0.31 ms with 16 seeks and about
  107 KiB of Python memory, against 1.6 µs in RAM. It is about 190× slower than the in-memory index, but
  it works on catalogs too big to load.

# 6. Limitations and improvements

1. **Pure Python constant factors.** Our structures are 3–20× slower than the C-backed built-ins.
   A Cython or Rust port would keep the same design.
2. **Trie memory** (52 MiB, 617k nodes). A compressed radix trie merges single-child chains and would
   need several times fewer nodes.
3. **Graph weights** measure postal distance, not kilometers. With coordinates (INEGI) we would use
   haversine weights and could add A*.
4. **Fuzzy cost** grows quickly with d. For d ≥ 3 a BK-tree or a symmetric-delete index would scale better.
5. **The disk index is read-only.** Updates would need a B-tree with page splits.
6. **The data is from 2016.** Replacing it with the current official TXT needs no code changes.

# 7. Testing

56 tests (`python -m pytest -q tests`), passing in about 9 s. They include randomized differential tests
(our hash table against `dict` over 20,000 random operations, every sort against `sorted`, the trie
against brute-force prefix and edit-distance search, Dijkstra against Bellman-Ford), the 4 AVL rotation
cases plus an invariant checker, a dirty official-format fixture (bad codes, padding, latin-1, short rows,
missing fields, duplicates), and integration checks on the real catalog.
