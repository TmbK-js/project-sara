"""Module C – municipality graph.

Nodes: municipalities (key = state|municipality, ~2 400 nodes).

Edge definition – "share a postal district":
    Mexican postal codes are hierarchical: the first 2 digits are the state
    zone and the first 3 digits are a *postal district* that Correos de México
    assigns to one contiguous delivery area.  If two municipalities both own
    codes in the same 3-digit district, the same distribution route serves
    them, so they are geographically/logistically adjacent.  This is
    derivable from the catalog alone (no coordinates needed) and it even
    links municipalities across state borders when a district crosses one.

Edge weight – "postal distance":
    w(a,b) = 1 + |median_cp(a) - median_cp(b)|
    Within a district, codes are handed out along the delivery route, so the
    numeric gap between two municipalities' typical codes approximates how far
    apart they are on that route.  The +1 makes every hop cost something
    (Dijkstra needs non-negative weights; we never produce negatives).

Trunk edges – the postal network is hierarchical, and district-sharing alone
leaves isolated islands (a municipality that owns a whole district).  We add
two levels of "trunk" edges that mirror how mail actually moves:
    * regional: the hub of district d  <->  hub of the next district number
      in the same state (consecutive districts = neighbouring delivery areas);
    * national: hub municipality of state A <-> hub of state B for every pair
      of states that share a land border (32-state table below).
    A hub is the municipality with the most distinct postal codes in that
    district/state
    (in practice the capital or main city: Mérida, Benito Juárez/Cancún, ...).
With trunk edges the graph is connected, so routes like Mérida -> Cancún exist.

BFS (our Queue)  -> everything reachable within N hops, unweighted.
Dijkstra (our BinaryHeap with lazy deletion) -> cheapest route by postal distance.
"""
from .dynamic_array import DynamicArray
from .hash_table import HashTable
from .heap import BinaryHeap
from .linked import Queue
from .sorting import merge_sort
from .text import normalize


# Land borders between Mexican states (normalised short names).
STATE_BORDERS = (
    ("aguascalientes", "zacatecas"), ("aguascalientes", "jalisco"),
    ("baja california", "baja california sur"), ("baja california", "sonora"),
    ("campeche", "yucatan"), ("campeche", "quintana roo"), ("campeche", "tabasco"),
    ("chiapas", "tabasco"), ("chiapas", "veracruz"), ("chiapas", "oaxaca"),
    ("chihuahua", "sonora"), ("chihuahua", "sinaloa"), ("chihuahua", "durango"),
    ("chihuahua", "coahuila"), ("coahuila", "durango"), ("coahuila", "zacatecas"),
    ("coahuila", "san luis potosi"), ("coahuila", "nuevo leon"),
    ("colima", "jalisco"), ("colima", "michoacan"),
    ("ciudad de mexico", "mexico"), ("ciudad de mexico", "morelos"),
    ("durango", "zacatecas"), ("durango", "nayarit"), ("durango", "sinaloa"),
    ("guanajuato", "jalisco"), ("guanajuato", "zacatecas"), ("guanajuato", "san luis potosi"),
    ("guanajuato", "queretaro"), ("guanajuato", "michoacan"),
    ("guerrero", "michoacan"), ("guerrero", "mexico"), ("guerrero", "morelos"),
    ("guerrero", "puebla"), ("guerrero", "oaxaca"),
    ("hidalgo", "san luis potosi"), ("hidalgo", "veracruz"), ("hidalgo", "puebla"),
    ("hidalgo", "tlaxcala"), ("hidalgo", "mexico"), ("hidalgo", "queretaro"),
    ("jalisco", "nayarit"), ("jalisco", "zacatecas"), ("jalisco", "michoacan"),
    ("jalisco", "san luis potosi"),
    ("mexico", "michoacan"), ("mexico", "queretaro"), ("mexico", "tlaxcala"),
    ("mexico", "puebla"), ("mexico", "morelos"),
    ("michoacan", "queretaro"), ("morelos", "puebla"),
    ("nayarit", "sinaloa"), ("nayarit", "zacatecas"),
    ("nuevo leon", "tamaulipas"), ("nuevo leon", "san luis potosi"), ("nuevo leon", "zacatecas"),
    ("oaxaca", "puebla"), ("oaxaca", "veracruz"),
    ("puebla", "veracruz"), ("puebla", "tlaxcala"),
    ("queretaro", "san luis potosi"), ("quintana roo", "yucatan"),
    ("san luis potosi", "zacatecas"), ("san luis potosi", "tamaulipas"),
    ("san luis potosi", "veracruz"), ("sinaloa", "sonora"),
    ("tabasco", "veracruz"), ("tamaulipas", "veracruz"),
)


