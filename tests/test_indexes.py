import random
import unittest

from engine.trees import BST, AVLTree
from engine.trie import Trie
from engine.text import normalize, edit_distance
from tests.helpers import random_records


class TestTrees(unittest.TestCase):
    def _check(self, tree_cls, keys):
        t = tree_cls()
        for k in keys:
            t.insert(k, f"v{k}")
        distinct = sorted(set(keys))
        self.assertEqual(list(t.inorder_keys()), distinct)
        self.assertEqual(len(t), len(distinct))
        for lo, hi in [(0, 10 ** 6), (100, 200), (500, 499), (distinct[0], distinct[0])]:
            got = [v for v in t.range_query(lo, hi)]
            want = [f"v{k}" for k in sorted(keys) if lo <= k <= hi]
            self.assertEqual(sorted(got), sorted(want))
        return t

    def test_bst_random(self):
        rnd = random.Random(1)
        self._check(BST, [rnd.randint(0, 1000) for _ in range(2000)])

    def test_avl_random_and_balanced(self):
        rnd = random.Random(2)
        t = self._check(AVLTree, [rnd.randint(0, 5000) for _ in range(5000)])
        self.assertTrue(t.is_balanced())

    def test_sorted_input_degenerates_bst_not_avl(self):
        keys = list(range(2000))
        bst, avl = BST(), AVLTree()
        for k in keys:
            bst.insert(k, k)
            avl.insert(k, k)
        self.assertEqual(bst.height(), 2000)             # a linked list in disguise
        self.assertLessEqual(avl.height(), 1.45 * 11 + 1)  # AVL bound ~1.44 log2(n)
        self.assertTrue(avl.is_balanced())
        self.assertGreater(avl.rotations, 0)

    def test_all_rotation_cases(self):
        for seq in ([3, 2, 1], [1, 2, 3], [3, 1, 2], [1, 3, 2]):   # LL, RR, LR, RL
            t = AVLTree()
            for k in seq:
                t.insert(k, k)
            self.assertEqual(t.root.key, 2, seq)
            self.assertEqual(t.height(), 2)

    def test_duplicates_grouped_and_get(self):
        t = AVLTree()
        for v in "abc":
            t.insert(97000, v)
        self.assertEqual(t.get(97000).to_list(), ["a", "b", "c"])
        self.assertIsNone(t.get(1))
        self.assertEqual(t.items, 3)
        self.assertEqual(t.min_key(), 97000)


class TestTrie(unittest.TestCase):
    def setUp(self):
        self.recs = random_records(3000, seed=7)
        self.trie = Trie()
        for r in self.recs:
            self.trie.insert(r.settlement, r)
        self.names = sorted({normalize(r.settlement) for r in self.recs})

    def test_autocomplete_matches_brute_force(self):
        for prefix in ["san", "s", "lo", "centro f", "zzz", ""]:
            got = [normalize(d) for d, _ in self.trie.autocomplete(prefix, limit=15)]
            want = [n for n in self.names if n.startswith(prefix)][:15]
            self.assertEqual(got, want, prefix)

    def test_accents_and_case_insensitive(self):
        t = Trie()
        t.insert("Mérida Centro", "r1")
        t.insert("MERIDA centro", "r2")
        self.assertEqual(t.words, 1)
        self.assertEqual(t.find("merida centro").to_list(), ["r1", "r2"])
        self.assertEqual(t.autocomplete("MÉR")[0][0], "Mérida Centro")

    def test_count_prefix(self):
        self.assertEqual(self.trie.count_prefix("san"),
                         sum(1 for n in self.names if n.startswith("san")))

    def test_fuzzy_matches_brute_force(self):
        for term, k in [("sam jose", 1), ("centr", 1), ("lomas vsta", 2), ("florez", 1)]:
            got = {normalize(d) for _, d, _ in self.trie.fuzzy(term, k, limit=10 ** 6)}
            want = {n for n in self.names if edit_distance(normalize(term), n) <= k}
            self.assertEqual(got, want, term)

    def test_edit_distance(self):
        self.assertEqual(edit_distance("kitten", "sitting"), 3)
        self.assertEqual(edit_distance("", "abc"), 3)
        self.assertEqual(edit_distance("merida", "merida"), 0)
        self.assertEqual(edit_distance("abcdef", "zzzzzz", limit=2), 3)


if __name__ == "__main__":
    unittest.main()
