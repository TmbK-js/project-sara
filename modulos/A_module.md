# Módulo A — Almacenamiento e índices

**Dueño:** por asignar (Persona 1). **No es Santiago.**
**Archivos del repo:** https://github.com/TmbK-js/project-sara/tree/main
**Dataset de esta fase:** catálogo oficial de Correos de México, **versión del 30/11/2026**, en **formato TXT oficial** (`CPdescarga.txt`, separado por `|`, latin-1, ordenado por código postal). Sustituye al CSV espejo de 2016 que usa hoy el repo. El `.xls` de la misma fecha tiene el mismo contenido, pero ordenado por estado; **no se usa** para medir, porque el orden cambia las alturas de los árboles.
**Estado del repo (revisado el 03/12/2026):** desde el merge del PR #1 solo hay cambios de Módulo B (`sorting.py`, `heap.py`) y Módulo C (`graph.py`). Nadie ha tocado archivos del Módulo A, `text.py`, `data/`, `tests/` ni `scripts/`. Con el TXT oficial agregado a `data/raw/`, el repo pasa 56/56 tests.
**Alcance de esta fase:** reproducibilidad + explicabilidad. No se reescribe el módulo. No se tocan reportes, slides ni `docs/` del repo en esta fase. Este MD es el documento de trabajo de la Fase 1; se versiona en el repo con visto bueno del equipo (03/12/2026).

## 1. Qué debe cumplir este módulo (tarea)

- Cargar el catálogo en una estructura lineal propia.
- Tres índices, una pregunta cada uno:
  - Hash table propia, con estrategia propia de colisiones: búsqueda exacta por código postal.
  - BST (o variante balanceada): rangos, por ejemplo 97000–97299.
  - Trie: autocompletado por nombre de colonia.
- Solo stdlib como baseline de comparación, nunca dentro de las estructuras propias.

## 2. Archivos que SÍ son tuyos

| Archivo | Líneas | Qué hace |
|---|---|---|
| `engine/dynamic_array.py` | 110 | Arreglo que duplica al llenarse y se parte a la mitad al bajar de ¼ de carga. Append amortizado O(1). Base de todo: cada registro existe una vez, los índices guardan referencias. |
| `engine/hash_table.py` | 229 | Open addressing, double hashing, FNV-1a, tombstones, carga máxima 0.6. |
| `engine/trees.py` | 268 | BST plano + AVL, buckets `DynamicArray` por clave. Recorridos iterativos. |
| `engine/trie.py` | 159 | First-child/next-sibling, nombres normalizados. Autocompletado + fuzzy (fuzzy solo en demo). |
| `engine/dataset.py` | 177 | `Record` + loader defensivo. Detecta `CPdescarga.txt` (pipe, latin-1) y el CSV espejo. Lee el TXT oficial 2026 **sin cambios** (B1 resuelto). No lee `.xls`. |

**Archivos que NO tocas en esta fase:** `engine/engine.py`, `engine/sorting.py`, `engine/heap.py`, `engine/graph.py`, `engine/history.py`, `engine/lru.py`, `engine/disk_index.py`, `cli.py`, `benchmarks/bench.py`. Son puntos de integración o de otro módulo. Si algo de ahí te bloquea, anótalo en la sección 7 y no lo edites por tu cuenta.

## 3. Estado actual (medido con el TXT oficial 2026, loader sin cambios)

> Medido con el `CPdescarga.txt` descargado de la página oficial de Correos, puesto en `data/raw/` y cargado con el loader tal cual. Se verificó que tiene **el mismo contenido** que el `.xls` de la misma fecha (159,591 filas; 78 difieren solo en espacios sobrantes, que el loader limpia). Los números del catálogo 2016 que aparecen en `results/`, `docs/` y las slides **ya no aplican**.

