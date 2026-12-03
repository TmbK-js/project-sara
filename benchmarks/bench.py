"""Benchmark suite – brute force vs. our indexes on n = 1k / 10k / 50k / full.

    python benchmarks/bench.py            # full run (~4-6 min), writes results/
    python benchmarks/bench.py --quick    # small smoke run

Outputs: results/benchmark.json, results/benchmark.md, results/*.png (if
matplotlib is installed).  Every timing is the mean over many queries
(time.perf_counter); memory is the tracemalloc peak while building an index.
Python's dict / bisect / sorted() appear ONLY as an external baseline.
"""
import argparse
import bisect
import json
import os
import random
import sys
import time
import tracemalloc

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from engine.config import default_dataset, ROOT                     # noqa: E402
from engine.dataset import load_records                             # noqa: E402
from engine.dynamic_array import DynamicArray                       # noqa: E402
from engine.engine import SearchEngine, BruteForce                  # noqa: E402
from engine.hash_table import HashTable                             # noqa: E402
from engine.trees import BST, AVLTree                               # noqa: E402
from engine.trie import Trie                                        # noqa: E402
from engine.heap import top_k                                       # noqa: E402
from engine.sorting import insertion_sort, merge_sort, heap_sort, multi_key   # noqa: E402
from engine.graph import build_municipality_graph                   # noqa: E402
from engine.lru import LRUCache                                     # noqa: E402
from engine.history import Query                                    # noqa: E402
from engine import disk_index                                       # noqa: E402

OUT = os.path.join(ROOT, "results")


def timeit(fn, args_list, repeat=1):
    """Mean seconds per call over args_list."""
    t = time.perf_counter()
    for _ in range(repeat):
        for a in args_list:
            fn(*a)
    return (time.perf_counter() - t) / (len(args_list) * repeat)


def mem_peak(build):
    tracemalloc.start()
    tracemalloc.reset_peak()
    obj = build()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return obj, peak


def subset(records, n, seed=2026):
    if n >= len(records):
        return records
    idx = random.Random(seed).sample(range(len(records)), n)
    out = DynamicArray(n)
    for i in sorted(idx):              # keep original file order
        out.append(records[i])
    return out


def typo(word, rnd):
    if len(word) < 4:
        return word + "x"
    i = rnd.randrange(1, len(word) - 1)
    op = rnd.choice("sdi")
    if op == "s":
        return word[:i] + rnd.choice("aeiourstln") + word[i + 1:]
    if op == "d":
        return word[:i] + word[i + 1:]
    return word[:i] + rnd.choice("aeiou") + word[i:]


