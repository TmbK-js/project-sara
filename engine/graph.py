"""Módulo C — grafo de municipios.

Nodo = municipio, con el estado en la clave (`estado|municipio`, unos
2 400 nodos), porque el nombre se repite: hay 7 Benito Juárez.

Arista. Un distrito postal de 3 dígitos es el prefijo del código que
Correos de México asigna a una zona de reparto contigua (los 2 primeros
dígitos son la zona del estado). Si dos municipios tienen códigos en ese
mismo distrito, la misma ruta de reparto los atiende, así que son vecinos
en la red postal. Eso es una arista razonable sin coordenadas: sale solo
del catálogo, y hasta cruza un estado cuando el distrito lo cruza.

Peso. No es km, es distancia postal, y el +1 hace que cada hop cueste
algo: w(a, b) = 1 + |mediana_cp(a) - mediana_cp(b)|. Dentro de un
distrito los códigos se van asignando a lo largo de la ruta, así que la
brecha entre las medianas aproxima qué tan separados van en esa ruta.
Nunca es negativo, y Dijkstra lo necesita así: con un peso negativo la
primera vez que un nodo sale del heap ya no sería su distancia definitiva.

Troncales. Sin ellas, 524 islas; con ellas, 1 componente. No memorizo la
tabla de fronteras: el hub de cada distrito se une al hub del distrito
siguiente en el mismo estado, y el hub de cada estado se une a los hubs
de los estados con frontera terrestre. Un hub es el municipio con más
códigos distintos (en la práctica la ciudad principal: Mérida, Benito
Juárez/Cancún). En el fixture de 7 nodos quedan 2 componentes, no 1:
CDMX no tiene frontera troncal con Yucatán ni con Quintana Roo. No es un bug.

BFS = hops, sin peso, con Queue. Dijkstra = costo acumulado, con heap,
con `prev` para reconstruir el camino.

Desde los apuntes. `clase_grafos.py` guardaba la adyacencia en un dict y
recorría con `collections.deque`. `g_dijkstra.py` usaba `heapq`, un dict
de distancias y un dict de previos. Aquí el algoritmo no cambió: cambió
la estructura que lo sostiene (HashTable, DynamicArray, Queue y
BinaryHeap, todas propias). El lazy deletion es el mismo truco del
apunte: saltar la entrada vieja del heap. Allá es
`if dist_actual > distancias[nodo]: continue`. Aquí, como el peso nunca
es negativo, la primera extracción asienta el nodo (`done`) y cualquier
entrada posterior es esa entrada vieja.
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
        """DynamicArray[(nodo, hops)] con todo lo alcanzable en a lo más max_hops.

        BFS = hops, sin peso, con Queue. Es el mismo recorrido que
        `Grafo.bfs` en clase_grafos.py: visitados + cola. Allá `visited`
        era un set y la cola un deque; aquí `dist` (HashTable) hace de
        visitados y además guarda el hop, y la cola es nuestra Queue.
        El peso de la arista no se suma: se descarta con `_`.
        """
        dist = HashTable()          # visitados + hops; en el apunte era un set
        dist.put(source, 0)
        order = DynamicArray()
        order.append((source, 0))
        q = Queue()                 # en clase_grafos.py: deque([start])
        q.enqueue(source)
        while not q.is_empty():
            u = q.dequeue()         # en el apunte: queue.popleft()
            d = dist.get(u)
            if d == max_hops:       # el apunte no cortaba; aquí el límite es N hops
                continue
            for v, _ in self.adj[u]:
                if v not in dist:   # en el apunte: if v not in visited
                    dist.put(v, d + 1)
                    order.append((v, d + 1))
                    q.enqueue(v)
        return order

    def dijkstra(self, source, target=None):
        """Camino más barato desde source. Para en cuanto `target` queda asentado.
        Regresa (tabla de distancias, tabla prev).

        Dijkstra = costo acumulado, con BinaryHeap, con `prev` para
        reconstruir el camino. Es `dijkstra` de g_dijkstra.py: misma
        relajación `nueva = dist_actual + peso`. Allá el heap era heapq
        y las tablas eran dict; aquí son BinaryHeap y HashTable.
        """
        dist = HashTable()          # en el apunte: distancias[nodo] = inf
        prev = HashTable()          # en el apunte: previos[nodo] = None
        done = HashTable()
        dist.put(source, 0)
        heap = BinaryHeap()         # en el apunte: cola = [(0, inicio)] con heapq
        heap.push(source, priority=0)
        while not heap.is_empty():
            d, u = heap.pop_with_priority()
            if u in done:
                # Entrada vieja. En g_dijkstra.py: if dist_actual > distancias[nodo].
                # Con pesos >= 0 la primera extracción ya es la definitiva.
                continue
            done.put(u, True)
            if u == target:
                break               # el apunte no cortaba; aquí el destino ya está asentado
            for v, w in self.adj[u]:
                nd = d + w          # en el apunte: nueva = dist_actual + peso
                cur = dist.get(v)
                if cur is None or nd < cur:
                    dist.put(v, nd)
                    prev.put(v, u)
                    heap.push(v, priority=nd)
        return dist, prev

    def shortest_path(self, source, target):
        """(peso total, DynamicArray de ids) o (None, vacío).

        Es `reconstruir_camino` de g_dijkstra.py: caminar `prev` desde el
        destino hasta el origen y voltear. Allá era una lista y `.reverse()`;
        aquí es un DynamicArray, así que se copia de atrás hacia adelante.
        """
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
        """Cuántas componentes conexas hay.

        El mismo BFS de clase_grafos.py, lanzado desde cada nodo que aún
        no se visitó. Cada arranque nuevo es una isla.
        """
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
    """Arma el grafo. No redefine la arista ni el peso.

    1. Arista local: dos municipios en el mismo distrito de 3 dígitos.
    2. Troncal regional: hub del distrito con el hub del distrito siguiente,
       si ambos hubs caen en el mismo estado.
    3. Troncal nacional: hub del estado con el hub de cada estado fronterizo.

    En los tres casos el peso es distancia postal, no km:
    1 + |mediana_cp(a) - mediana_cp(b)|. La mediana se ordena con
    merge_sort (Módulo B), no con sorted().
    """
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
        # Distancia postal, no km. El +1 hace que cada hop cueste algo.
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
