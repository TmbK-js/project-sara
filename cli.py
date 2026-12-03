"""Interactive demo of the Yucatán Data Labs engine.

    python cli.py                     # interactive shell
    python cli.py --data my_file.txt  # any catalog file (official TXT or CSV)
    python cli.py -c "cp 97000" -c "auto san jose"   # one-shot commands
"""
import argparse
import time

from engine.config import default_dataset
from engine.dataset import load_records
from engine.engine import SearchEngine, BruteForce
from engine.history import Query
from engine.dynamic_array import DynamicArray

HELP = """
Queries (recorded in history, cached by the LRU):
  cp 97000                    exact lookup (hash table)
  range 97000 97299           range query (AVL tree)
  auto san jose               autocomplete by settlement name (trie)
  fuzzy meridda 2             typo-tolerant search, max edit distance 2 (trie + Levenshtein)
  top 10                      top-K municipalities by number of settlements (heap)
  sort heap municipality settlement   sort all rows (insertion|merge|heap) by keys
  mun Mérida, Yucatán         all settlements of a municipality
  reach Mérida, Yucatán 1     municipalities within N hops (BFS)
  path Mérida, Yucatán -> Benito Juárez, Quintana Roo   cheapest route (Dijkstra)
History & batch:
  undo | redo | history
  queue <query>               add a query to the pending batch
  run                         execute the batch (FIFO)
Other:
  brute <cp|range|auto|top> ...   same query by brute force, with timing
  stats | cache | help | quit
"""


def show(result, limit=15):
    if isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], DynamicArray):
        cost, path = result
        if cost is None:
            print("  no route")
        else:
            print(f"  cost = {cost}  ({len(path) - 1} hops)")
            print("  " + "  ->  ".join(path))
        return
    if not isinstance(result, DynamicArray):
        print(" ", result)
        return
    n = len(result)
    for i in range(min(n, limit)):
        item = result[i]
        if isinstance(item, tuple) and len(item) == 3:            # fuzzy
            print(f"  d={item[0]}  {item[1]}  ({len(item[2])} rows)")
        elif isinstance(item, tuple) and len(item) == 2 and isinstance(item[1], DynamicArray):
            recs = item[1]                                          # autocomplete
            where = recs[0].municipality + ", " + recs[0].state
            more = f" +{len(recs) - 1} more" if len(recs) > 1 else ""
            print(f"  {item[0]}  [{recs[0].cp} {where}{more}]")
        elif isinstance(item, list):                                # top-k entry
            print(f"  {item[1]:6d}  {item[0]}")
        else:
            print(" ", item)
    if n > limit:
        print(f"  ... {n - limit} more ({n} total)")
    elif n == 0:
        print("  (no results)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--bst", action="store_true", help="use plain BST instead of AVL")
    ap.add_argument("-c", "--command", action="append", help="run command(s) and exit")
    args = ap.parse_args()

    path = args.data or default_dataset()
    t = time.perf_counter()
    records, report = load_records(path)
    print(f"Loaded {len(records):,} rows from {path} in {time.perf_counter() - t:.2f}s")
    print(f"  cleaning report: {report}")
    t = time.perf_counter()
    eng = SearchEngine(records, use_avl=not args.bst)
    brute = BruteForce(records)
    print(f"Indexes built in {time.perf_counter() - t:.2f}s "
          + ", ".join(f"{k}={v:.2f}s" for k, v in eng.build_times.items()))

    def handle(line):
        line = line.strip()
        if not line:
            return True
        cmd = line.split()[0].lower()
        if cmd in ("quit", "exit", "q"):
            return False
        if cmd == "help":
            print(HELP)
        elif cmd == "stats":
            print("  hash table:", eng.by_cp.stats())
            print(f"  tree: {type(eng.tree).__name__} keys={len(eng.tree)} height={eng.tree.height()}"
                  + (f" rotations={eng.tree.rotations}" if hasattr(eng.tree, 'rotations') else ""))
            print(f"  trie: names={eng.trie.words} nodes={eng.trie.nodes}")
            g = eng.graph
            print(f"  graph: nodes={len(g)} edges={g.edges} (district={g.district_edges}, trunk={g.trunk_edges})")
        elif cmd == "cache":
            c = eng.cache
            print(f"  LRU size={len(c)}/{c.capacity} hits={c.hits} misses={c.misses} "
                  f"hit-rate={c.hit_rate:.1%} evictions={c.evictions}")
        elif cmd == "history":
            print("  undo stack (top first):", list(eng.history.undo_stack))
            print("  redo stack (top first):", list(eng.history.redo_stack))
        elif cmd == "undo":
            q, res = eng.undo()
            print(f"  back to: {q}")
            if q is not None:
                show(res)
        elif cmd == "redo":
            q, res = eng.redo()
            print(f"  redo: {q}")
            show(res)
        elif cmd == "queue":
            q = Query.parse(line.split(maxsplit=1)[1])
            eng.batch.submit(q)
            print(f"  queued {q} (pending: {len(eng.batch)})")
        elif cmd == "run":
            for q, res in eng.batch.run_all(eng.execute):
                size = len(res) if isinstance(res, DynamicArray) else res
                print(f"  {q}: {size if not isinstance(res, Exception) else 'ERROR ' + str(res)}")
        elif cmd == "brute":
            q = Query.parse(line.split(maxsplit=1)[1])
            fn = {"cp": brute.lookup, "range": brute.range, "auto": brute.autocomplete,
                  "top": brute.top_municipalities, "fuzzy": brute.fuzzy}[q.kind]
            t0 = time.perf_counter()
            res = fn(*q.args)
            tb = time.perf_counter() - t0
            t0 = time.perf_counter()
            eng._dispatch(q)
            ti = time.perf_counter() - t0
            show(res, 5)
            print(f"  brute force {tb * 1000:.3f} ms  vs  index {ti * 1000:.3f} ms  "
                  f"-> {tb / ti if ti else float('inf'):.0f}x faster")
        else:
            q = Query.parse(line)
            t0 = time.perf_counter()
            res = eng.execute(q)
            dt = time.perf_counter() - t0
            show(res)
            print(f"  [{dt * 1000:.3f} ms]")
        return True

    def safe(line):
        try:
            return handle(line)
        except (ValueError, KeyError, IndexError) as exc:
            print("  error:", exc)
            return True

    if args.command:
        for c in args.command:
            print(f"> {c}")
            safe(c)
        return
    print("Type 'help' for commands.")
    while True:
        try:
            line = input("yucatan> ")
        except EOFError:
            break
        if not safe(line):
            break


if __name__ == "__main__":
    main()
