"""The engine facade: builds every index once, then answers queries fast.

``SearchEngine``   – indexed answers (hash table, AVL, trie, heap, graph, LRU)
``BruteForce``     – what the startup had: scan every row for every query.
Both expose the same methods so tests and benchmarks can compare them 1:1.
"""
import time

from .dynamic_array import DynamicArray
from .hash_table import HashTable
from .trees import AVLTree, BST
from .trie import Trie
from .heap import top_k
from .sorting import ALGORITHMS, multi_key, merge_sort
from .graph import build_municipality_graph
from .history import Query, QueryHistory, BatchQueue
from .lru import LRUCache
from .text import normalize, edit_distance


class SearchEngine:
    def __init__(self, records, use_avl=True, cache_size=2048, build_graph=True):
        self.records = records
        self.build_times = {}

        t = time.perf_counter()
        self.by_cp = HashTable()
        for r in records:
            bucket = self.by_cp.get(r.cp)
            if bucket is None:
                bucket = DynamicArray(2)
                self.by_cp.put(r.cp, bucket)
            bucket.append(r)
        self.build_times["hash"] = time.perf_counter() - t

        t = time.perf_counter()
        self.tree = AVLTree() if use_avl else BST()
        for r in records:
            self.tree.insert(r.cp_int, r)
        self.build_times["avl" if use_avl else "bst"] = time.perf_counter() - t

        t = time.perf_counter()
        self.trie = Trie()
        for r in records:
            self.trie.insert(r.settlement, r)
        self.build_times["trie"] = time.perf_counter() - t

        t = time.perf_counter()
        self.mun_counts = HashTable()           # mun_key -> [label, settlements, codes set]
        for r in records:
            entry = self.mun_counts.get(r.mun_key)
            if entry is None:
                entry = [f"{r.municipality}, {r.state}", 0]
                self.mun_counts.put(r.mun_key, entry)
            entry[1] += 1
        self.build_times["aggregates"] = time.perf_counter() - t

        self.graph = None
        if build_graph:
            t = time.perf_counter()
            self.graph = build_municipality_graph(records)
            self.build_times["graph"] = time.perf_counter() - t

        self.cache = LRUCache(cache_size) if cache_size else None
        self.history = QueryHistory()
        self.batch = BatchQueue()

    # ------------------------------------------------------------ Module A
    def lookup(self, cp):
        cp = cp.strip()
        if cp.isdigit() and len(cp) < 5:
            cp = cp.zfill(5)
        return self.by_cp.get(cp, DynamicArray())

    def range(self, lo, hi):
        if lo > hi:
            lo, hi = hi, lo
        return self.tree.range_query(lo, hi)

    def autocomplete(self, prefix, limit=10):
        return self.trie.autocomplete(prefix, limit)

    def fuzzy(self, term, max_dist=1, limit=20):
        return self.trie.fuzzy(term, max_dist, limit)

    def municipality(self, name):
        """All settlements of a municipality ('Mérida' or 'Mérida, Yucatán')."""
        if self.graph is None:
            raise RuntimeError("graph disabled")
        out = DynamicArray()
        ids = self.graph.resolve(name)
        keys = HashTable()
        for nid in ids:
            label = self.graph.labels[nid]
            mun, state = label.rsplit(", ", 1)
            keys.put(normalize(state) + "|" + normalize(mun), True)
        for r in self.records:
            if r.mun_key in keys:
                out.append(r)
        return out

    # ------------------------------------------------------------ Module B
    def top_municipalities(self, k=10):
        """Top-K municipalities by number of settlements, using a size-k heap."""
        return top_k(self.mun_counts.values(), k, score=lambda e: e[1])

    def top_postal_codes(self, k=10):
        """Top-K postal codes shared by the most settlements."""
        return top_k(self.by_cp.items(), k, score=lambda kv: len(kv[1]))

    def sort_records(self, algorithm="merge", fields=("municipality", "settlement"), records=None):
        arr = (records if records is not None else self.records).copy()
        ALGORITHMS[algorithm](arr, key=multi_key(*fields))
        return arr

    # ------------------------------------------------------------ Module C
    def _one_node(self, name):
        ids = self.graph.resolve(name)
        if len(ids) == 0:
            raise KeyError(f"unknown municipality {name!r}")
        if len(ids) > 1:
            opts = "; ".join(self.graph.labels[i] for i in ids)
            raise KeyError(f"ambiguous {name!r} – add the state: {opts}")
        return ids[0]

    def reachable(self, name, hops):
        src = self._one_node(name)
        return DynamicArray.from_iterable(
            (self.graph.labels[n], d) for n, d in self.graph.bfs(src, hops))

    def route(self, a, b):
        cost, path = self.graph.shortest_path(self._one_node(a), self._one_node(b))
        return cost, DynamicArray.from_iterable(self.graph.labels[n] for n in path)

    # ------------------------------------------------------------ Module D + LRU
    def execute(self, query, record=True):
        """Run a Query object (used by the CLI, history and batch queue).
        Only successful queries are recorded, so undo never lands on an error."""
        if self.cache is not None and query.kind != "sort":
            result = self.cache.get_or_compute(query.cache_key(), lambda: self._dispatch(query))
        else:
            result = self._dispatch(query)
        if record:
            self.history.record(query)
        return result

    def _dispatch(self, q):
        k, a = q.kind, q.args
        if k == "cp":
            return self.lookup(*a)
        if k == "range":
            return self.range(*a)
        if k == "auto":
            return self.autocomplete(*a)
        if k == "fuzzy":
            return self.fuzzy(*a)
        if k == "top":
            return self.top_municipalities(*a)
        if k == "sort":
            return self.sort_records(a[0], tuple(a[1:]) or ("municipality", "settlement"))
        if k == "reach":
            return self.reachable(*a)
        if k == "path":
            return self.route(*a)
        if k == "mun":
            return self.municipality(*a)
        raise ValueError(f"unknown query {k}")

    def undo(self):
        q = self.history.undo()
        return q, (self.execute(q, record=False) if q is not None else None)

    def redo(self):
        q = self.history.redo()
        return q, self.execute(q, record=False)


