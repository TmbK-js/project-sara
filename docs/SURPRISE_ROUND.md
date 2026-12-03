# Surprise Round playbook (20 minutes)

Plan: **diagnose for 3 minutes → change for 12 → measure for 3 → explain for 2.** Every scenario
below has a rehearsal file: `python scripts/make_mystery.py <kind>`.

## 0. First 3 minutes, whatever the file is
```bash
head -3 mystery.file ; wc -l mystery.file ; file mystery.file      # format, size, encoding
python cli.py --data mystery.file -c stats -c cache                 # the cleaning report prints on load
```
The `LoadReport` gives `rows_read, loaded, bad_cp, padded_cp, missing_fields, duplicates, malformed`.
Those numbers are the first line of the explanation to the panel.

## 1. Dirty values (`make_mystery.py dirty`)
| symptom | what already handles it | where |
|---|---|---|
| `9700` (leading zero lost in Excel) | zero-padded to 5 digits and counted in `padded_cp` | `dataset.clean_cp` |
| `97000.0` | `.0` suffix removed | `clean_cp` |
| `N/A`, `ABCDE`, `970000`, empty | rejected and counted in `bad_cp`, with examples in `report.examples` | `clean_cp` |
| `"  MÉRIDA   "` | whitespace collapsed; search is case- and accent-insensitive through `normalize` | `dataset.field`, `text.normalize` |
| missing settlement or municipality | row skipped and counted in `missing_fields` | `load_records` |
| short rows | `malformed` | `load_records` |
| latin-1 vs UTF-8 | tries `utf-8-sig`, then falls back to `latin-1` | `_read_text` |

**Why it works:** cleaning happens once, at load time (O(n)). The indexes only ever see clean keys,
so none of the structures had to change.

## 2. Duplicates (`make_mystery.py dupes`)
* Exact duplicates are already dropped during the load. The key is `cp|normalize(settlement)|normalize(municipality)`,
  stored in **our own hash table**, so dedup costs O(1) per row and O(n) overall.
  Because the key is normalized, near-duplicates that differ only in case or accents are dropped too.
* To *keep* duplicates (for example to count them), use `load_records(path, dedupe=False)`. The hash
  buckets and AVL nodes hold a `DynamicArray` of records, so duplicate keys never break them.
* Talking point: without the dedup hash, checking each row against all previous rows would be O(n²),
  about 10¹⁰ comparisons on 145k rows.

## 3. A much larger file (`make_mystery.py large 10` → 1.45M rows)
* Expect the in-memory build to grow about linearly: roughly 10× the time and memory in `results/benchmark.md`.
  The trie uses the most memory (it has the most nodes per row).
* Query times barely move: hash lookups stay O(1), AVL range queries are O(log n + k) with the height going
  from 17 to about 21, and autocomplete is O(prefix + results).
* If RAM runs out, switch to the **disk index**:
  ```python
  from engine import disk_index
  disk_index.build(records, "big")            # sort once, then write .dat + .idx
  with disk_index.DiskIndex("big") as di: di.lookup("97000"); di.range(97000, 97299)
  ```
  RAM stays O(1), and a lookup takes about log₂(#codes) seeks of 19 bytes each.
* Optional: `SearchEngine(records, build_graph=False)` skips the graph when it isn't needed.

## 4. A new query type
The pattern takes about 10 minutes: add a method to `SearchEngine`, a branch in `_dispatch`, and a
branch in `Query.parse`. History, batch and the LRU cache then work for the new query automatically.
| likely request | which structure answers it | cost |
|---|---|---|
| "how many settlements of type X between codes A and B" | AVL `range_query` with a `visit` callback that counts | O(log n + k) |
| "postal codes of a municipality" | add `HashTable mun_key → DynamicArray` at build time | O(1) + k |
| "search by **contained** word, not just prefix" | insert every token of the name into the trie | build is ×tokens, query stays fast |
| "nearest existing postal code to 97xyz" | AVL floor/ceiling (walk down remembering the last left/right turn) | O(log n) |
| "K largest municipalities in state S" | `top_k` over the `mun_counts` values filtered by state | O(m log k) |
| "sort by a new field, descending" | `multi_key(..., reverse_fields=(...))` | O(n log n) |

## 5. What to say (template)
1. **What happened**: "The file had X rows; the loader rejected Y bad codes, padded Z, and dropped W duplicates."
2. **Why our design survived**: cleaning is isolated in the loader, and all indexes store *buckets*, so duplicate keys are fine.
3. **What we changed** and its complexity.
4. **Measured before and after** (one number).
