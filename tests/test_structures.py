import random
import unittest

from engine.dynamic_array import DynamicArray
from engine.linked import Stack, Queue, DoublyLinkedList, DNode
from engine.hash_table import HashTable, fnv1a


class TestDynamicArray(unittest.TestCase):
    def test_append_get_grow(self):
        a = DynamicArray(1)
        for i in range(1000):
            a.append(i)
        self.assertEqual(len(a), 1000)
        self.assertEqual(a[0], 0)
        self.assertEqual(a[-1], 999)
        self.assertEqual(sum(a), sum(range(1000)))

    def test_pop_and_shrink(self):
        a = DynamicArray.from_iterable(range(100))
        for i in range(99, -1, -1):
            self.assertEqual(a.pop(), i)
        self.assertEqual(len(a), 0)
        with self.assertRaises(IndexError):
            a.pop()

    def test_bounds(self):
        a = DynamicArray.from_iterable([1, 2, 3])
        with self.assertRaises(IndexError):
            a[3]
        with self.assertRaises(IndexError):
            a[-4]
        a[1] = 20
        self.assertEqual(a.to_list(), [1, 20, 3])

    def test_copy_is_independent(self):
        a = DynamicArray.from_iterable([1, 2, 3])
        b = a.copy()
        b[0] = 99
        self.assertEqual(a[0], 1)


class TestLinked(unittest.TestCase):
    def test_stack_lifo(self):
        s = Stack()
        for i in range(5):
            s.push(i)
        self.assertEqual(s.peek(), 4)
        self.assertEqual([s.pop() for _ in range(5)], [4, 3, 2, 1, 0])
        self.assertTrue(s.is_empty())
        with self.assertRaises(IndexError):
            s.pop()

    def test_queue_fifo(self):
        q = Queue()
        for i in range(5):
            q.enqueue(i)
        self.assertEqual([q.dequeue() for _ in range(3)], [0, 1, 2])
        q.enqueue(9)
        self.assertEqual(list(q), [3, 4, 9])
        q.dequeue(); q.dequeue(); q.dequeue()
        with self.assertRaises(IndexError):
            q.dequeue()
        q.enqueue(1)                      # tail pointer reset correctly
        self.assertEqual(q.peek(), 1)

    def test_dll(self):
        d = DoublyLinkedList()
        a, b, c = DNode("a"), DNode("b"), DNode("c")
        d.push_back(a); d.push_back(b); d.push_front(c)
        self.assertEqual([n.key for n in d], ["c", "a", "b"])
        d.move_to_front(b)
        self.assertEqual([n.key for n in d], ["b", "c", "a"])
        self.assertIs(d.pop_back(), a)
        self.assertEqual(len(d), 2)


class TestHashTable(unittest.TestCase):
    def test_put_get_update(self):
        h = HashTable()
        h.put("97000", 1)
        h.put("97000", 2)
        self.assertEqual(h.get("97000"), 2)
        self.assertEqual(len(h), 1)
        self.assertIsNone(h.get("00000"))

    def test_against_dict_random_ops(self):
        """Randomised differential test: our table vs Python's dict (oracle only)."""
        rnd = random.Random(42)
        h, ref = HashTable(), {}
        for _ in range(20000):
            k = f"{rnd.randint(0, 3000):05d}" if rnd.random() < 0.7 else rnd.randint(0, 3000)
            op = rnd.random()
            if op < 0.6:
                v = rnd.random()
                h.put(k, v); ref[k] = v
            elif op < 0.8 and k in ref:
                self.assertEqual(h.remove(k), ref.pop(k))
            else:
                self.assertEqual(h.get(k), ref.get(k))
        self.assertEqual(len(h), len(ref))
        self.assertEqual(sorted(map(str, h.keys())), sorted(map(str, ref.keys())))

    def test_tombstones_do_not_break_probing(self):
        h = HashTable(8)
        for i in range(4):
            h.put(i, i)
        h.remove(1)
        h.remove(2)
        self.assertEqual(h.get(3), 3)
        h.put(2, "again")
        self.assertEqual(h.get(2), "again")
        with self.assertRaises(KeyError):
            h.remove(99)

    def test_consecutive_keys_load_and_probes(self):
        h = HashTable()
        for cp in range(97000, 99000):
            h.put(str(cp), cp)
        self.assertLessEqual(h.load_factor, 0.6)
        h.probes = h.lookups = 0
        for cp in range(97000, 99000):
            self.assertEqual(h.get(str(cp)), cp)
        self.assertLess(h.avg_probes(), 3.0)

    def test_fnv_known_value(self):
        self.assertEqual(fnv1a(""), 2166136261)
        self.assertEqual(fnv1a("a"), 0xE40C292C)


if __name__ == "__main__":
    unittest.main()
