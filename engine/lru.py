"""Booster – LRU cache = our HashTable (key -> list node) + DoublyLinkedList.

get/put are O(1): the hash table finds the node, the list keeps recency order
(most recent at the front).  On overflow we evict the node at the back.
"""
from .hash_table import HashTable
from .linked import DoublyLinkedList, DNode


class LRUCache:
    def __init__(self, capacity=1024):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self.map = HashTable(capacity * 2)
        self.order = DoublyLinkedList()
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    _MISS = object()

    def get(self, key, default=None):
        node = self.map.get(key)
        if node is None:
            self.misses += 1
            return default
        self.hits += 1
        self.order.move_to_front(node)
        return node.value

    def put(self, key, value):
        node = self.map.get(key)
        if node is not None:
            node.value = value
            self.order.move_to_front(node)
            return
        if len(self.order) >= self.capacity:
            old = self.order.pop_back()
            self.map.remove(old.key)
            self.evictions += 1
        self.map.put(key, self.order.push_front(DNode(key, value)))

    def get_or_compute(self, key, compute):
        node = self.map.get(key)
        if node is not None:
            self.hits += 1
            self.order.move_to_front(node)
            return node.value
        self.misses += 1
        value = compute()
        self.put(key, value)
        return value

    def __len__(self):
        return len(self.order)

    def __contains__(self, key):
        return key in self.map

    def keys_mru(self):
        for node in self.order:
            yield node.key

    @property
    def hit_rate(self):
        total = self.hits + self.misses
        return self.hits / total if total else 0.0

    def reset_stats(self):
        self.hits = self.misses = self.evictions = 0
