"""Algoritmos de camino mínimo, multicriterio (Pareto) y dependientes del tiempo desde cero.

Todos los algoritmos monocriterio devuelven un `Result` con coste, ruta nodal,
ruta exacta de aristas (`edge_path`) y contadores comparables:
  - expanded : nodos realmente extraídos/procesados
  - relaxed  : aristas examinadas
"""
from __future__ import annotations

import heapq
import random
import sys
import time
from collections import deque
from dataclasses import dataclass
from math import asin, inf, isfinite, sin, sqrt
from typing import Callable, Optional, Sequence

from .criteria import Criterion, TimeDependentSpeedProfile, make_criterion
from .graph import R_TIERRA, RoadGraph

DEFAULT_PARETO_ALPHAS: tuple[float, ...] = tuple(round(i / 10.0, 1) for i in range(11))
PARETO_TOL: float = 1e-9


@dataclass
class Result:
    """Resultado estandarizado de una consulta de camino mínimo monocriterio."""

    algo: str
    cost: float
    path: Optional[list[int]]
    expanded: int
    relaxed: int
    time_s: float
    trace: Optional[list[int]] = None
    edge_path: Optional[list[int]] = None


@dataclass
class ParetoSolution:
    """Solución no dominada de un problema biobjetivo."""

    cost1: float
    cost2: float
    path: list[int]
    edge_path: list[int]
    alpha: Optional[float] = None


@dataclass
class ParetoResult:
    """Frente de Pareto y estadísticas de ejecución para búsqueda biobjetivo."""

    solutions: list[ParetoSolution]
    expanded_labels: int
    relaxed: int
    time_s: float
    truncated: bool = False
    trunc_reason: Optional[str] = None


def _reconstruct_path(
    parent: dict[int, int] | list[int],
    parent_edge: dict[int, int] | list[int],
    s: int,
    t: int,
) -> tuple[list[int], list[int]]:
    """Reconstruye secuencia de nodos y secuencia exacta de índices de arista desde s hasta t."""
    nodes = [t]
    edges: list[int] = []
    cur = t
    while cur != s:
        edges.append(parent_edge[cur])
        cur = parent[cur]
        nodes.append(cur)
    nodes.reverse()
    edges.reverse()
    return nodes, edges


# ----------------------------------------------------------------------
# Heurísticas y preprocesado ALT
# ----------------------------------------------------------------------
def heuristic_haversine(
    g: RoadGraph, crit: Criterion, t: int, factor: float = 1.0
) -> Callable[[int], float]:
    """h(v) = factor * h_scale * distancia ortodrómica(v, t). Admisible si factor <= 1."""
    scale = factor * crit.h_scale * 2.0 * R_TIERRA
    lat, lon, cosl = g.latr, g.lonr, g.cosl
    lt, gt, ct = lat[t], lon[t], cosl[t]

    def h(v: int) -> float:
        a = sin((lat[v] - lt) / 2.0) ** 2 + cosl[v] * ct * sin((lon[v] - gt) / 2.0) ** 2
        if a <= 0.0:
            return 0.0
        if a >= 1.0:
            a = 1.0
        return scale * asin(sqrt(a))

    return h