def short_state(name):
    """'Coahuila de Zaragoza' -> 'coahuila', 'Distrito Federal' -> 'ciudad de mexico'."""
    n = normalize(name)
    for long, short in (("coahuila", "coahuila"), ("michoacan", "michoacan"),
                        ("veracruz", "veracruz"), ("distrito federal", "ciudad de mexico")):
        if n.startswith(long):
            return short
    return n


class Graph:
    def __init__(self):
        self.ids = HashTable()             # key -> node id
        self.labels = DynamicArray()       # id -> display label
        self.adj = DynamicArray()          # id -> DynamicArray[(neighbor, weight)]
        self.edges = 0
        self.by_name = HashTable()         # normalised municipality -> DynamicArray[id]

    def add_node(self, key, label):
        nid = self.ids.get(key)
        if nid is not None:
            return nid
        nid = len(self.labels)
        self.ids.put(key, nid)
        self.labels.append(label)
        self.adj.append(DynamicArray(4))
        return nid

    def add_edge(self, a, b, w):
        self.adj[a].append((b, w))
        self.adj[b].append((a, w))
        self.edges += 1

    def neighbors(self, nid):
        return self.adj[nid]

    def __len__(self):
        return len(self.labels)

    # ------------------------------------------------------------- lookup
    def resolve(self, text):
        """'Mérida' or 'Mérida, Yucatán' -> DynamicArray of matching node ids."""
        text = text.strip()
        if "," in text:
            mun, state = text.rsplit(",", 1)
            nid = self.ids.get(normalize(state) + "|" + normalize(mun))
            out = DynamicArray()
            if nid is not None:
                out.append(nid)
            return out
        return self.by_name.get(normalize(text), DynamicArray())

    # ------------------------------------------------------------- algorithms
    def bfs(self, source, max_hops):
        """Return DynamicArray[(node, hops)] for every node within max_hops."""
        dist = HashTable()
        dist.put(source, 0)
        order = DynamicArray()
        order.append((source, 0))
        q = Queue()
        q.enqueue(source)
        while not q.is_empty():
            u = q.dequeue()
            d = dist.get(u)
            if d == max_hops:
                continue
            for v, _ in self.adj[u]:
                if v not in dist:
                    dist.put(v, d + 1)
                    order.append((v, d + 1))
                    q.enqueue(v)
        return order

    def dijkstra(self, source, target=None):
        """Single-source shortest paths.  Stops early once `target` is settled.
        Returns (dist table, prev table)."""
        dist = HashTable()
        prev = HashTable()
        done = HashTable()
        dist.put(source, 0)
        heap = BinaryHeap()
        heap.push(source, priority=0)
        while not heap.is_empty():
            d, u = heap.pop_with_priority()
            if u in done:
                continue                    # stale entry (lazy deletion)
            done.put(u, True)
            if u == target:
                break
            for v, w in self.adj[u]:
                nd = d + w
                cur = dist.get(v)
                if cur is None or nd < cur:
                    dist.put(v, nd)
                    prev.put(v, u)
                    heap.push(v, priority=nd)
        return dist, prev

    def shortest_path(self, source, target):
        """Return (total_weight, DynamicArray[path ids]) or (None, empty)."""
        dist, prev = self.dijkstra(source, target)
        if target not in dist:
            return None, DynamicArray()
        rev = DynamicArray()
        cur = target
        while cur is not None:
            rev.append(cur)
            cur = prev.get(cur)
        path = DynamicArray(len(rev))
        for i in range(len(rev) - 1, -1, -1):
            path.append(rev[i])
        return dist.get(target), path

    def components(self):
        """Number of connected components (BFS from every unvisited node)."""
        seen = HashTable()
        count = 0
        for s in range(len(self)):
            if s in seen:
                continue
            count += 1
            q = Queue()
            q.enqueue(s)
            seen.put(s, True)
            while not q.is_empty():
                u = q.dequeue()
                for v, _ in self.adj[u]:
                    if v not in seen:
                        seen.put(v, True)
                        q.enqueue(v)
        return count


