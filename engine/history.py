"""Module D – query history (undo/redo with two stacks) and a batch queue.

Undo/redo model (same as a text editor):
    run(q)  : push q on UNDO, clear REDO            -> current = q
    undo()  : pop UNDO -> push on REDO              -> current = new top of UNDO
    redo()  : pop REDO -> push on UNDO              -> current = q
"""
from .dynamic_array import DynamicArray
from .linked import Stack, Queue


class Query:
    __slots__ = ("kind", "args")

    def __init__(self, kind, *args):
        self.kind = kind
        self.args = args

    def __repr__(self):
        return f"{self.kind}({', '.join(map(repr, self.args))})"

    def cache_key(self):
        return self.kind + ":" + "|".join(str(a) for a in self.args)

    @staticmethod
    def parse(line):
        """'range 97000 97299' -> Query('range', 97000, 97299)."""
        parts = line.strip().split(maxsplit=1)
        if not parts:
            raise ValueError("empty query")
        kind = parts[0].lower()
        rest = parts[1] if len(parts) > 1 else ""
        if kind in ("cp",):
            return Query(kind, rest.strip())
        if kind == "range":
            lo, hi = rest.split()
            return Query(kind, int(lo), int(hi))
        if kind in ("auto", "fuzzy"):
            # optional trailing number: 'fuzzy meridaa 2'
            toks = rest.rsplit(maxsplit=1)
            if len(toks) == 2 and toks[1].isdigit():
                return Query(kind, toks[0], int(toks[1]))
            return Query(kind, rest)
        if kind == "top":
            return Query(kind, int(rest or 10))
        if kind == "sort":
            toks = rest.split()
            return Query(kind, toks[0] if toks else "merge", *toks[1:])
        if kind == "reach":
            name, hops = rest.rsplit(maxsplit=1)
            return Query(kind, name, int(hops))
        if kind == "path":
            a, b = rest.split("->")
            return Query(kind, a.strip(), b.strip())
        if kind == "mun":
            return Query(kind, rest)
        raise ValueError(f"unknown query kind {kind!r}")


class QueryHistory:
    def __init__(self):
        self.undo_stack = Stack()
        self.redo_stack = Stack()

    def record(self, query):
        self.undo_stack.push(query)
        self.redo_stack.clear()           # a new action invalidates the redo branch

    def current(self):
        return None if self.undo_stack.is_empty() else self.undo_stack.peek()

    def undo(self):
        """Step back. Returns the query that is now current (or None)."""
        if self.undo_stack.is_empty():
            raise IndexError("nothing to undo")
        self.redo_stack.push(self.undo_stack.pop())
        return self.current()

    def redo(self):
        if self.redo_stack.is_empty():
            raise IndexError("nothing to redo")
        q = self.redo_stack.pop()
        self.undo_stack.push(q)
        return q

    def can_undo(self):
        return not self.undo_stack.is_empty()

    def can_redo(self):
        return not self.redo_stack.is_empty()


class BatchQueue:
    """Pending queries processed in arrival order (FIFO)."""

    def __init__(self):
        self.q = Queue()

    def submit(self, query):
        self.q.enqueue(query)

    def __len__(self):
        return len(self.q)

    def run_all(self, executor):
        """Dequeue and execute everything; returns DynamicArray[(query, result|error)]."""
        out = DynamicArray()
        while not self.q.is_empty():
            query = self.q.dequeue()
            try:
                out.append((query, executor(query)))
            except Exception as exc:          # one bad query must not kill the batch
                out.append((query, exc))
        return out
