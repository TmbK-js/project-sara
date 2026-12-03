import random
import unittest

from engine.dynamic_array import DynamicArray
from engine.sorting import insertion_sort, merge_sort, heap_sort, multi_key, ALGORITHMS
from engine.heap import BinaryHeap, top_k
from tests.helpers import random_records


class TestSorting(unittest.TestCase):
    def test_all_algorithms_against_sorted(self):
        rnd = random.Random(3)
        cases = [[], [1], [2, 1], [5] * 20, list(range(50)), list(range(50, 0, -1)),
                 [rnd.randint(-100, 100) for _ in range(500)]]
        for name, fn in ALGORITHMS.items():
            for data in cases:
                arr = DynamicArray.from_iterable(data)
                fn(arr)
                self.assertEqual(arr.to_list(), sorted(data), name)

    def test_multikey(self):
        recs = random_records(400, seed=5)
        want = sorted(recs.to_list(), key=lambda r: (r.municipality.lower(), r.settlement.lower()))
        for name, fn in ALGORITHMS.items():
            arr = recs.copy()
            fn(arr, key=multi_key("municipality", "settlement"))
            self.assertEqual([(r.municipality, r.settlement.lower()) for r in arr],
                             [(r.municipality, r.settlement.lower()) for r in want], name)

    def test_stability_of_merge_and_insertion(self):
        data = [(k, i) for i, k in enumerate([3, 1, 3, 2, 1, 3, 2])]
        for fn in (merge_sort, insertion_sort):
            arr = DynamicArray.from_iterable(data)
            fn(arr, key=lambda t: t[0])
            self.assertEqual(arr.to_list(), sorted(data, key=lambda t: t[0]))

    def test_descending_numeric_field(self):
        recs = random_records(100, seed=9)
        arr = recs.copy()
        heap_sort(arr, key=multi_key("cp_int", reverse_fields=("cp_int",)))
        cps = [r.cp_int for r in arr]
        self.assertEqual(cps, sorted(cps, reverse=True))

    def test_merge_large(self):
        rnd = random.Random(11)
        data = [rnd.random() for _ in range(20000)]
        arr = DynamicArray.from_iterable(data)
        merge_sort(arr)
        self.assertEqual(arr.to_list(), sorted(data))


class TestHeap(unittest.TestCase):
    def test_heap_order(self):
        rnd = random.Random(4)
        data = [rnd.randint(0, 1000) for _ in range(2000)]
        h = BinaryHeap()
        for x in data:
            h.push(x)
        self.assertEqual([h.pop() for _ in range(len(data))], sorted(data))
        with self.assertRaises(IndexError):
            h.pop()

    def test_max_heap_via_key_and_fifo_ties(self):
        h = BinaryHeap(key=lambda t: -t[0])
        for item in [(1, "a"), (5, "b"), (5, "c"), (3, "d")]:
            h.push(item)
        self.assertEqual([h.pop()[1] for _ in range(4)], ["b", "c", "d", "a"])

    def test_top_k(self):
        rnd = random.Random(8)
        data = [rnd.randint(0, 10 ** 6) for _ in range(5000)]
        for k in (0, 1, 10, 100, 6000):
            got = top_k(data, k, score=lambda x: x).to_list()
            self.assertEqual(got, sorted(data, reverse=True)[:k])


if __name__ == "__main__":
    unittest.main()
