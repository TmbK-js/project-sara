"""Integration checks on the real catalog (skipped if the file is not downloaded)."""
import unittest

from engine.config import default_dataset
from engine.dataset import load_records
from engine.engine import SearchEngine, BruteForce

try:
    PATH = default_dataset()
except FileNotFoundError:
    PATH = None


@unittest.skipIf(PATH is None, "dataset not downloaded")
class TestRealCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recs, cls.report = load_records(PATH)
        cls.eng = SearchEngine(cls.recs)
        cls.brute = BruteForce(cls.recs)

    def test_size_and_cleaning(self):
        self.assertGreater(len(self.recs), 140000)
        self.assertEqual(self.report.bad_cp, 0)

    def test_merida_centro(self):
        hits = self.eng.lookup("97000")
        self.assertTrue(any(r.municipality == "Mérida" for r in hits))
        self.assertEqual(len(hits), len(self.brute.lookup("97000")))

    def test_cdmx_leading_zero(self):
        self.assertGreater(len(self.eng.lookup("01000")), 0)
        self.assertEqual(len(self.eng.lookup("1000")), len(self.eng.lookup("01000")))

    def test_range_matches_brute(self):
        self.assertEqual(len(self.eng.range(97000, 97299)), len(self.brute.range(97000, 97299)))

    def test_avl_height_logarithmic(self):
        self.assertLessEqual(self.eng.tree.height(), 22)    # 1.44*log2(32k) ~ 21.6

    def test_graph_connected_and_route(self):
        self.assertEqual(self.eng.graph.components(), 1)
        cost, path = self.eng.route("Mérida, Yucatán", "Benito Juárez, Quintana Roo")
        self.assertEqual(path[-1], "Benito Juárez, Quintana Roo")


if __name__ == "__main__":
    unittest.main()
