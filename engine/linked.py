"""Linked structures: doubly linked list, stack and queue (Module D + LRU)."""


class DNode:
    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key=None, value=None):
        self.key = key
        self.value = value
        self.prev = None
        self.next = None


class DoublyLinkedList:
    """Sentinel-based doubly linked list: O(1) insert/remove anywhere given a node."""

    __slots__ = ("head", "tail", "size")

    def __init__(self):
        self.head = DNode()          # sentinel: head.next is the first real node
        self.tail = DNode()          # sentinel: tail.prev is the last real node
        self.head.next = self.tail
        self.tail.prev = self.head
        self.size = 0

    def push_front(self, node):
        node.prev = self.head
        node.next = self.head.next
        self.head.next.prev = node
        self.head.next = node
        self.size += 1
        return node

    def push_back(self, node):
        node.next = self.tail
        node.prev = self.tail.prev
        self.tail.prev.next = node
        self.tail.prev = node
        self.size += 1
        return node

    def remove(self, node):
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = node.next = None
        self.size -= 1
        return node

    def pop_front(self):
        if self.size == 0:
            return None
        return self.remove(self.head.next)

    def pop_back(self):
        if self.size == 0:
            return None
        return self.remove(self.tail.prev)

    def move_to_front(self, node):
        self.remove(node)
        self.push_front(node)

    def __len__(self):
        return self.size

    def __iter__(self):
        cur = self.head.next
        while cur is not self.tail:
            yield cur
            cur = cur.next


class _SNode:
    __slots__ = ("value", "next")

    def __init__(self, value, nxt):
        self.value = value
        self.next = nxt


class Stack:
    """LIFO on a singly linked list: push/pop/peek in O(1)."""

    __slots__ = ("_top", "_size")

    def __init__(self):
        self._top = None
        self._size = 0

    def push(self, value):
        self._top = _SNode(value, self._top)
        self._size += 1

    def pop(self):
        if self._top is None:
            raise IndexError("pop from empty Stack")
        node = self._top
        self._top = node.next
        self._size -= 1
        return node.value

    def peek(self):
        if self._top is None:
            raise IndexError("peek from empty Stack")
        return self._top.value

    def clear(self):
        self._top = None
        self._size = 0

    def is_empty(self):
        return self._size == 0

    def __len__(self):
        return self._size

    def __iter__(self):            # top -> bottom
        cur = self._top
        while cur is not None:
            yield cur.value
            cur = cur.next


class Queue:
    """FIFO on a singly linked list with head and tail pointers: O(1) both ends."""

    __slots__ = ("_head", "_tail", "_size")

    def __init__(self):
        self._head = None
        self._tail = None
        self._size = 0

    def enqueue(self, value):
        node = _SNode(value, None)
        if self._tail is None:
            self._head = self._tail = node
        else:
            self._tail.next = node
            self._tail = node
        self._size += 1

    def dequeue(self):
        if self._head is None:
            raise IndexError("dequeue from empty Queue")
        node = self._head
        self._head = node.next
        if self._head is None:
            self._tail = None
        self._size -= 1
        return node.value

    def peek(self):
        if self._head is None:
            raise IndexError("peek from empty Queue")
        return self._head.value

    def is_empty(self):
        return self._size == 0

    def __len__(self):
        return self._size

    def __iter__(self):            # front -> back
        cur = self._head
        while cur is not None:
            yield cur.value
            cur = cur.next