def build_municipality_graph(records):
    g = Graph()
    codes = HashTable()          # node id -> DynamicArray of cp_int (for the median)
    districts = HashTable()      # 3-digit district -> DynamicArray of node ids (unique)
    in_district = HashTable()    # "district|id" -> True  (dedupe membership)
    for r in records:
        key = r.mun_key
        nid = g.add_node(key, f"{r.municipality}, {r.state}")
        if nid == len(g) - 1 and codes.get(nid) is None:
            g.by_name.setdefault(normalize(r.municipality), DynamicArray).append(nid)
        codes.setdefault(nid, DynamicArray).append(r.cp_int)
        dist = r.cp[:3]
        mk = dist + "|" + str(nid)
        if mk not in in_district:
            in_district.put(mk, True)
            districts.setdefault(dist, DynamicArray).append(nid)

    median = DynamicArray(len(g))
    for nid in range(len(g)):
        arr = codes.get(nid)
        merge_sort(arr)
        median.append(arr[len(arr) // 2])
    g.median_cp = median

    linked = HashTable()
    g.district_edges = g.trunk_edges = 0

    def connect(a, b):
        if a == b:
            return False
        if a > b:
            a, b = b, a
        pk = a * 100000 + b
        if pk in linked:
            return False
        linked.put(pk, True)
        g.add_edge(a, b, 1 + abs(median[a] - median[b]))
        return True

    # 1) local edges: municipalities sharing a 3-digit postal district
    for dist, members in districts.items():
        m = len(members)
        for i in range(m):
            for j in range(i + 1, m):
                if connect(members[i], members[j]):
                    g.district_edges += 1

    # hubs: municipality with most settlements per district / per state
    per_node = DynamicArray(len(g))       # distinct postal codes = urban weight
    for nid in range(len(g)):
        arr = codes.get(nid)              # already sorted above
        distinct = 0
        for i in range(len(arr)):
            if i == 0 or arr[i] != arr[i - 1]:
                distinct += 1
        per_node.append(distinct)
    state_of = DynamicArray(len(g))
    for nid in range(len(g)):
        state_of.append(short_state(g.labels[nid].rsplit(", ", 1)[1]))

    def hub(members):
        best = members[0]
        for x in members:
            if per_node[x] > per_node[best]:
                best = x
        return best

    # 2) regional trunk: hub(d) <-> hub(next district in the same state)
    dist_keys = DynamicArray.from_iterable(districts.keys())
    merge_sort(dist_keys)
    state_hubs = HashTable()           # short state -> DynamicArray of district hubs
    prev = None
    for d in dist_keys:
        h = hub(districts.get(d))
        state_hubs.setdefault(state_of[h], DynamicArray).append(h)
        if prev is not None and state_of[prev] == state_of[h] and connect(prev, h):
            g.trunk_edges += 1
        prev = h

    # 3) national trunk: state hub <-> state hub across every land border
    g.state_hub = HashTable()
    for st, hubs in state_hubs.items():
        g.state_hub.put(st, hub(hubs))
    for a, b in STATE_BORDERS:
        ha, hb = g.state_hub.get(a), g.state_hub.get(b)
        if ha is not None and hb is not None and connect(ha, hb):
            g.trunk_edges += 1
    return g