class BruteForce:
    """The 'before' system: every query scans all n rows."""

    def __init__(self, records):
        self.records = records

    def lookup(self, cp):
        out = DynamicArray()
        for r in self.records:
            if r.cp == cp:
                out.append(r)
        return out

    def range(self, lo, hi):
        out = DynamicArray()
        for r in self.records:
            if lo <= r.cp_int <= hi:
                out.append(r)
        merge_sort(out, key=lambda r: r.cp_int)   # same order the tree returns
        return out

    def autocomplete(self, prefix, limit=10):
        p = normalize(prefix)
        seen = HashTable()
        names = DynamicArray()
        for r in self.records:
            n = normalize(r.settlement)
            if n.startswith(p) and n not in seen:
                seen.put(n, True)
                names.append(n)
        merge_sort(names)
        return names.slice(0, limit)

    def fuzzy(self, term, max_dist=1, limit=20):
        t = normalize(term)
        seen = HashTable()
        out = DynamicArray()
        for r in self.records:
            n = normalize(r.settlement)
            if n in seen:
                continue
            seen.put(n, True)
            if abs(len(n) - len(t)) > max_dist:
                continue
            d = edit_distance(t, n, max_dist)
            if d <= max_dist:
                out.append((d, n))
        merge_sort(out)
        return out.slice(0, limit)

    def top_municipalities(self, k=10):
        counts = HashTable()
        for r in self.records:
            counts.put(r.mun_key, counts.get(r.mun_key, 0) + 1)
        arr = DynamicArray.from_iterable(counts.items())
        merge_sort(arr, key=lambda kv: -kv[1])    # full sort: O(m log m)
        return arr.slice(0, k)