| Dato | 2016 (obsoleto) | **2026 (actual)** |
|---|---:|---:|
| Filas leídas | 145,908 | **159,591** |
| CP con cero perdido, reparados | 1,309 | **0** (el TXT oficial trae los CP con 5 dígitos) |
| "Duplicados" quitados | 1,327 | **1,035**, de los cuales solo 30 son idénticos (bloqueo B2) |
| **Filas limpias** | 144,581 | **158,556** |
| CP distintos | 32,467 | **31,856** |
| Municipios | 2,457 | **2,478** |
| Nombres distintos / nodos del trie | 78,498 / 616,629 | **85,727 / 689,980** |
| Hash: factor de carga / probes promedio / máx. | 0.495 / 1.80 / 15 | **0.486 / 1.80 / 16** |
| **AVL**: altura / build / rotaciones | 17 / 0.57 s / – | **15 / ~0.8 s / 31,841** |
| **BST plano en orden de archivo**: altura / build | 2,657 / 8.65 s | **31,856 / ~217 s (3 min 37 s)** |
| `cp 97000` | 6 filas | **8 filas** |
| `range 97000 97299` | 574 filas* | **494 filas** |
| `auto san jose` | 10, alfabético | **10, alfabético** |

\* El "~694" que se citaba antes es el **promedio de 60 rangos aleatorios** del benchmark, no el rango 97000–97299.

**El orden del archivo importa.** Con el `.xls` (ordenado por estado) salen AVL 16 y BST 30,746. Con el TXT (ordenado por CP) salen AVL 15 y BST 31,856. Los conteos (filas, CP, colonias) son idénticos. Todo el equipo debe medir con el **TXT oficial** para obtener los mismos números.

- El TXT oficial viene **totalmente ordenado por código postal**: el BST plano tiene altura **31,856 = número de claves**, una escalera perfecta (cada nodo cuelga a la derecha del anterior). Es el peor caso posible para un BST y justo el caso "sorted input" que pide el booster, **con datos reales**. **Es el mejor argumento para el AVL.**
- Booster de este módulo que **se queda: AVL**. Fuzzy queda solo en demo, no como booster defendido. Disco queda fuera del pitch.
- Los tiempos de consulta y los speed-ups (3,797×, 40×, 1.6 µs, 5.93 ms) son del benchmark 2016. **Pendiente de re-correr** con el catálogo 2026 (bloqueo B3).

## 4. Reproducibilidad — qué tienes que verificar tú

No aceptes los números de este documento como tuyos hasta correrlos. Usa el fixture pequeño para iterar rápido y el catálogo completo solo para el número final.

**Antes de empezar:**
1. Actualiza tu clon: `git pull`. Trae los cambios de B y C (ninguno toca tus archivos) y el **TXT oficial** en `data/raw/CPdescarga.txt`.
2. No hace falta copiar nada: el loader prefiere `CPdescarga.txt` automáticamente sobre el CSV de 2016. **No lo reemplaces por el `.xls`** (el orden cambia las alturas).

```bash
python -m pytest -q tests/test_indexes.py tests/test_structures.py tests/test_real_data.py
python cli.py -c "cp 97000" -c "range 97000 97299" -c "auto san jose"
python cli.py -c "brute cp 97000"
```

Anota y guarda en tu checklist, con fecha, máquina y versión de Python:
- [ ] Tests de tu módulo: cuántos pasan / cuántos fallan, y el tiempo. (Referencia: 28/28, ~10 s.)
- [ ] La primera línea de la CLI dice que cargó desde `CPdescarga.txt`, **no** desde `sepomex_abril-2016.csv`.
- [ ] `stats` en la CLI: hash con carga 0.486 y 1.80 probes promedio; AVL con altura 15.
- [ ] `cp 97000`: cuántas filas devuelve (referencia: 8) y qué tiempo muestra la CLI.
- [ ] `range 97000 97299`: cuántas filas devuelve (referencia: 494).
- [ ] `auto san jose`: 10 resultados, en orden alfabético.
- [ ] Loader: reproduce el conteo 159,591 → 158,556 (`rows_read` → `loaded` en el "cleaning report"). Si tu número difiere, no sigas: es un hallazgo, anótalo.

**Ojo con dos cosas:**
- `brute cp 97000` en la CLI mide **una sola llamada** (referencia: ~370×). El benchmark promedia cientos de consultas con repeticiones, así que su factor sale mucho mayor. En la defensa cita el número del benchmark, no el de la CLI.
- Medir el BST plano con el catálogo completo tarda **~3–4 minutos** (altura 31,856). Es esperado, no se colgó.