def full_dijkstra(ptr: list[int], head: list[int], w: list[float], s: int, n: int) -> list[float]:
    """Dijkstra completo desde s usando heap de 2-tuplas y lista plana de distancias."""
    dist = [inf] * n
    dist[s] = 0.0
    heap: list[tuple[float, int]] = [(0.0, s)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for e in range(ptr[u], ptr[u + 1]):
            v = head[e]
            nd = d + w[e]
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(heap, (nd, v))
    return dist


class ALT:
    """A*, Landmarks, Triangle inequality (Goldberg y Harrelson, 2005).

    Selecciona `k` puntos de referencia mediante la estrategia *farthest*
    (descartando el nodo semilla aleatorio inicial para situar todos los landmarks
    en la periferia del grafo) y almacena las distancias desde y hacia cada uno.

    Para grafos dirigidos con pesos no negativos, la cota dirigida
        h(v) = max(0, max_L max(d(v, L) - d(t, L), d(L, t) - d(L, v)))
    es admisible y consistente por la desigualdad triangular.
    """

    def __init__(self, g: RoadGraph, crit: Criterion, k: int = 8, seed: int = 0) -> None:
        t0 = time.perf_counter()
        self.frm: list[list[float]] = []
        self.to: list[list[float]] = []
        self.landmarks: list[int] = []

        if g.n == 0 or k <= 0:
            self.k = 0
            self.preprocess_s = time.perf_counter() - t0
            return

        rng = random.Random(seed)
        k_eff = min(k, g.n)
        self.k = k_eff

        # Paso 0: descartar el nodo aleatorio inicial y empezar por el nodo más lejano a él
        seed_node = rng.randrange(g.n)
        if g.n > 1:
            df0 = full_dijkstra(g.ptr, g.head, crit.w, seed_node, g.n)
            dt0 = full_dijkstra(g.rptr, g.rhead, crit.rw, seed_node, g.n)
            best_init = -1.0
            cur = seed_node
            for v in range(g.n):
                dv = df0[v] if df0[v] <= dt0[v] else dt0[v]
                if dv != inf and dv > best_init:
                    best_init = dv
                    cur = v
        else:
            cur = seed_node

        mind = [inf] * g.n
        chosen: set[int] = set()
        for idx in range(k_eff):
            df = full_dijkstra(g.ptr, g.head, crit.w, cur, g.n)       # d(L, v)
            dt = full_dijkstra(g.rptr, g.rhead, crit.rw, cur, g.n)    # d(v, L)
            self.landmarks.append(cur)
            chosen.add(cur)
            self.frm.append(df)
            self.to.append(dt)

            if idx + 1 >= k_eff:
                break

            best_dist = -1.0
            nxt = -1
            for v in range(g.n):
                dv = df[v] if df[v] <= dt[v] else dt[v]
                if dv < mind[v]:
                    mind[v] = dv
                if v not in chosen and mind[v] != inf and mind[v] > best_dist:
                    best_dist = mind[v]
                    nxt = v
            if nxt < 0:
                # Si el grafo tiene componentes desconectadas, salta a un nodo no elegido
                unpicked = [v for v in range(g.n) if v not in chosen]
                if not unpicked:
                    break
                nxt = rng.choice(unpicked)
            cur = nxt

        self.k = len(self.landmarks)
        self.preprocess_s = time.perf_counter() - t0

    def memory_bytes(self) -> int:
        """Estimación del tamaño en memoria (bytes) de las tablas de distancias de ALT."""
        if not self.frm:
            return 0
        per_list = sys.getsizeof(self.frm[0]) + len(self.frm[0]) * sys.getsizeof(0.0)
        return (len(self.frm) + len(self.to)) * per_list

    def heuristic(self, t: int) -> Callable[[int], float]:
        """Devuelve la función heurística h(v) para el destino `t` segura ante grafos desconexos."""
        # Pre-filtra solo landmarks con distancia finita a/desde t (evita inf - inf = nan)
        to_pairs = [(d, d[t]) for d in self.to if isfinite(d[t])]
        frm_pairs = [(d, d[t]) for d in self.frm if isfinite(d[t])]
        inf_val = inf

        def h(v: int) -> float:
            best = 0.0
            for d_to, to_t in to_pairs:
                dv = d_to[v]
                if dv != inf_val:
                    a = dv - to_t
                    if a > best:
                        best = a
            for d_frm, frm_t in frm_pairs:
                dv = d_frm[v]
                if dv != inf_val:
                    b = frm_t - dv
                    if b > best:
                        best = b
            return best

        return h


# ----------------------------------------------------------------------
# Dijkstra independiente (2-tuplas, sin sobrecoste de heurística)
# ----------------------------------------------------------------------
def dijkstra(g: RoadGraph, crit: Criterion, s: int, t: int, trace: bool = False) -> Result:
    """Dijkstra clásico con cola binaria de 2-tuplas (d, u) y parada al extraer `t`."""
    t0 = time.perf_counter()
    ptr, head, w = g.ptr, g.head, crit.w
    dist: dict[int, float] = {s: 0.0}
    parent: dict[int, int] = {}
    parent_edge: dict[int, int] = {}
    heap: list[tuple[float, int]] = [(0.0, s)]
    expanded = 0
    relaxed = 0
    order: Optional[list[int]] = [] if trace else None
    found = False

    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        expanded += 1
        if order is not None:
            order.append(u)
        if u == t:
            found = True
            break
        for e in range(ptr[u], ptr[u + 1]):
            v = head[e]
            nd = d + w[e]
            relaxed += 1
            if nd < dist.get(v, inf):
                dist[v] = nd
                parent[v] = u
                parent_edge[v] = e
                heapq.heappush(heap, (nd, v))

    dt = time.perf_counter() - t0
    if not found:
        return Result("dijkstra", inf, None, expanded, relaxed, dt, order, None)
    path, edge_path = _reconstruct_path(parent, parent_edge, s, t)
    return Result("dijkstra", dist[t], path, expanded, relaxed, dt, order, edge_path)


# ----------------------------------------------------------------------
# A* con caché por nodo de h(v)
# ----------------------------------------------------------------------
def astar(
    g: RoadGraph,
    crit: Criterion,
    s: int,
    t: int,
    h: Optional[Callable[[int], float]] = None,
    name: str = "astar",
    trace: bool = False,
) -> Result:
    """A* con caché local de h(v) para evitar recomputaciones redundantes por nodo."""
    if h is None:
        res = dijkstra(g, crit, s, t, trace=trace)
        res.algo = name
        return res

    t0 = time.perf_counter()
    ptr, head, w = g.ptr, g.head, crit.w
    dist: dict[int, float] = {s: 0.0}
    parent: dict[int, int] = {}
    parent_edge: dict[int, int] = {}
    h_cache: dict[int, float] = {s: h(s)}
    heap: list[tuple[float, float, int]] = [(h_cache[s], 0.0, s)]
    expanded = 0
    relaxed = 0
    order: Optional[list[int]] = [] if trace else None
    found = False

    while heap:
        _, d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        expanded += 1
        if order is not None:
            order.append(u)
        if u == t:
            found = True
            break
        for e in range(ptr[u], ptr[u + 1]):
            v = head[e]
            nd = d + w[e]
            relaxed += 1
            if nd < dist.get(v, inf):
                dist[v] = nd
                parent[v] = u
                parent_edge[v] = e
                hv = h_cache.get(v)
                if hv is None:
                    hv = h(v)
                    h_cache[v] = hv
                heapq.heappush(heap, (nd + hv, nd, v))

    dt = time.perf_counter() - t0
    if not found:
        return Result(name, inf, None, expanded, relaxed, dt, order, None)
    path, edge_path = _reconstruct_path(parent, parent_edge, s, t)
    return Result(name, dist[t], path, expanded, relaxed, dt, order, edge_path)


def astar_haversine(
    g: RoadGraph,
    crit: Criterion,
    s: int,
    t: int,
    factor: float = 1.0,
    name: str = "astar_haversine",
    trace: bool = False,
) -> Result:
    """A* con heurística ortodrómica (Haversine × h_scale × factor)."""
    return astar(g, crit, s, t, heuristic_haversine(g, crit, t, factor), name=name, trace=trace)


def astar_alt(
    g: RoadGraph, crit: Criterion, s: int, t: int, alt: ALT, trace: bool = False
) -> Result:
    """A* guiado por desigualdad triangular con puntos de referencia (ALT)."""
    return astar(g, crit, s, t, alt.heuristic(t), name="astar_alt", trace=trace)


# ----------------------------------------------------------------------
# Dijkstra bidireccional (frontera activa sin sesgo por entradas obsoletas)
# ----------------------------------------------------------------------
def bidirectional(
    g: RoadGraph, crit: Criterion, s: int, t: int, trace: bool = False
) -> Result:
    """Dijkstra bidireccional sobre grafo directo e inverso.

    Condición de parada exacta (pesos >= 0): tras descartar entradas obsoletas del
    tope de ambas colas, si `hf[0][0] + hb[0][0] >= mu`, ningún camino que pase por
    nodos aún no cerrados puede tener coste menor que la mejor cota `mu` encontrada.
    La dirección de expansión se decide comparando el tamaño real de las fronteras
    activas (`nodos descubiertos - nodos cerrados`) para evitar el sesgo de duplicados.
    """
    t0 = time.perf_counter()
    if s == t:
        return Result(
            "bidirectional",
            0.0,
            [s],
            1,
            0,
            time.perf_counter() - t0,
            [s] if trace else None,
            [],
        )

    ptr, head, w = g.ptr, g.head, crit.w
    rptr, rhead, rw, rperm = g.rptr, g.rhead, crit.rw, g.rperm
    df: dict[int, float] = {s: 0.0}
    db: dict[int, float] = {t: 0.0}
    pf: dict[int, int] = {}
    pb: dict[int, int] = {}
    pf_edge: dict[int, int] = {}
    pb_edge: dict[int, int] = {}
    hf: list[tuple[float, int]] = [(0.0, s)]
    hb: list[tuple[float, int]] = [(0.0, t)]

    settled_f = 0
    settled_b = 0
    mu = inf
    meet: Optional[int] = None
    expanded = 0
    relaxed = 0
    order: Optional[list[int]] = [] if trace else None

    while hf and hb:
        # Limpia entradas obsoletas en el tope de ambos heaps antes de evaluar parada
        while hf and hf[0][0] > df[hf[0][1]]:
            heapq.heappop(hf)
        while hb and hb[0][0] > db[hb[0][1]]:
            heapq.heappop(hb)
        if not hf or not hb:
            break
        if hf[0][0] + hb[0][0] >= mu:
            break

        active_f = len(df) - settled_f
        active_b = len(db) - settled_b
        if active_f <= active_b:
            d, u = heapq.heappop(hf)
            settled_f += 1
            expanded += 1
            if order is not None:
                order.append(u)
            for e in range(ptr[u], ptr[u + 1]):
                v = head[e]
                nd = d + w[e]
                relaxed += 1
                if nd < df.get(v, inf):
                    df[v] = nd
                    pf[v] = u
                    pf_edge[v] = e
                    heapq.heappush(hf, (nd, v))
                    if v in db and nd + db[v] < mu:
                        mu = nd + db[v]
                        meet = v
        else:
            d, u = heapq.heappop(hb)
            settled_b += 1
            expanded += 1
            if order is not None:
                order.append(u)
            for re in range(rptr[u], rptr[u + 1]):
                v = rhead[re]
                nd = d + rw[re]
                relaxed += 1
                if nd < db.get(v, inf):
                    db[v] = nd
                    pb[v] = u
                    pb_edge[v] = rperm[re]
                    heapq.heappush(hb, (nd, v))
                    if v in df and nd + df[v] < mu:
                        mu = nd + df[v]
                        meet = v

    dt = time.perf_counter() - t0
    if meet is None:
        return Result("bidirectional", inf, None, expanded, relaxed, dt, order, None)

    first_nodes, first_edges = _reconstruct_path(pf, pf_edge, s, meet)
    rest_nodes: list[int] = []
    rest_edges: list[int] = []
    x = meet
    while x != t:
        rest_edges.append(pb_edge[x])
        x = pb[x]
        rest_nodes.append(x)
    return Result(
        "bidirectional",
        mu,
        first_nodes + rest_nodes,
        expanded,
        relaxed,
        dt,
        order,
        first_edges + rest_edges,
    )


# ----------------------------------------------------------------------
# Bellman-Ford clásico (con detección de ciclos negativos) y SPFA
# ----------------------------------------------------------------------
def bellman_ford(g: RoadGraph, crit: Criterion, s: int, t: int) -> Result:
    """Bellman-Ford por pasadas CSR con parada anticipada y detección de ciclos negativos.

    Reporta en `expanded` el número real de nodos alcanzados cuyas aristas salientes
    se inspeccionan (no `passes * n`), y en `relaxed` las aristas examinadas.
    Lanza `ValueError("Ciclo negativo detectado")` si existe un ciclo negativo alcanzable.
    """
    t0 = time.perf_counter()
    if s == t:
        return Result("bellman_ford", 0.0, [s], 1, 0, time.perf_counter() - t0, None, [])

    n = g.n
    ptr, head, w = g.ptr, g.head, crit.w
    dist = [inf] * n
    parent = [-1] * n
    parent_edge = [-1] * n
    dist[s] = 0.0
    expanded = 0
    relaxed = 0

    for _ in range(n - 1):
        changed = False
        for u in range(n):
            du = dist[u]
            if du == inf:
                continue
            expanded += 1
            for e in range(ptr[u], ptr[u + 1]):
                v = head[e]
                nd = du + w[e]
                relaxed += 1
                if nd < dist[v]:
                    dist[v] = nd
                    parent[v] = u
                    parent_edge[v] = e
                    changed = True
        if not changed:
            break
    else:
        # n-ésima pasada: detecta ciclos de peso negativo alcanzables desde s
        for u in range(n):
            du = dist[u]
            if du == inf:
                continue
            for e in range(ptr[u], ptr[u + 1]):
                if du + w[e] < dist[head[e]]:
                    raise ValueError("Ciclo negativo detectado")

    dt = time.perf_counter() - t0
    if dist[t] == inf:
        return Result("bellman_ford", inf, None, expanded, relaxed, dt, None, None)
    path, edge_path = _reconstruct_path(parent, parent_edge, s, t)
    return Result("bellman_ford", dist[t], path, expanded, relaxed, dt, None, edge_path)


def spfa(g: RoadGraph, crit: Criterion, s: int, t: int, trace: bool = False) -> Result:
    """SPFA (Bellman-Ford con cola activa FIFO) y detección de ciclos negativos."""
    t0 = time.perf_counter()
    if s == t:
        return Result("spfa", 0.0, [s], 1, 0, time.perf_counter() - t0, [s] if trace else None, [])

    n = g.n
    ptr, head, w = g.ptr, g.head, crit.w
    dist = [inf] * n
    parent = [-1] * n
    parent_edge = [-1] * n
    in_queue = [False] * n
    enqueue_count = [0] * n

    dist[s] = 0.0
    queue: deque[int] = deque([s])
    in_queue[s] = True
    enqueue_count[s] = 1
    expanded = 0
    relaxed = 0
    order: Optional[list[int]] = [] if trace else None

    while queue:
        u = queue.popleft()
        in_queue[u] = False
        du = dist[u]
        expanded += 1
        if order is not None:
            order.append(u)
        for e in range(ptr[u], ptr[u + 1]):
            v = head[e]
            nd = du + w[e]
            relaxed += 1
            if nd < dist[v]:
                dist[v] = nd
                parent[v] = u
                parent_edge[v] = e
                if not in_queue[v]:
                    enqueue_count[v] += 1
                    if enqueue_count[v] >= n:
                        raise ValueError("Ciclo negativo detectado")
                    queue.append(v)
                    in_queue[v] = True

    dt = time.perf_counter() - t0
    if dist[t] == inf:
        return Result("spfa", inf, None, expanded, relaxed, dt, order, None)
    path, edge_path = _reconstruct_path(parent, parent_edge, s, t)
    return Result("spfa", dist[t], path, expanded, relaxed, dt, order, edge_path)


# ----------------------------------------------------------------------
# Optimización multicriterio biobjetivo (Escalarización + Martins exacto)
# ----------------------------------------------------------------------
def filter_pareto_front(
    candidates: Sequence[ParetoSolution], tol: float = PARETO_TOL
) -> list[ParetoSolution]:
    """Filtra estrictamente soluciones dominadas y duplicados, ordenando por cost1 ascendente."""
    if not candidates:
        return []
    ordered = sorted(candidates, key=lambda sol: (sol.cost1, sol.cost2))
    front: list[ParetoSolution] = []
    for sol in ordered:
        if not front:
            front.append(sol)
            continue
        last = front[-1]
        if abs(sol.cost1 - last.cost1) <= tol:
            if sol.cost2 < last.cost2 - tol:
                front[-1] = sol
            continue
        if sol.cost2 < last.cost2 - tol:
            front.append(sol)
    return front


def pareto_scalarization(
    g: RoadGraph,
    crit1: Criterion,
    crit2: Criterion,
    s: int,
    t: int,
    alphas: Sequence[float] = DEFAULT_PARETO_ALPHAS,
) -> list[ParetoSolution]:
    """Aproximación al frente de Pareto por escalarización ponderada normalizada.

    Normaliza cada criterio usando el rango [ideal, nadir] determinado por los
    dos extremos lexicográficos y aplica filtrado estricto de dominancia de Pareto.
    """
    if s == t:
        return [ParetoSolution(0.0, 0.0, [s], [], alpha=0.5)]

    r1 = dijkstra(g, crit1, s, t)
    if r1.path is None or r1.edge_path is None:
        return []
    r2 = dijkstra(g, crit2, s, t)
    if r2.path is None or r2.edge_path is None:
        return []

    w1, w2 = crit1.w, crit2.w
    c1_min = sum(w1[e] for e in r1.edge_path)
    c2_at_1 = sum(w2[e] for e in r1.edge_path)
    c1_at_2 = sum(w1[e] for e in r2.edge_path)
    c2_min = sum(w2[e] for e in r2.edge_path)

    span1 = c1_at_2 - c1_min
    if span1 <= PARETO_TOL:
        span1 = max(c1_min, 1.0)
    span2 = c2_at_1 - c2_min
    if span2 <= PARETO_TOL:
        span2 = max(c2_min, 1.0)

    candidates: list[ParetoSolution] = []
    eps_tie = 1e-12
    for alpha in alphas:
        a = float(alpha)
        if not (0.0 <= a <= 1.0):
            raise ValueError(f"alpha debe pertenecer a [0, 1], recibido {alpha}")
        # Pequeña componente de desempate en extremos 0/1 para favorecer extremos Pareto-eficientes
        wa = a if a > 0.0 else eps_tie
        wb = (1.0 - a) if a < 1.0 else eps_tie
        w_comp = [wa * (w1[e] / span1) + wb * (w2[e] / span2) for e in range(g.m)]
        comp_crit = make_criterion(g, f"scalar_{a:.2f}", w_comp, 0.0, "Escalarización normalizada")
        res = dijkstra(g, comp_crit, s, t)
        if res.path is None or res.edge_path is None:
            continue
        c1 = sum(w1[e] for e in res.edge_path)
        c2 = sum(w2[e] for e in res.edge_path)
        candidates.append(ParetoSolution(c1, c2, res.path, res.edge_path, alpha=a))

    return filter_pareto_front(candidates)


def biobjective_dijkstra(
    g: RoadGraph,
    crit1: Criterion,
    crit2: Criterion,
    s: int,
    t: int,
    max_labels: int = 200_000,
    timeout_s: Optional[float] = 20.0,
) -> ParetoResult:
    """Algoritmo exacto de etiquetado biobjetivo de Martins con poda por dominancia y cotas BOA*.

    Calcula el frente de Pareto exacto (incluyendo soluciones no soportadas que la
    escalarización lineal no puede alcanzar). Precalcula cotas exactas hacia `t`
    (`h1`, `h2` mediante dos Dijkstras inversos), lo que mantiene el orden exacto
    no decreciente en `c1` por nodo (chequeo de dominancia en O(1)) y poda ramas
    dominadas por el mejor objetivo 2 ya alcanzado en `t`. Admite límites de
    etiquetas (`max_labels`) y tiempo (`timeout_s`) devolviendo siempre las
    soluciones no dominadas halladas hasta el corte.
    """
    t0 = time.perf_counter()
    if s == t:
        return ParetoResult(
            solutions=[ParetoSolution(0.0, 0.0, [s], [])],
            expanded_labels=1,
            relaxed=0,
            time_s=time.perf_counter() - t0,
            truncated=False,
        )

    h1 = full_dijkstra(g.rptr, g.rhead, crit1.rw, t, g.n)
    h2 = full_dijkstra(g.rptr, g.rhead, crit2.rw, t, g.n)
    if h1[s] == inf or h2[s] == inf:
        return ParetoResult([], 0, 0, time.perf_counter() - t0, truncated=False)

    ptr, head = g.ptr, g.head
    w1, w2 = crit1.w, crit2.w

    min_c2 = [inf] * g.n
    lab_node: list[int] = [s]
    lab_prev: list[int] = [-1]
    lab_edge: list[int] = [-1]

    # (f1, f2, c1, c2, u, label_id)
    heap: list[tuple[float, float, float, float, int, int]] = [(h1[s], h2[s], 0.0, 0.0, s, 0)]
    solutions: list[ParetoSolution] = []
    expanded_labels = 0
    relaxed = 0
    truncated = False
    trunc_reason: Optional[str] = None

    while heap:
        if timeout_s is not None and (expanded_labels & 1023) == 0 and (time.perf_counter() - t0) >= timeout_s:
            truncated = True
            trunc_reason = "timeout"
            break

        _, f2, c1, c2, u, lid = heapq.heappop(heap)
        if c2 >= min_c2[u] - PARETO_TOL or f2 >= min_c2[t] - PARETO_TOL:
            continue

        min_c2[u] = c2
        expanded_labels += 1

        if u == t:
            nodes = [t]
            edges: list[int] = []
            cur_lid = lid
            while lab_prev[cur_lid] != -1:
                edges.append(lab_edge[cur_lid])
                cur_lid = lab_prev[cur_lid]
                nodes.append(lab_node[cur_lid])
            nodes.reverse()
            edges.reverse()
            solutions.append(ParetoSolution(c1, c2, nodes, edges))
            continue

        if expanded_labels >= max_labels:
            truncated = True
            trunc_reason = "max_labels"
            break

        for e in range(ptr[u], ptr[u + 1]):
            v = head[e]
            relaxed += 1
            h1v = h1[v]
            h2v = h2[v]
            if h1v == inf or h2v == inf:
                continue
            nc2 = c2 + w2[e]
            if nc2 >= min_c2[v] - PARETO_TOL:
                continue
            nf2 = nc2 + h2v
            if nf2 >= min_c2[t] - PARETO_TOL:
                continue
            nc1 = c1 + w1[e]
            new_lid = len(lab_node)
            lab_node.append(v)
            lab_prev.append(lid)
            lab_edge.append(e)
            heapq.heappush(heap, (nc1 + h1v, nf2, nc1, nc2, v, new_lid))

    dt = time.perf_counter() - t0
    return ParetoResult(
        solutions=filter_pareto_front(solutions),
        expanded_labels=expanded_labels,
        relaxed=relaxed,
        time_s=dt,
        truncated=truncated,
        trunc_reason=trunc_reason,
    )


# ----------------------------------------------------------------------
# Dijkstra dependiente de la hora del día (FIFO exacto)
# ----------------------------------------------------------------------
def time_dependent_dijkstra(
    g: RoadGraph,
    speed_profile: TimeDependentSpeedProfile,
    s: int,
    t: int,
    departure_time_s: float,
    trace: bool = False,
) -> Result:
    """Camino más rápido dependiente de la hora de salida sobre un perfil FIFO.

    Al cumplirse la propiedad FIFO (no adelantamiento), minimizar el tiempo de
    llegada mediante Dijkstra garantiza optimalidad exacta. Devuelve en `cost`
    la duración total del viaje en segundos (`llegada - departure_time_s`).
    """
    t0 = time.perf_counter()
    dep = float(departure_time_s)
    if s == t:
        return Result(
            "time_dependent_dijkstra",
            0.0,
            [s],
            1,
            0,
            time.perf_counter() - t0,
            [s] if trace else None,
            [],
        )

    ptr, head = g.ptr, g.head
    arr: dict[int, float] = {s: dep}
    parent: dict[int, int] = {}
    parent_edge: dict[int, int] = {}
    heap: list[tuple[float, int]] = [(dep, s)]
    expanded = 0
    relaxed = 0
    order: Optional[list[int]] = [] if trace else None
    found = False

    while heap:
        cur_arr, u = heapq.heappop(heap)
        if cur_arr > arr[u]:
            continue
        expanded += 1
        if order is not None:
            order.append(u)
        if u == t:
            found = True
            break
        for e in range(ptr[u], ptr[u + 1]):
            v = head[e]
            na = speed_profile.arrival_time_s(g, e, cur_arr)
            relaxed += 1
            if na < arr.get(v, inf):
                arr[v] = na
                parent[v] = u
                parent_edge[v] = e
                heapq.heappush(heap, (na, v))

    dt = time.perf_counter() - t0
    if not found:
        return Result("time_dependent_dijkstra", inf, None, expanded, relaxed, dt, order, None)
    path, edge_path = _reconstruct_path(parent, parent_edge, s, t)
    return Result(
        "time_dependent_dijkstra",
        arr[t] - dep,
        path,
        expanded,
        relaxed,
        dt,
        order,
        edge_path,
    )
