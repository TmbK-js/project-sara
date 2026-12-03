# Yucatán Data Labs – Postal Code Search Engine

A search and analytics engine for Mexico's postal code catalog (Correos de México / SEPOMEX,
about 145k settlements). Every structure is written from scratch in Python: the hash table, the
AVL tree, the trie, the heap, the graph, the stacks, the queues and the LRU cache. The standard
library (`dict`, `sorted`, `bisect`) shows up only in the benchmark, as a baseline to compare against.

> Brute force scans 144,581 rows for each query. On the full catalog the engine is **3,797×** faster
> for exact lookup, **1,781×** for autocomplete, **72×** for Top-K, **69×** for fuzzy search and **40×**
> for range queries (`results/benchmark.md`).

## Quick start

```bash
python scripts/download_data.py          # fetches the catalog into data/raw/ (already included)
python cli.py                            # interactive shell (type `help`)
python -m pytest -q tests                # or: python -m unittest discover -s tests -t .
python benchmarks/bench.py               # full benchmark: ~5 min, writes results/
```

You need Python 3.9 or later. The engine has no dependencies. `matplotlib` is used only for the charts.

To use the official file, download `CPdescarga.txt` (TXT format) from Correos de México and put it
in `data/raw/`. The loader detects which format it has. The official file is `|` separated, latin-1,
with a disclaimer line; the GitHub mirror is a UTF-8 CSV.

## Demo commands

```text
cp 97000                         exact lookup            → hash table
range 97000 97299                range query             → AVL tree
auto san jose                    autocomplete            → trie
fuzzy meridda 2                  typo-tolerant search    → trie + Levenshtein pruning
top 10                           top-K municipalities    → heap of size K
sort heap municipality settlement   multi-key sort (insertion | merge | heap)
reach Mérida, Yucatán 1          municipalities ≤ N hops → BFS
path Mérida, Yucatán -> Benito Juárez, Quintana Roo   → Dijkstra
undo / redo / history            two stacks
queue cp 01000   …   run         batch queue (FIFO)
brute auto san jose              same query by brute force, with the speed-up shown
stats / cache                    structure stats, LRU hit rate
```

You can also pass commands without opening the shell: `python cli.py -c "cp 97000" -c "top 5"`.

## Project layout

| path | contents |
|---|---|
| `engine/dynamic_array.py` | growable array; the linear storage for all records (Module A) |
| `engine/hash_table.py` | open addressing, **double hashing**, tombstones, FNV-1a (Module A) |
| `engine/trees.py` | plain `BST` and self-balancing `AVLTree`, iterative range query (Module A + booster) |
| `engine/trie.py` | first-child/next-sibling trie: autocomplete and **fuzzy search** (Module A + booster) |
| `engine/sorting.py` | insertion / merge / heap sort, multi-key keys (Module B) |
| `engine/heap.py` | binary heap, Top-K in O(n log k) (Module B) |
| `engine/graph.py` | municipality graph, BFS and Dijkstra (Module C) |
| `engine/linked.py` | doubly linked list, stack, queue (Module D) |
| `engine/history.py` | undo/redo history, batch queue, query parser (Module D) |
| `engine/lru.py` | LRU cache = hash table + doubly linked list (booster) |
| `engine/disk_index.py` | on-disk sorted file + fixed-width index with binary search (booster) |
| `engine/dataset.py` | `Record` and a defensive loader that writes a cleaning report |
| `engine/engine.py` | `SearchEngine` facade and the `BruteForce` baseline |
| `benchmarks/bench.py` | benchmark suite: JSON, Markdown and PNG output in `results/` |
| `scripts/make_mystery.py` | builds dirty, duplicated or 10× larger files to rehearse the Surprise Round |
| `tests/` | 56 unit and integration tests, including randomized comparisons against brute force and the stdlib |
| `docs/` | technical report, pitch script, surprise-round playbook, defense notes, AI log |

## Boosters implemented

1. **AVL tree** with single and double rotations, compared with the plain BST on sorted input.
2. **LRU cache** in front of `SearchEngine.execute`, with a measured hit rate.
3. **Fuzzy search**: Levenshtein distance computed row by row over the trie, so whole subtrees get pruned.
4. **File-based index**: binary search with `seek()` over a fixed-width index file, using O(1) RAM.

## Rules we followed

* No `dict`, `set`, `list.sort`, `sorted`, `heapq`, `bisect` or `collections` inside the engine's
  structures. The one primitive we borrow is `[None] * n`, a fixed block of slots (our "malloc").
  `DynamicArray` builds growth on top of it.
* Python's `hash()` is not used either. `HashTable` has its own FNV-1a and multiplicative hashes.