def bench_size(records, n, quick):
    rnd = random.Random(n)
    recs = subset(records, n)
    res = {"n": len(recs)}
    print(f"\n=== n = {len(recs):,} ===")

    # ---------------- build time + memory ---------------------------------
    eng = SearchEngine(recs, cache_size=0)
    res["build_s"] = dict(eng.build_times)
    shuffled = recs.to_list()
    rnd.shuffle(shuffled)
    t = time.perf_counter()
    bst = BST()
    for r in shuffled:
        bst.insert(r.cp_int, r)
    res["build_s"]["bst_shuffled"] = time.perf_counter() - t

    mem = {}
    for name, build in [
        ("hash", lambda: _build_hash(recs)),
        ("avl", lambda: _build_tree(AVLTree, recs)),
        ("trie", lambda: _build_trie(recs)),
        ("graph", lambda: build_municipality_graph(recs)),
    ]:
        _, peak = mem_peak(build)
        mem[name] = peak
    res["memory_bytes"] = mem
    res["structure"] = {
        "distinct_cps": len(eng.by_cp), "hash": eng.by_cp.stats(),
        "avl_height": eng.tree.height(), "avl_rotations": eng.tree.rotations,
        "bst_shuffled_height": bst.height(),
        "trie_words": eng.trie.words, "trie_nodes": eng.trie.nodes,
        "graph_nodes": len(eng.graph), "graph_edges": eng.graph.edges,
    }
    print("  build:", {k: round(v, 3) for k, v in res["build_s"].items()})

    brute = BruteForce(recs)
    q = {}

    # ---------------- exact lookup -------------------------------------------
    present = [(recs[rnd.randrange(len(recs))].cp,) for _ in range(150 if not quick else 30)]
    absent = [(f"{rnd.randint(1000, 99999):05d}",) for _ in range(50 if not quick else 10)]
    queries = present + absent
    py = {}
    for r in recs:
        py.setdefault(r.cp, []).append(r)
    q["exact"] = {
        "brute": timeit(brute.lookup, queries[: 60 if n > 20000 else len(queries)]),
        "index": timeit(eng.lookup, queries, repeat=20),
        "stdlib_dict": timeit(py.get, queries, repeat=20),
    }

    # ---------------- range ------------------------------------------------
    centers = [recs[rnd.randrange(len(recs))].cp_int for _ in range(60 if not quick else 10)]
    ranges = [(c - c % 1000, c - c % 1000 + 299) for c in centers]   # e.g. 97000-97299
    keys_sorted = sorted(r.cp_int for r in recs)
    q["range"] = {
        "brute": timeit(brute.range, ranges[:30]),
        "index": timeit(eng.range, ranges, repeat=3),
        "bst_shuffled": timeit(bst.range_query, ranges, repeat=3),
        "stdlib_bisect": timeit(lambda lo, hi: (bisect.bisect_left(keys_sorted, lo),
                                                bisect.bisect_right(keys_sorted, hi)), ranges, repeat=20),
    }
    q["range"]["avg_results"] = sum(len(eng.range(*r)) for r in ranges) / len(ranges)

    # ---------------- autocomplete ------------------------------------------
    from engine.text import normalize
    prefixes = []
    for _ in range(40 if not quick else 8):
        name = normalize(recs[rnd.randrange(len(recs))].settlement)
        prefixes.append((name[: rnd.randint(2, 5)], 10))
    q["autocomplete"] = {
        "brute": timeit(brute.autocomplete, prefixes[: 10 if n > 20000 else len(prefixes)]),
        "index": timeit(eng.autocomplete, prefixes, repeat=3),
    }

    # ---------------- fuzzy ---------------------------------------------------
    terms = []
    for _ in range(10 if not quick else 3):
        name = normalize(recs[rnd.randrange(len(recs))].settlement)
        terms.append((typo(name[:14], rnd), 2, 20))
    q["fuzzy_d2"] = {
        "brute": timeit(brute.fuzzy, terms[:5]),
        "index": timeit(eng.fuzzy, terms),
    }

    # ---------------- top-K -------------------------------------------------
    def topk_heap():
        return top_k(eng.by_cp.items(), 10, score=lambda kv: len(kv[1]))

    def topk_sort():
        arr = DynamicArray.from_iterable(eng.by_cp.items())
        merge_sort(arr, key=lambda kv: -len(kv[1]))
        return arr.slice(0, 10)

    q["topk_cp"] = {
        "brute": timeit(brute.top_municipalities, [(10,)] * 2),   # recount from rows + full sort
        "sort_then_slice": timeit(topk_sort, [()] * 3),
        "index": timeit(topk_heap, [()] * 3),
    }
    res["queries_s"] = q
    for k, v in q.items():
        sp = v["brute"] / v["index"] if v["index"] else float("inf")
        print(f"  {k:13s} brute {v['brute'] * 1e3:9.3f} ms   index {v['index'] * 1e3:8.4f} ms   x{sp:,.0f}")

    # ---------------- sorting (multi-key: municipality, settlement) ----------
    key = multi_key("municipality", "settlement")
    srt = {}
    for name, fn in (("merge", merge_sort), ("heap", heap_sort)):
        arr = recs.copy()
        t = time.perf_counter()
        fn(arr, key=key)
        srt[name] = time.perf_counter() - t
    if n <= 10000:
        arr = recs.copy()
        t = time.perf_counter()
        insertion_sort(arr, key=key)
        srt["insertion"] = time.perf_counter() - t
    py_list = recs.to_list()
    t = time.perf_counter()
    sorted(py_list, key=key)
    srt["stdlib_sorted"] = time.perf_counter() - t
    res["sort_s"] = srt
    print("  sort:", {k: round(v, 3) for k, v in srt.items()})
    return res


def _build_hash(recs):
    h = HashTable()
    for r in recs:
        b = h.get(r.cp)
        if b is None:
            b = DynamicArray(2)
            h.put(r.cp, b)
        b.append(r)
    return h


def _build_tree(cls, recs):
    t = cls()
    for r in recs:
        t.insert(r.cp_int, r)
    return t


def _build_trie(recs):
    t = Trie()
    for r in recs:
        t.insert(r.settlement, r)
    return t


