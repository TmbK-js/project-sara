# Benchmark results

Dataset: `sepomex_abril-2016.csv` – 144,581 clean rows. Python 3.13.18. Times are means per query.

## Brute force vs index (ms per query)

| n | query | brute force | our index | speed-up | stdlib baseline |
|---|---|---:|---:|---:|---:|
| 1,000 | exact | 0.036 | 0.0012 | 30x | 0.02 µs |
| 1,000 | range | 0.041 | 0.0057 | 7x | 0.17 µs |
| 1,000 | autocomplete | 1.234 | 0.0384 | 32x | – |
| 1,000 | fuzzy_d2 | 16.287 | 2.2161 | 7x | – |
| 1,000 | topk_cp | 14.824 | 0.4209 | 35x | – |
| 10,000 | exact | 0.999 | 0.0014 | 699x | 0.04 µs |
| 10,000 | range | 0.997 | 0.0267 | 37x | 0.28 µs |
| 10,000 | autocomplete | 15.622 | 0.0570 | 274x | – |
| 10,000 | fuzzy_d2 | 117.439 | 4.0245 | 29x | – |
| 10,000 | topk_cp | 111.625 | 3.8337 | 29x | – |
| 50,000 | exact | 4.198 | 0.0024 | 1,717x | 0.08 µs |
| 50,000 | range | 2.692 | 0.0778 | 35x | 0.35 µs |
| 50,000 | autocomplete | 62.394 | 0.0586 | 1,065x | – |
| 50,000 | fuzzy_d2 | 381.280 | 6.9583 | 55x | – |
| 50,000 | topk_cp | 413.986 | 10.5616 | 39x | – |
| 144,581 | exact | 5.933 | 0.0016 | 3,797x | 0.06 µs |
| 144,581 | range | 7.255 | 0.1834 | 40x | 0.49 µs |
| 144,581 | autocomplete | 185.335 | 0.1041 | 1,781x | – |
| 144,581 | fuzzy_d2 | 1056.657 | 15.3453 | 69x | – |
| 144,581 | topk_cp | 1311.085 | 18.1809 | 72x | – |

## Index build time (s) and memory (MiB, tracemalloc peak)

| n | hash | AVL | trie | graph | mem hash | mem AVL | mem trie | mem graph |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 0.006 | 0.005 | 0.017 | 0.033 | 0.1 | 0.2 | 0.8 | 0.8 |
| 10,000 | 0.049 | 0.055 | 0.131 | 0.158 | 1.1 | 1.4 | 5.6 | 2.4 |
| 50,000 | 0.217 | 0.226 | 0.674 | 0.577 | 4.1 | 4.0 | 21.5 | 4.1 |
| 144,581 | 0.302 | 0.707 | 2.630 | 1.386 | 6.0 | 7.2 | 52.5 | 6.3 |

## Sorting by (municipality, settlement) – seconds

| n | insertion | merge | heap | Python sorted() |
|---|---:|---:|---:|---:|
| 1,000 | 0.027 | 0.004 | 0.005 | 0.003 |
| 10,000 | 3.917 | 0.054 | 0.060 | 0.028 |
| 50,000 | skipped (O(n²)) | 0.252 | 0.307 | 0.117 |
| 144,581 | skipped (O(n²)) | 0.851 | 1.094 | 0.332 |

## Structure statistics

| n | distinct CPs | hash load | avg probes | AVL height | BST height (shuffled) | trie nodes | graph nodes/edges |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 952 | 0.465 | 1.73 | 11 | 19 | 9,434 | 547/632 |
| 10,000 | 7,054 | 0.431 | 1.77 | 15 | 30 | 67,124 | 1,593/3,128 |
| 50,000 | 19,972 | 0.305 | 1.899 | 16 | 34 | 255,387 | 2,184/6,757 |
| 144,581 | 32,467 | 0.495 | 1.798 | 17 | 34 | 616,629 | 2,457/10,373 |

## Booster: plain BST vs AVL on sorted input

| n | BST height | BST build (s) | AVL height | AVL build (s) | BST lookup (µs) | AVL lookup (µs) |
|---|---:|---:|---:|---:|---:|---:|
| 500 | 500 | 0.005 | 9 | 0.002 | 54.3 | 3.1 |
| 1,000 | 1,000 | 0.019 | 10 | 0.004 | 111.6 | 2.9 |
| 2,000 | 2,000 | 0.076 | 11 | 0.012 | 218.3 | 5.4 |
| 4,000 | 4,000 | 0.290 | 12 | 0.016 | 384.8 | 3.7 |
| 8,000 | 8,000 | 1.182 | 13 | 0.051 | 1000.5 | 5.5 |

Full catalog inserted in its original file order: plain BST height **2,657** (8.65s) vs AVL height **17** (0.57s).

## Booster: LRU cache (20,000 Zipf-distributed queries over 3,000 distinct ones)

| capacity | hit rate | time (s) | no cache (s) |
|---:|---:|---:|---:|
| 16 | 35.7% | 2.31 | 3.07 |
| 64 | 57.8% | 1.33 | 3.07 |
| 256 | 76.6% | 0.69 | 3.07 |
| 1,024 | 90.5% | 0.32 | 3.07 |
| 4,096 | 92.2% | 0.28 | 3.07 |

## Booster: file-based index

- data file 9.9 MiB, index file 602 KiB
- lookup on disk 0.306 ms (16.0 index reads/query) vs in-RAM hash 0.0016 ms
- peak Python memory while answering queries: 107 KiB
