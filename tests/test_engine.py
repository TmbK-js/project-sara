import os
import tempfile
import unittest

from engine.dataset import load_records
from engine.engine import SearchEngine, BruteForce
from engine.graph import build_municipality_graph
from engine.history import Query, QueryHistory, BatchQueue
from engine.lru import LRUCache
from engine import disk_index
from engine.text import normalize
from tests.helpers import SAMPLE, DIRTY, sample_records, random_records


class TestLoader(unittest.TestCase):
    def test_sample_csv(self):
        recs, rep = load_records(SAMPLE)
        self.assertEqual(rep.rows_read, 16)
        self.assertEqual(rep.duplicates, 1)
        self.assertEqual(len(recs), 15)
        self.assertEqual(rep.padded_cp, 3)            # CDMX codes '6000' -> '06000'
        self.assertIn("06000", [r.cp for r in recs])

    def test_dirty_official_format(self):
        recs, rep = load_records(DIRTY)
        cps = [r.cp for r in recs]
        self.assertEqual(cps, ["97000", "97000", "01000", "97119"])
        self.assertEqual(recs[1].settlement, "La Quinta")   # whitespace collapsed
        self.assertEqual(recs[2].municipality, "Álvaro Obregón")  # latin-1 decoded
        self.assertEqual(rep.bad_cp, 2)                # 'ABCDE' and '123456'
        self.assertEqual(rep.duplicates, 1)
        self.assertEqual(rep.missing_fields, 1)
        self.assertEqual(rep.malformed, 1)

    def test_no_dedupe(self):
        recs, rep = load_records(SAMPLE, dedupe=False)
        self.assertEqual(len(recs), 16)


class TestEngineVsBrute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recs = random_records(4000, seed=21)
        cls.eng = SearchEngine(cls.recs, build_graph=False)
        cls.brute = BruteForce(cls.recs)

    def test_lookup(self):
        for r in list(self.recs)[:200:7]:
            self.assertEqual(sorted(x.row_id for x in self.eng.lookup(r.cp)),
                             sorted(x.row_id for x in self.brute.lookup(r.cp)))
        self.assertEqual(len(self.eng.lookup("00000")), 0)

    def test_range(self):
        for lo, hi in [(1000, 99999), (20000, 30000), (97000, 97299), (50000, 49000)]:
            a = sorted(x.row_id for x in self.eng.range(lo, hi))
            b = sorted(x.row_id for x in self.brute.range(min(lo, hi), max(lo, hi)))
            self.assertEqual(a, b)

    def test_autocomplete(self):
        for p in ["san", "lomas v", "x"]:
            a = [normalize(d) for d, _ in self.eng.autocomplete(p, 10)]
            self.assertEqual(a, self.brute.autocomplete(p, 10).to_list())

    def test_top_municipalities(self):
        a = [e[1] for e in self.eng.top_municipalities(3)]
        b = [kv[1] for kv in self.brute.top_municipalities(3)]
        self.assertEqual(a, b)

    def test_sort_records(self):
        out = self.eng.sort_records("heap", ("state", "municipality", "settlement"),
                                    records=self.recs.slice(0, 300))
        keys = [(normalize(r.state), normalize(r.municipality), normalize(r.settlement)) for r in out]
        self.assertEqual(keys, sorted(keys))


class TestGraph(unittest.TestCase):
    def setUp(self):
        self.recs = sample_records()
        self.g = build_municipality_graph(self.recs)
        self.eng = SearchEngine(self.recs)

    def test_nodes_and_district_edges(self):
        self.assertEqual(len(self.g), 7)
        merida = self.g.resolve("Mérida, Yucatán")[0]
        kanasin = self.g.resolve("kanasin")[0]
        neigh = [v for v, _ in self.g.neighbors(kanasin)]
        self.assertIn(merida, neigh)       # linked by the regional trunk (970/971/972 -> 973)
        # Yucatán + Quintana Roo are connected by a border trunk edge; CDMX borders
        # neither of them, so this tiny sample has exactly two components.
        self.assertEqual(self.g.components(), 2)

    def test_bfs_hops(self):
        res = dict(self.eng.reachable("Mérida, Yucatán", 0).to_list())
        self.assertEqual(res, {"Mérida, Yucatán": 0})
        res1 = dict(self.eng.reachable("Mérida, Yucatán", 1).to_list())
        self.assertTrue(all(d <= 1 for d in res1.values()))
        resall = self.eng.reachable("Mérida, Yucatán", 99)
        self.assertEqual(len(resall), 5)    # 3 Yucatán + 2 Quintana Roo, not CDMX

    def test_dijkstra_matches_bruteforce_relaxation(self):
        g = self.g
        src = g.resolve("Mérida, Yucatán")[0]
        dist, _ = g.dijkstra(src)
        # Bellman-Ford as an oracle
        INF = float("inf")
        bf = [INF] * len(g)
        bf[src] = 0
        for _ in range(len(g)):
            for u in range(len(g)):
                for v, w in g.neighbors(u):
                    if bf[u] + w < bf[v]:
                        bf[v] = bf[u] + w
        for v in range(len(g)):
            self.assertEqual(dist.get(v, INF), bf[v])

    def test_route_and_ambiguity(self):
        cost, path = self.eng.route("Mérida, Yucatán", "Benito Juárez, Quintana Roo")
        self.assertEqual(path[0], "Mérida, Yucatán")
        self.assertEqual(path[-1], "Benito Juárez, Quintana Roo")
        self.assertGreater(cost, 0)
        with self.assertRaises(KeyError):
            self.eng.route("Atlantis", "Mérida")


