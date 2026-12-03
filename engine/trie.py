"""Trie over normalised settlement names (Module A autocomplete + Booster fuzzy).

Node layout: *first-child / next-sibling* (a.k.a. left-child right-sibling).
Each node stores one character, a pointer to its first child and a pointer to
its next sibling, so a node costs a constant 5 slots no matter how many
different characters can follow it.  Siblings are kept in alphabetical order,
so a DFS naturally yields completions in alphabetical order.

Terminal nodes store the display name and a DynamicArray of records that
carry that (normalised) name – e.g. "Centro" exists in hundreds of towns.
"""
from .dynamic_array import DynamicArray
from .linked import Stack
from .text import normalize


class TrieNode:
    __slots__ = ("ch", "child", "sibling", "records", "display")

    def __init__(self, ch):
        self.ch = ch
        self.child = None
        self.sibling = None
        self.records = None       # DynamicArray of records if this node ends a name
        self.display = None


class Trie:
    def __init__(self):
        self.root = TrieNode("")
        self.words = 0
        self.nodes = 1

    def _child(self, node, ch, create):
        prev = None
        cur = node.child
        while cur is not None and cur.ch < ch:
            prev, cur = cur, cur.sibling
        if cur is not None and cur.ch == ch:
            return cur
        if not create:
            return None
        new = TrieNode(ch)
        new.sibling = cur
        if prev is None:
            node.child = new
        else:
            prev.sibling = new
        self.nodes += 1
        return new

    def insert(self, name, record):
        key = normalize(name)
        if not key:
            return
        node = self.root
        for ch in key:
            node = self._child(node, ch, True)
        if node.records is None:
            node.records = DynamicArray(2)
            node.display = name.strip()
            self.words += 1
        node.records.append(record)

    def _walk(self, prefix):
        node = self.root
        for ch in prefix:
            node = self._child(node, ch, False)
            if node is None:
                return None
        return node

    def find(self, name):
        node = self._walk(normalize(name))
        return node.records if node is not None and node.records is not None else None

    def autocomplete(self, prefix, limit=10):
        """Up to `limit` (display_name, records) pairs whose name starts with prefix,
        in alphabetical order.  Cost: O(|prefix| * sigma + nodes visited until
        `limit` words are found) – independent of the dataset size."""
        out = DynamicArray()
        start = self._walk(normalize(prefix))
        if start is None:
            return out
        stack = Stack()
        stack.push(start)
        while not stack.is_empty() and len(out) < limit:
            node = stack.pop()
            if node.records is not None:
                out.append((node.display, node.records))
            # push children in reverse so the smallest letter is popped first
            kids = Stack()
            c = node.child
            while c is not None:
                kids.push(c)
                c = c.sibling
            while not kids.is_empty():
                stack.push(kids.pop())
        return out

    def count_prefix(self, prefix):
        start = self._walk(normalize(prefix))
        if start is None:
            return 0
        n = 0
        stack = Stack()
        stack.push(start)
        while not stack.is_empty():
            node = stack.pop()
            if node.records is not None:
                n += 1
            c = node.child
            while c is not None:
                stack.push(c)
                c = c.sibling
        return n

    def fuzzy(self, term, max_dist=1, limit=20):
        """Names within Levenshtein distance `max_dist` of `term`.

        One DP row is computed per trie node, shared by every name below it.
        If the smallest value in a row already exceeds max_dist, no extension
        of that prefix can come back under the threshold, so the whole subtree
        is pruned.  Returns (distance, display, records) sorted by distance, name.
        """
        term = normalize(term)
        width = len(term) + 1
        first_row = [j for j in range(width)]
        results = DynamicArray()
        stack = Stack()
        c = self.root.child
        while c is not None:
            stack.push((c, first_row))
            c = c.sibling
        while not stack.is_empty():
            node, prev = stack.pop()
            row = [prev[0] + 1] + [0] * (width - 1)
            row_min = row[0]
            ch = node.ch
            for j in range(1, width):
                ins = row[j - 1] + 1
                dele = prev[j] + 1
                sub = prev[j - 1] + (0 if term[j - 1] == ch else 1)
                v = ins if ins < dele else dele
                if sub < v:
                    v = sub
                row[j] = v
                if v < row_min:
                    row_min = v
            if node.records is not None and row[-1] <= max_dist:
                results.append((row[-1], node.display, node.records))
            if row_min <= max_dist:                    # <-- the pruning step
                c = node.child
                while c is not None:
                    stack.push((c, row))
                    c = c.sibling
        from .sorting import merge_sort               # local import avoids a cycle
        merge_sort(results, key=lambda t: (t[0], normalize(t[1])))
        return results.slice(0, limit)
