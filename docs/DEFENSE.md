# Individual defense: 3 minutes per module

Each section gives a **one-line pitch**, **how it works**, the **numbers**, and the **questions to expect**.

## Hash table (`engine/hash_table.py`)
* **Pitch:** an exact postal-code lookup takes about 1 µs no matter how big the catalog is. Brute force takes about 8 ms.
* **How:** open addressing, capacity a power of two, `h1` gives the start slot and `h2` (forced odd) the step:
  `i = (i + h2) & (cap-1)`. Because the step is odd and the capacity is a power of two, every slot is reachable.
  Strings are hashed with FNV-1a, ints with Knuth multiplicative hashing. Deletes leave tombstones.
  The table doubles when the load reaches 0.6.
* **Why double hashing and not linear probing?** Postal codes are *consecutive* (97000, 97001...). Linear
  probing builds long primary clusters for that kind of key. Double hashing gives each key its own step.
  Measured: about 1.8 average probes at load 0.5.
* **Q:** *Why do you need tombstones?* If we emptied the slot instead, lookups for keys that probed past it
  would stop early and wrongly report "not found".

## AVL tree (`engine/trees.py`)
* **Pitch:** the catalog ships *sorted by state*. A plain BST built in that order reaches height 2,657 and
  takes 9 s to build. The AVL has height 17 and builds in 0.7 s.
* **How:** every node stores its height; balance = h(left) − h(right) ∈ {−1, 0, 1}. There are four cases:
  LL → rotate right, RR → rotate left, LR → left-rotate the child then rotate right, RL → the mirror of LR.
  Insert walks down recording the path on our `Stack`, then rebalances on the way up and stops early once
  a height stops changing.
* **Range query:** an in-order walk with pruning (go left only if lo < key, go right only if key < hi):
  O(log n + k).
* **Q:** *Why not use the hash table for ranges?* Hashing destroys order, so a range query would have to
  scan every bucket.

## Trie and fuzzy search (`engine/trie.py`)
* **Pitch:** autocomplete takes microseconds because the work depends on the prefix length and the number
  of results, not on n.
* **How:** each node keeps its first child and its next sibling, with siblings in alphabetical order, so a
  DFS returns words alphabetically. Names are normalized (lowercase, accents removed).
* **Fuzzy:** we compute one Levenshtein DP row per trie node, and every word under that node shares it.
  If the smallest value in the row is already above the max distance, no longer word can get back under
  it, so the whole subtree is pruned.
* **Q:** *Why not 27 child pointers per node?* Names contain spaces, digits, parentheses and so on. With
  617k nodes, a fixed array would waste most of its slots.

## Sorting and Top-K (`engine/sorting.py`, `engine/heap.py`)
* Insertion sort is O(n²) and stable; on 10k rows it takes about 4 s, versus about 0.05 s for merge sort.
  Merge sort is O(n log n), stable, and has a cutoff to insertion sort for runs of 16 or fewer plus a
  "skip if already ordered" check. Heap sort is O(n log n), in place, and not stable.
* Multi-key sorting: `multi_key("municipality", "settlement")` builds a normalized tuple, so ties on the
  first field are broken by the second. Each key is computed once per element (Schwartzian transform).
* Top-K: a min-heap of size k whose root is the weakest of the current top k. That is O(n log k) time and
  O(k) memory, compared with O(n log n) to sort everything.
* **Q:** *Why is heap sort unstable?* Swapping the root with the last element moves equal keys past each other.

## Graph (`engine/graph.py`)
* **Nodes:** 2,457 municipalities, keyed by state|municipality because names like Benito Juárez repeat across states.
* **Edges:** two municipalities are linked if they share a 3-digit postal district, which means the same
  delivery area (9,801 edges). Trunk edges link district hubs inside a state and state hubs across real
  land borders (572 edges), which makes the graph connected.
* **Weight:** 1 + |median CP(a) − median CP(b)|, a "postal distance". It is non-negative, so Dijkstra is valid.
* BFS uses our `Queue` (N hops). Dijkstra uses our `BinaryHeap` with lazy deletion.
  Cost is O((V+E) log V).
* **Q:** *Limitation?* Postal distance is not kilometers. With coordinates we would use haversine weights.

## History, batch and LRU (`engine/history.py`, `engine/lru.py`)
* Undo/redo uses two stacks. Running a new query clears the redo stack. Failed queries are not recorded.
* The batch is a FIFO queue. One failing query does not stop the rest.
* The LRU cache is our hash table (key → list node) plus a doubly linked list (most recent at the front),
  so get and put are O(1). On a Zipf workload a 1,024-entry cache reaches the hit rate in `results/`.