def bench_bst_vs_avl(records, quick):
    """Booster: plain BST vs AVL on SORTED input (and on the raw file order)."""
    print("\n=== BST vs AVL on sorted input ===")
    out = []
    sizes = [500, 1000, 2000, 4000, 8000] if not quick else [500, 1000]
    for n in sizes:
        row = {"n": n}
        for cls in (BST, AVLTree):
            t = time.perf_counter()
            tree = cls()
            for k in range(n):
                tree.insert(k, k)
            row[cls.__name__ + "_build_s"] = time.perf_counter() - t
            row[cls.__name__ + "_height"] = tree.height()
            qs = [(k, k) for k in range(0, n, max(1, n // 200))]
            row[cls.__name__ + "_lookup_s"] = timeit(tree.range_query, qs)
        out.append(row)
        print(f"  n={n:5d}  BST h={row['BST_height']:5d} build {row['BST_build_s']:.3f}s  |  "
              f"AVL h={row['AVLTree_height']:3d} build {row['AVLTree_build_s']:.3f}s")
    file_order = {}
    if not quick:
        for cls in (BST, AVLTree):
            t = time.perf_counter()
            tree = _build_tree(cls, records)
            file_order[cls.__name__] = {"build_s": time.perf_counter() - t, "height": tree.height()}
        print("  full catalog in file order:", file_order)
    return {"sorted": out, "file_order": file_order}


def zipf_workload(pool, count, s=1.1, seed=7):
    rnd = random.Random(seed)
    weights = [1 / (i + 1) ** s for i in range(len(pool))]
    return rnd.choices(pool, weights=weights, k=count)


def bench_lru(records, quick):
    """Booster: LRU cache hit rate under a realistic (Zipf) query mix."""
    print("\n=== LRU cache ===")
    rnd = random.Random(5)
    eng = SearchEngine(records, cache_size=0, build_graph=False)
    from engine.text import normalize
    pool = []
    for _ in range(3000):
        r = records[rnd.randrange(len(records))]
        kind = rnd.random()
        if kind < 0.5:
            pool.append(Query("cp", r.cp))
        elif kind < 0.75:
            base = r.cp_int - r.cp_int % 100
            pool.append(Query("range", base, base + 99))
        elif kind < 0.95:
            pool.append(Query("auto", normalize(r.settlement)[:3], 10))
        else:
            pool.append(Query("fuzzy", typo(normalize(r.settlement)[:10], rnd), 1))
    rnd.shuffle(pool)
    work = zipf_workload(pool, 3000 if quick else 20000)
    t = time.perf_counter()
    for qq in work:
        eng._dispatch(qq)
    no_cache = time.perf_counter() - t
    rows = []
    for cap in (16, 64, 256, 1024, 4096):
        eng.cache = LRUCache(cap)
        t = time.perf_counter()
        for qq in work:
            eng.execute(qq, record=False)
        dt = time.perf_counter() - t
        rows.append({"capacity": cap, "hit_rate": eng.cache.hit_rate,
                     "total_s": dt, "no_cache_s": no_cache})
        print(f"  cap={cap:5d} hit-rate {eng.cache.hit_rate:6.1%}  time {dt:.2f}s (no cache {no_cache:.2f}s)")
    return {"queries": len(work), "distinct": len(pool), "rows": rows}


def bench_disk(records, quick):
    print("\n=== Disk index ===")
    base = os.path.join(OUT, "catalog_disk")
    t = time.perf_counter()
    disk_index.build(records, base)
    build = time.perf_counter() - t
    rnd = random.Random(9)
    qs = [(records[rnd.randrange(len(records))].cp,) for _ in range(200)]
    eng_lookup = SearchEngine(records, cache_size=0, build_graph=False).lookup
    with disk_index.DiskIndex(base) as di:
        tracemalloc.start()
        d = timeit(di.lookup, qs)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        reads = di.reads / len(qs)
    m = timeit(eng_lookup, qs, repeat=10)
    sizes = {"dat_bytes": os.path.getsize(base + ".dat"), "idx_bytes": os.path.getsize(base + ".idx")}
    print(f"  disk lookup {d * 1e3:.3f} ms ({reads:.1f} idx reads)  vs RAM hash {m * 1e3:.4f} ms; "
          f"peak RAM during queries {peak / 1024:.0f} KiB")
    return {"build_s": build, "disk_lookup_s": d, "ram_lookup_s": m,
            "idx_reads_per_query": reads, "query_peak_bytes": peak, **sizes}


def write_markdown(data, path):
    L = ["# Benchmark results", "",
         f"Dataset: `{data['dataset']}` – {data['rows']:,} clean rows. "
         f"Python {data['python']}. Times are means per query.", ""]
    L += ["## Brute force vs index (ms per query)", "",
          "| n | query | brute force | our index | speed-up | stdlib baseline |",
          "|---|---|---:|---:|---:|---:|"]
    for s in data["sizes"]:
        for qn, v in s["queries_s"].items():
            base = v.get("stdlib_dict", v.get("stdlib_bisect"))
            base = f"{base * 1e6:.2f} µs" if base is not None else "–"
            L.append(f"| {s['n']:,} | {qn} | {v['brute'] * 1e3:.3f} | {v['index'] * 1e3:.4f} | "
                     f"{v['brute'] / v['index']:,.0f}x | {base} |")
    L += ["", "## Index build time (s) and memory (MiB, tracemalloc peak)", "",
          "| n | hash | AVL | trie | graph | mem hash | mem AVL | mem trie | mem graph |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s in data["sizes"]:
        b, m = s["build_s"], s["memory_bytes"]
        L.append(f"| {s['n']:,} | {b['hash']:.3f} | {b['avl']:.3f} | {b['trie']:.3f} | {b['graph']:.3f} | "
                 + " | ".join(f"{m[k] / 2 ** 20:.1f}" for k in ("hash", "avl", "trie", "graph")) + " |")
    L += ["", "## Sorting by (municipality, settlement) – seconds", "",
          "| n | insertion | merge | heap | Python sorted() |", "|---|---:|---:|---:|---:|"]
    for s in data["sizes"]:
        st = s["sort_s"]
        ins = f"{st['insertion']:.3f}" if "insertion" in st else "skipped (O(n²))"
        L.append(f"| {s['n']:,} | {ins} | {st['merge']:.3f} | {st['heap']:.3f} | {st['stdlib_sorted']:.3f} |")
    L += ["", "## Structure statistics", "", "| n | distinct CPs | hash load | avg probes | AVL height | "
          "BST height (shuffled) | trie nodes | graph nodes/edges |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for s in data["sizes"]:
        st = s["structure"]
        L.append(f"| {s['n']:,} | {st['distinct_cps']:,} | {st['hash']['load_factor']} | "
                 f"{st['hash']['avg_probes']} | {st['avl_height']} | {st['bst_shuffled_height']} | "
                 f"{st['trie_nodes']:,} | {st['graph_nodes']:,}/{st['graph_edges']:,} |")
    bv = data["bst_vs_avl"]
    L += ["", "## Booster: plain BST vs AVL on sorted input", "",
          "| n | BST height | BST build (s) | AVL height | AVL build (s) | BST lookup (µs) | AVL lookup (µs) |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for r in bv["sorted"]:
        L.append(f"| {r['n']:,} | {r['BST_height']:,} | {r['BST_build_s']:.3f} | {r['AVLTree_height']} | "
                 f"{r['AVLTree_build_s']:.3f} | {r['BST_lookup_s'] * 1e6:.1f} | {r['AVLTree_lookup_s'] * 1e6:.1f} |")
    if bv["file_order"]:
        fo = bv["file_order"]
        L += ["", f"Full catalog inserted in its original file order: plain BST height "
              f"**{fo['BST']['height']:,}** ({fo['BST']['build_s']:.2f}s) vs AVL height "
              f"**{fo['AVLTree']['height']}** ({fo['AVLTree']['build_s']:.2f}s)."]
    lru = data["lru"]
    L += ["", f"## Booster: LRU cache ({lru['queries']:,} Zipf-distributed queries over "
          f"{lru['distinct']:,} distinct ones)", "", "| capacity | hit rate | time (s) | no cache (s) |",
          "|---:|---:|---:|---:|"]
    for r in lru["rows"]:
        L.append(f"| {r['capacity']:,} | {r['hit_rate']:.1%} | {r['total_s']:.2f} | {r['no_cache_s']:.2f} |")
    d = data["disk"]
    L += ["", "## Booster: file-based index", "",
          f"- data file {d['dat_bytes'] / 2 ** 20:.1f} MiB, index file {d['idx_bytes'] / 1024:.0f} KiB",
          f"- lookup on disk {d['disk_lookup_s'] * 1e3:.3f} ms ({d['idx_reads_per_query']:.1f} index reads/query) "
          f"vs in-RAM hash {d['ram_lookup_s'] * 1e3:.4f} ms",
          f"- peak Python memory while answering queries: {d['query_peak_bytes'] / 1024:.0f} KiB"]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def charts(data):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed – skipping charts")
        return
    ns = [s["n"] for s in data["sizes"]]
    blue, orange, grey = "#2a6fdb", "#e8833a", "#8a8f98"
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    fig, axes = plt.subplots(1, 4, figsize=(15, 3.6))
    for ax, (qn, title) in zip(axes, [("exact", "Exact lookup (hash)"), ("range", "Range 300 codes (AVL)"),
                                      ("autocomplete", "Autocomplete (trie)"), ("fuzzy_d2", "Fuzzy d≤2 (trie)")]):
        b = [s["queries_s"][qn]["brute"] * 1e3 for s in data["sizes"]]
        i = [s["queries_s"][qn]["index"] * 1e3 for s in data["sizes"]]
        ax.plot(ns, b, "o-", color=orange, label="brute force")
        ax.plot(ns, i, "o-", color=blue, label="our index")
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_title(title); ax.set_xlabel("rows (n)")
        ax.grid(alpha=.3, which="both")
        ax.annotate(f"{b[-1] / i[-1]:,.0f}× faster", (ns[-1], i[-1]), textcoords="offset points",
                    xytext=(-60, 12), color=blue, fontweight="bold")
    axes[0].set_ylabel("ms per query (log)")
    axes[0].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "queries.png"), dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.8))
    for alg, c, m in [("insertion", orange, "o-"), ("merge", blue, "s-"), ("heap", "#1a9e77", "^-"),
                      ("stdlib_sorted", grey, "x--")]:
        pts = [(s["n"], s["sort_s"][alg]) for s in data["sizes"] if alg in s["sort_s"]]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], m, color=c, label=alg.replace("stdlib_", "Python "))
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("rows (n)"); ax.set_ylabel("seconds (log)")
    ax.set_title("Multi-key sort (municipality, settlement)")
    ax.grid(alpha=.3, which="both"); ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "sorting.png"), dpi=150); plt.close(fig)

    bv = data["bst_vs_avl"]["sorted"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
    x = [r["n"] for r in bv]
    a1.plot(x, [r["BST_height"] for r in bv], "o-", color=orange, label="plain BST")
    a1.plot(x, [r["AVLTree_height"] for r in bv], "o-", color=blue, label="AVL")
    a1.set_title("Tree height on sorted input"); a1.set_xlabel("keys"); a1.legend(frameon=False)
    a1.grid(alpha=.3)
    a2.plot(x, [r["BST_build_s"] for r in bv], "o-", color=orange, label="plain BST")
    a2.plot(x, [r["AVLTree_build_s"] for r in bv], "o-", color=blue, label="AVL")
    a2.set_title("Build time on sorted input (s)"); a2.set_xlabel("keys"); a2.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "bst_vs_avl.png"), dpi=150); plt.close(fig)

    lr = data["lru"]["rows"]
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.bar([str(r["capacity"]) for r in lr], [r["hit_rate"] * 100 for r in lr], color=blue)
    for i, r in enumerate(lr):
        ax.text(i, r["hit_rate"] * 100 + 1, f"{r['hit_rate']:.0%}", ha="center")
    ax.set_ylim(0, 100); ax.set_xlabel("LRU capacity (entries)"); ax.set_ylabel("hit rate %")
    ax.set_title("LRU hit rate – Zipf query workload")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "lru.png"), dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.6))
    for k, c in [("hash", blue), ("avl", "#1a9e77"), ("trie", orange), ("graph", grey)]:
        ax.plot(ns, [s["memory_bytes"][k] / 2 ** 20 for s in data["sizes"]], "o-", color=c, label=k)
    ax.set_xscale("log"); ax.set_xlabel("rows (n)"); ax.set_ylabel("MiB (tracemalloc peak)")
    ax.set_title("Index memory"); ax.legend(frameon=False); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "memory.png"), dpi=150); plt.close(fig)
    print("charts written to", OUT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    path = args.data or default_dataset()
    records, report = load_records(path)
    print(f"loaded {len(records):,} rows ({report})")
    sizes = [1000, 10000] if args.quick else [1000, 10000, 50000, len(records)]
    data = {"dataset": os.path.basename(path), "rows": len(records), "load_report": report.as_dict(),
            "python": sys.version.split()[0], "sizes": []}
    for n in sizes:
        data["sizes"].append(bench_size(records, n, args.quick))
    data["bst_vs_avl"] = bench_bst_vs_avl(records, args.quick)
    data["lru"] = bench_lru(records, args.quick)
    data["disk"] = bench_disk(records, args.quick)
    suffix = "_quick" if args.quick else ""
    with open(os.path.join(OUT, f"benchmark{suffix}.json"), "w") as f:
        json.dump(data, f, indent=2)
    write_markdown(data, os.path.join(OUT, f"benchmark{suffix}.md"))
    if not args.quick:
        charts(data)
    print("\nresults written to", OUT)


if __name__ == "__main__":
    main()