Si un test falla, no lo borres ni lo comentes. Anota el nombre del test, el error exacto y en qué archivo crees que está.

## 5. Explicabilidad — cambios obligatorios

Estos cambios son para que el módulo se pueda defender en 3 minutos, no para cambiar el algoritmo.

1. **Hash, añade un ejemplo trazado en el docstring de `HashTable`:** con las claves `"97000"` y `"97001"` (son **texto**, así que `h1` sale de FNV-1a sobre los caracteres), qué es `h1`, qué es `h2` (forzado impar), y por qué el paso impar sobre capacidad potencia de 2 visita todos los slots. Saca los valores reales con `python -c "from engine.hash_table import hash_pair; print(hash_pair('97000'), hash_pair('97001'))"`. Y una frase sobre tombstones: si se vaciara el slot, una búsqueda que pasó por ahí pararía antes y diría "no existe" por error.
2. **AVL, añade una tabla de rotaciones en `trees.py`:** LL → rotar derecha, RR → rotar izquierda, LR → izquierda en el hijo y luego derecha, RL → espejo. Y la invariante en una frase: `|altura(izq) − altura(der)| ≤ 1` en cada nodo.
3. **Trie, NO lo reescribas a diccionario de hijos esta noche.** Es el cambio más riesgoso del repo. En su lugar, añade en el docstring un dibujo mínimo con 3 nombres (`san jose`, `san juan`, `santa`) mostrando primer hijo / siguiente hermano, y por qué los hermanos ordenados hacen que el DFS salga en orden alfabético.
4. **Loader, deja por escrito en `dataset.py`:** qué se repara, qué se rechaza y qué se quita, **con los números del catálogo 2026** (159,591 leídas, 0 reparadas, 1,035 quitadas, 158,556 limpias). Aclara que la reparación de ceros sigue en el código para archivos sucios (Surprise Round), aunque el archivo oficial no la active. Si el equipo aprueba la corrección de B2, actualiza los números después.
5. **Nombres y números alineados:** en tu guion usa solo números que hayas reproducido tú (sección 3 / tu checklist). No uses los de `results/benchmark.md` ni `docs/DEFENSE.md`: son del catálogo 2016.
6. **No uses `dict` / `sorted` / `heapq` / `bisect` dentro de tus archivos.** La auditoría ya encontró estos casos, regístralos como hallazgos (bloqueo B4), no los escondas:
   - `dataset.py`: `OFFICIAL_COLS` y `MIRROR_COLS` son `dict` (líneas 80, 83); `idx = {}` (130); `as_dict()` devuelve `dict` (71); listas de `splitlines()` y `header` (117, 128); usa el módulo `csv`.
   - `trie.py`: listas de Python para las filas de Levenshtein del fuzzy (128, 137). Solo afecta al fuzzy, que es demo.
   - `dynamic_array.py`, `hash_table.py`, `trees.py`: limpios (solo `[None] * n`).

## 6. Tu guion de defensa (3 minutos, ensáyalo en voz alta)

1. "Una pregunta, una estructura: exacta → hash, rango → AVL, prefijo → trie."
2. "Los códigos son consecutivos, por eso double hashing y no linear probing: cada clave tiene su propio paso y no se forman clusters. Medido: 1.8 probes promedio."
3. "El catálogo oficial viene ordenado por código postal, por eso el BST plano se vuelve una lista de **31,856** pisos y tarda **más de 3 minutos** en construirse; el AVL se queda en altura **15** y tarda **menos de un segundo**."
4. Números de velocidad: **pendientes del benchmark 2026** (B3). Mientras tanto, el argumento del rango: cuesta `O(log n + k)`; para 97000–97299, k = **494** filas que hay que copiar, por eso el rango gana menos que la búsqueda exacta.

**Pregunta trampa:** ¿por qué no usar el hash para rangos? Respuesta: el hash destruye el orden, un rango tendría que escanear todos los buckets.

**Pregunta trampa 2:** ¿por qué no un arreglo ordenado con búsqueda binaria? Respuesta: para datos fijos también da `O(log n + k)`; el AVL además permite insertar en `O(log n)` sin reordenar todo.

