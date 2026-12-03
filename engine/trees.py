"""Ordered indexes for range queries (Module A + Booster: AVL).

* ``BST``  – plain binary search tree (no balancing).
* ``AVLTree`` – self-balancing BST; keeps |height(left) - height(right)| <= 1
  using single and double rotations, so height is O(log n) for ANY insertion
  order – including the sorted order in which the postal catalog is shipped.

Both store ``key -> DynamicArray(values)`` so one postal code can hold every
settlement that shares it.  All traversals are iterative (explicit stack), so
a degenerate plain BST of height 30 000 does not blow Python's recursion limit.
"""
from .dynamic_array import DynamicArray
from .linked import Stack, Queue


class _Node:
    __slots__ = ("key", "values", "left", "right", "height")

    def __init__(self, key, value):
        self.key = key
        self.values = DynamicArray(2)
        self.values.append(value)
        self.left = None
        self.right = None
        self.height = 1


class _OrderedIndex:
    """Shared read-only operations."""

    def __init__(self):
        self.root = None
        self.size = 0          # distinct keys
        self.items = 0         # total values

    def get(self, key):
        node = self.root
        while node is not None:
            if key < node.key:
                node = node.left
            elif key > node.key:
                node = node.right
            else:
                return node.values
        return None

    def range_query(self, lo, hi, visit=None):
        """All values with lo <= key <= hi, in key order.  O(log n + k) when balanced.

        In-order walk with pruning: we only descend left if lo < node.key and
        right if node.key < hi.
        """
        out = DynamicArray() if visit is None else None
        stack = Stack()
        node = self.root
        while node is not None or not stack.is_empty():
            while node is not None:
                stack.push(node)
                node = node.left if lo < node.key else None
            node = stack.pop()
            if lo <= node.key <= hi:
                for v in node.values:
                    if visit is None:
                        out.append(v)
                    else:
                        visit(v)
            node = node.right if node.key < hi else None
        return out

    def count_range_keys(self, lo, hi):
        n = 0
        stack = Stack()
        node = self.root
        while node is not None or not stack.is_empty():
            while node is not None:
                stack.push(node)
                node = node.left if lo < node.key else None
            node = stack.pop()
            if lo <= node.key <= hi:
                n += 1
            node = node.right if node.key < hi else None
        return n

    def inorder_keys(self):
        stack = Stack()
        node = self.root
        while node is not None or not stack.is_empty():
            while node is not None:
                stack.push(node)
                node = node.left
            node = stack.pop()
            yield node.key
            node = node.right

    def min_key(self):
        node = self.root
        if node is None:
            return None
        while node.left is not None:
            node = node.left
        return node.key

    def max_key(self):
        node = self.root
        if node is None:
            return None
        while node.right is not None:
            node = node.right
        return node.key

    def height(self):
        """Real height measured level by level (BFS) – works for both trees."""
        if self.root is None:
            return 0
        q = Queue()
        q.enqueue((self.root, 1))
        best = 0
        while not q.is_empty():
            node, d = q.dequeue()
            if d > best:
                best = d
            if node.left is not None:
                q.enqueue((node.left, d + 1))
            if node.right is not None:
                q.enqueue((node.right, d + 1))
        return best

    def __len__(self):
        return self.size


class BST(_OrderedIndex):
    """Plain, unbalanced BST.  Iterative insert: O(h); h = n on sorted input."""

    def insert(self, key, value):
        self.items += 1
        if self.root is None:
            self.root = _Node(key, value)
            self.size += 1
            return
        node = self.root
        while True:
            if key < node.key:
                if node.left is None:
                    node.left = _Node(key, value)
                    self.size += 1
                    return
                node = node.left
            elif key > node.key:
                if node.right is None:
                    node.right = _Node(key, value)
                    self.size += 1
                    return
                node = node.right
            else:
                node.values.append(value)
                return


def _h(node):
    return node.height if node is not None else 0


def _update(node):
    hl, hr = _h(node.left), _h(node.right)
    node.height = (hl if hl > hr else hr) + 1


class AVLTree(_OrderedIndex):
    def __init__(self):
        super().__init__()
        self.rotations = 0

    # ---- rotations -------------------------------------------------------
    def _rotate_right(self, y):
        #        y            x
        #       / \          / \
        #      x   C   ->   A   y
        #     / \              / \
        #    A   B            B   C
        x = y.left
        y.left = x.right
        x.right = y
        _update(y)
        _update(x)
        self.rotations += 1
        return x

    def _rotate_left(self, x):
        y = x.right
        x.right = y.left
        y.left = x
        _update(x)
        _update(y)
        self.rotations += 1
        return y

    def _rebalance(self, node):
        _update(node)
        balance = _h(node.left) - _h(node.right)
        if balance > 1:                                   # left heavy
            if _h(node.left.left) < _h(node.left.right):  # Left-Right case
                node.left = self._rotate_left(node.left)
            return self._rotate_right(node)               # Left-Left case
        if balance < -1:                                  # right heavy
            if _h(node.right.right) < _h(node.right.left):  # Right-Left case
                node.right = self._rotate_right(node.right)
            return self._rotate_left(node)                # Right-Right case
        return node

    # ---- insertion (iterative descent + path stack, then rebalance upward) --
    def insert(self, key, value):
        self.items += 1
        if self.root is None:
            self.root = _Node(key, value)
            self.size += 1
            return
        path = Stack()
        node = self.root
        while True:
            path.push(node)
            if key < node.key:
                if node.left is None:
                    node.left = _Node(key, value)
                    break
                node = node.left
            elif key > node.key:
                if node.right is None:
                    node.right = _Node(key, value)
                    break
                node = node.right
            else:
                node.values.append(value)       # duplicate key: no structural change
                return
        self.size += 1
        # walk back up, rebalancing and re-linking each subtree root
        child = None
        while not path.is_empty():
            node = path.pop()
            if child is not None:
                if child.key < node.key:
                    node.left = child
                else:
                    node.right = child
            old_h = node.height
            new_root = self._rebalance(node)
            if new_root is node and node.height == old_h:
                return                          # height unchanged: ancestors are fine
            child = new_root
        self.root = child

    def is_balanced(self):
        """Validate AVL + BST invariants (used by the unit tests)."""
        stack = Stack()
        stack.push((self.root, None, None))
        while not stack.is_empty():
            node, lo, hi = stack.pop()
            if node is None:
                continue
            if (lo is not None and node.key <= lo) or (hi is not None and node.key >= hi):
                return False
            if abs(_h(node.left) - _h(node.right)) > 1:
                return False
            if node.height != max(_h(node.left), _h(node.right)) + 1:
                return False
            stack.push((node.left, lo, node.key))
            stack.push((node.right, node.key, hi))
        return True