class TestHistoryAndBatch(unittest.TestCase):
    def test_undo_redo(self):
        h = QueryHistory()
        a, b, c = Query("cp", "1"), Query("cp", "2"), Query("cp", "3")
        h.record(a); h.record(b)
        self.assertIs(h.undo(), a)
        self.assertIs(h.redo(), b)
        h.undo()
        h.record(c)                     # new branch clears redo
        self.assertFalse(h.can_redo())
        self.assertIs(h.undo(), a)
        self.assertIsNone(h.undo())
        with self.assertRaises(IndexError):
            h.undo()

    def test_parse(self):
        self.assertEqual(Query.parse("range 97000 97299").args, (97000, 97299))
        self.assertEqual(Query.parse("fuzzy meridda 2").args, ("meridda", 2))
        self.assertEqual(Query.parse("path Mérida, Yucatán -> Progreso").args,
                         ("Mérida, Yucatán", "Progreso"))
        self.assertEqual(Query.parse("reach Mérida, Yucatán 2").args, ("Mérida, Yucatán", 2))
        with self.assertRaises(ValueError):
            Query.parse("explode now")

    def test_batch_fifo_and_errors(self):
        eng = SearchEngine(sample_records())
        b = BatchQueue()
        for line in ["cp 97000", "range 77000 77999", "reach Atlantis 1", "auto can"]:
            b.submit(Query.parse(line))
        out = b.run_all(eng.execute)
        self.assertEqual([q.kind for q, _ in out], ["cp", "range", "reach", "auto"])
        self.assertEqual(len(out[0][1]), 2)
        self.assertIsInstance(out[2][1], KeyError)
        self.assertEqual(len(b), 0)

    def test_engine_undo_skips_failed(self):
        eng = SearchEngine(sample_records())
        eng.execute(Query("cp", "97000"))
        with self.assertRaises(KeyError):
            eng.execute(Query("reach", "Atlantis", 1))
        self.assertEqual(eng.history.current().args, ("97000",))


class TestLRU(unittest.TestCase):
    def test_eviction_order(self):
        c = LRUCache(2)
        c.put("a", 1); c.put("b", 2)
        c.get("a")                      # a is now most recent
        c.put("c", 3)                   # evicts b
        self.assertNotIn("b", c)
        self.assertEqual(list(c.keys_mru()), ["c", "a"])
        self.assertEqual(c.evictions, 1)

    def test_hit_rate(self):
        c = LRUCache(10)
        for i in range(100):
            c.get_or_compute(i % 5, lambda: i)
        self.assertEqual(c.misses, 5)
        self.assertAlmostEqual(c.hit_rate, 0.95)

    def test_engine_cache_hits(self):
        eng = SearchEngine(sample_records(), cache_size=4)
        for _ in range(3):
            eng.execute(Query("cp", "97000"))
        self.assertEqual(eng.cache.hits, 2)


class TestDiskIndex(unittest.TestCase):
    def test_lookup_and_range_on_disk(self):
        recs = random_records(3000, seed=33)
        brute = BruteForce(recs)
        with tempfile.TemporaryDirectory() as d:
            base = os.path.join(d, "cat")
            disk_index.build(recs, base)
            with disk_index.DiskIndex(base) as di:
                for r in list(recs)[:100:9]:
                    got = sorted(x.settlement for x in di.lookup(r.cp))
                    want = sorted(x.settlement for x in brute.lookup(r.cp))
                    self.assertEqual(got, want)
                self.assertEqual(len(di.lookup("00001")), 0)
                self.assertEqual(len(di.range(20000, 30000)), len(brute.range(20000, 30000)))
                self.assertEqual(len(di.range(99999, 99999)), len(brute.lookup("99999")))


if __name__ == "__main__":
    unittest.main()
