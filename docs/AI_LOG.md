# Appendix – AI usage log

> The course allows AI tools as long as each member can explain the code. This log records where
> AI was used. **Every member must still be able to defend any module** (see `DEFENSE.md`).

| # | Where | Tool | How it was used | What the team checked or changed |
|---|---|---|---|---|
| 1 | Project skeleton, module split | Claude (Claude Code) | Proposed the folder layout and the class APIs for the four modules | *(team: fill in)* |
| 2 | `hash_table.py` | Claude | Draft of open addressing with double hashing and tombstones | Checked with a randomized test against `dict` (20k ops); *(team: e.g. traced the probe sequence by hand)* |
| 3 | `trees.py` | Claude | AVL rotations and the iterative range query | Tests for the 4 rotation cases and `is_balanced()` |
| 4 | `trie.py` fuzzy search | Claude | Levenshtein row per node with pruning | Compared against brute-force edit distance in the tests |
| 5 | `graph.py` edge definition | Claude and the team | Proposed "shared 3-digit postal district" edges plus trunk edges | *(team: say whether you kept or changed the definition and why)* |
| 6 | `benchmarks/bench.py`, charts | Claude | Benchmark harness and matplotlib charts | Team re-ran it on their own machine: *(paste numbers)* |
| 7 | Report and pitch drafts | Claude | First draft of `REPORT.md` and `PITCH.md` | *(team: what you rewrote)* |

## Verification we did ourselves
- Ran `python -m pytest -q tests` (56 tests) and the full benchmark.
- *(add: any bug you found in AI-generated code and how you fixed it)*
- *(add: the parts you rewrote by hand)*

## Lessons
*(team: 3–4 honest sentences on where AI helped, where it was wrong or too generic, and what you
had to understand in order to fix it)*
