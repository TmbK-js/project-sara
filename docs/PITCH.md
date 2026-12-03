# Pitch plan: 5 min pitch + 3 min demo + 4 min Q&A

The slides are in `docs/pitch.pptx` (8 slides; speaker notes are on each slide).
Rebuild them after a new benchmark with `python scripts/make_pitch.py`.
Speakers are numbered 1–4; change the split to match your team size. **Everyone speaks.**

| # | Slide | Speaker | Time | Key line |
|---|---|---|---|---|
| 1 | Hook | 1 | 0:30 | "Today the system reads 144,581 rows to answer one postal code. Ours reads one slot." |
| 2 | Problem | 1 | 0:40 | 6 ms per lookup, 185 ms per keystroke, 1 s per typo search, plus dirty data |
| 3 | One question, one structure | 2 | 0:50 | Table of 7 query types and their structures and costs |
| 4 | Benchmark | 2 | 0:50 | "Orange climbs, blue stays flat: 3,797× faster on exact lookup" |
| 5 | AVL booster | 3 | 0:40 | "The catalog arrives sorted. A plain BST reaches height 2,657; our AVL stays at 17." |
| 6 | Fuzzy, LRU, disk | 3 | 0:40 | 90% cache hit rate; 'meridda' finds Mérida; 107 KiB RAM on disk |
| 7 | Graph and demo | 4 | 0:30 + demo | Postal-district edges; Mérida → Cancún |
| 8 | Limits and next steps | all | 0:20 | One sentence each |

## Live demo script (3 min): `python cli.py`
Load the engine **before** the pitch starts (it takes about 8 s), then:
1. `cp 97000`: Mérida centro, about 2 µs.
2. `brute cp 97000`: the same answer with the speed-up printed (×3,000+). **This is the money shot.**
3. `auto san jo`: autocomplete in microseconds.
4. `fuzzy meridda 2`: the typo still finds Mérida.
5. `range 97000 97299`: the AVL range query.
6. `top 5`: the heap Top-K.
7. `reach Mérida, Yucatán 1`, then `path Mérida, Yucatán -> Benito Juárez, Quintana Roo`.
8. `undo`, `redo`, `cp 97000` again, then `cache`: the hit rate goes up.
9. (optional) `queue cp 01000`, `queue auto progreso`, `run`.

Fallback if the laptop fails: open `results/*.png` and `results/benchmark.md`.

## Q&A: likely questions
* **"Why not just use a dict?"** The course forbids it inside our structures, and building it ourselves is
  how we can explain *why* it is O(1): load factor, probe sequence, tombstones. We still measured `dict`
  honestly as a baseline. It is about 20× faster than ours because it is written in C, not because the
  algorithm is better.
* **"Why is range only 40×?"** Output sensitivity: we return about 700 rows, and copying them is the k
  in O(log n + k). The search part alone is O(log n), about 17 steps.
* **"What does an edge mean?"** Two municipalities share a 3-digit postal district, which means the same
  delivery area. Trunk edges connect hubs.
* **"What is your weakest point?"** Trie memory (52 MiB). The fix is a radix trie.
* **"What if the file were 10× bigger?"** Queries stay almost flat; build time and memory grow linearly.
  Beyond RAM we have the disk index. See `SURPRISE_ROUND.md`.
* **"Where did you use AI?"** See `AI_LOG.md`. Each member can defend their module (`DEFENSE.md`).