## 7. Dependencias y trabajo asíncrono

**Puedes trabajar en asíncrono, sí, con estas reglas:**

- **Congelado, no lo cambies:** la API de `DynamicArray` (`append`, `pop`, `__getitem__`, `__len__`, `copy`, `slice`), los campos de `Record` (`cp`, `cp_int`, `settlement`, `municipality`, `state`, `mun_key`), y la API de `HashTable` (`get`, `put`, `contains`, `items`, `values`). Los módulos B, C y D dependen de ellas.
- **Tú eres dueño de `DynamicArray` y `HashTable`.** Si B, C o D necesitan un cambio ahí, te lo piden a ti, no lo editan ellos.
- **Tú dependes de:** `engine/text.py` (`normalize`) para el trie y el loader. No lo edites sin avisar a B/C/D, todos normalizan con él.
- **Entregas a los demás:** índices construidos y probados con el fixture `tests/fixtures/sample.csv` (16 filas). No esperes al dataset completo para probar.
- **Integración:** nadie edita `engine/engine.py` ni `cli.py` en esta fase. Si tu cambio necesita un cambio ahí, escríbelo como propuesta en tu checklist y se hace en una sola integración al final.

**Bloqueos que tienes que reportar, no resolver solo:**
- Un test de tu módulo que falle y no sepas en qué archivo está.
- Un número de benchmark que no reproduzcas.
- Cualquier cambio que quieras hacer a `DynamicArray`, `HashTable` o `Record` que afecte a otros módulos.

**Bloqueos ya detectados (para decidir en equipo):**

| ID | Bloqueo | Impacto | Propuesta |
|---|---|---|---|
| **B1** ✅ | **Resuelto.** El catálogo 2026 llegó como `.xls`; se descargó la versión **TXT oficial** de la misma fecha, que el loader lee sin cambios. Contenido verificado idéntico al `.xls`. | Ninguno: el TXT (~16 MB) ya está en `data/raw/CPdescarga.txt` y todos lo reciben con `git pull`. | Hecho con visto bueno del equipo (03/12/2026). Usar **siempre el TXT**, no el `.xls` (el orden cambia las alturas). |
| **B2** | `Record.dedupe_key()` usa `cp + asentamiento + municipio`, **sin el tipo**. De 1,035 "duplicados", solo 30 son idénticos; 1,005 son asentamientos distintos (ej. `20070 San Marcos` Colonia vs Barrio). | Se pierden ~1,005 asentamientos reales; cambian los conteos que ven todos los módulos. | Agregar `settlement_type` a la clave (1 línea, no toca la API ni los campos congelados). Filas limpias pasarían a ~159,561. Decidir antes de fijar números finales. |
| **B3** | `results/benchmark.md` y los speed-ups del guion son del catálogo 2016. | Tu guion no puede citar 3,797× / 40× como propios. | Quien tenga `benchmarks/bench.py` lo re-corre con el catálogo 2026 (tarda ~3–4 min más por el BST plano). |
| **B4** | Uso de `dict` / listas / `csv` en `dataset.py` y listas en el fuzzy de `trie.py` (ver cambio 6). | Posible observación del jurado sobre la regla "nunca dentro de las estructuras". | Decidir: documentarlo como "parser, no estructura" o reemplazar el `dict` de columnas (cambio chico, sin tocar el algoritmo). |

## 8. Checklist de terminado (Fase 1)

- [ ] `git pull` hecho (trae el TXT oficial 2026 en `data/raw/CPdescarga.txt`); la CLI confirma que carga desde ahí.
- [ ] Tests de tu módulo corren y anotas resultado real.
- [ ] Comandos CLI de la sección 4 corren y anotas resultados reales (8 / 494 / 10 / 159,591 → 158,556).
- [ ] Cambios 1–6 de la sección 5 hechos, sin cambiar el algoritmo.
- [ ] Guion de 3 minutos escrito con números 2026 (AVL 15, BST 31,856) y ensayado una vez en voz alta.
- [ ] Lista de bloqueos (sección 7) entregada, con B1–B4 y lo que encuentres tú.
- [ ] No hay "4 boosters" en nada que tú escribas: solo AVL, fuzzy en demo.
