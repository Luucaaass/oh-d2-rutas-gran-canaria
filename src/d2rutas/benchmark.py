"""Benchmark riguroso: consultas aleatorias, validación NetworkX, memoria y estadística."""
from __future__ import annotations

import math
import random
import time
import tracemalloc
from math import isclose
from typing import Any, Callable, Optional

import networkx as nx
import numpy as np
import pandas as pd

from . import algorithms as A
from .criteria import Criterion
from .graph import RoadGraph, haversine

ALGO_ORDER: tuple[str, ...] = (
    "dijkstra",
    "astar_haversine",
    "astar_h50",
    "astar_alt",
    "bidirectional",
    "spfa",
    "bellman_ford",
    "networkx_dijkstra",
)


def build_nx_graph(g: RoadGraph, crit: Criterion) -> nx.MultiDiGraph:
    """Construye un MultiDiGraph de NetworkX idéntico a (g, crit) conservando aristas paralelas."""
    G = nx.MultiDiGraph()
    G.add_nodes_from(range(g.n))
    for e in range(g.m):
        G.add_edge(g.tail[e], g.head[e], weight=crit.w[e])
    return G


def muestrear_consultas(g: RoadGraph, n: int, seed: int) -> list[tuple[int, int]]:
    """Muestrea `n` pares origen-destino distintos (s != t) con semilla fija."""
    if g.n < 2:
        raise ValueError("El grafo necesita al menos 2 nodos para muestrear consultas")
    rng = random.Random(seed)
    out: list[tuple[int, int]] = []
    while len(out) < n:
        s, t = rng.randrange(g.n), rng.randrange(g.n)
        if s != t:
            out.append((s, t))
    return out


def medir_memoria_pico(
    metodos: dict[str, Callable[[int, int], Any]],
    consultas: list[tuple[int, int]],
    limites: Optional[dict[str, int]] = None,
    consultas_por_metodo: Optional[dict[str, list[tuple[int, int]]]] = None,
    log: Optional[Callable[[str], None]] = None,
) -> dict[str, float]:
    """Mide la mediana del pico de memoria (KiB) por algoritmo con tracemalloc en fase aislada."""
    if not consultas:
        return {}
    limites = limites or {}
    consultas_por_metodo = consultas_por_metodo or {}
    picos: dict[str, float] = {}
    was_tracing = tracemalloc.is_tracing()
    if not was_tracing:
        tracemalloc.start()
    try:
        for nombre, fn in metodos.items():
            pool = consultas_por_metodo.get(nombre, consultas)
            cap = min(len(pool), limites.get(nombre, len(pool)))
            if cap <= 0:
                continue
            muestras: list[float] = []
            for s, t in pool[:cap]:
                tracemalloc.reset_peak()
                fn(s, t)
                _, peak = tracemalloc.get_traced_memory()
                muestras.append(peak / 1024.0)
            picos[nombre] = float(np.median(muestras))
            if log:
                log(f"   [mem] {nombre}: {picos[nombre]:.1f} KiB ({cap} consultas)")
    finally:
        if not was_tracing:
            tracemalloc.stop()
    return picos


def ejecutar(
    g: RoadGraph,
    crit: Criterion,
    n_queries: int = 2000,
    bf_queries: int = 15,
    seed: int = 42,
    k_landmarks: int = 8,
    spfa_queries: int = 50,
    nx_queries: int = 80,
    mem_queries: int = 30,
    warmup_queries: int = 5,
    progreso: Optional[Callable[[int, int], None]] = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Ejecuta el benchmark completo y devuelve `(df_consultas, info)`.

    - Aleatoriza el orden de los algoritmos rápidos en cada consulta (semilla fija) tras warmup.
    - Verifica optimalidad de todos los algoritmos frente a Dijkstra propio en todas las consultas.
    - Valida contra NetworkX (`nx.dijkstra_path_length`) en `nx_queries` consultas sobre el grafo real.
    - Perfilado de memoria con `tracemalloc` en fase separada para no contaminar tiempos.
    """
    consultas = muestrear_consultas(g, n_queries, seed)
    alt = A.ALT(g, crit, k=k_landmarks, seed=seed)

    fast_metodos: dict[str, Callable[[int, int], A.Result]] = {
        "dijkstra": lambda s, t: A.dijkstra(g, crit, s, t),
        "astar_haversine": lambda s, t: A.astar_haversine(g, crit, s, t),
        "astar_h50": lambda s, t: A.astar_haversine(g, crit, s, t, 0.5, "astar_h50"),
        "astar_alt": lambda s, t: A.astar_alt(g, crit, s, t, alt),
        "bidirectional": lambda s, t: A.bidirectional(g, crit, s, t),
    }

    G_nx = build_nx_graph(g, crit) if nx_queries > 0 else None

    # Fase de calentamiento (warmup) para estabilizar cachés y asignador de memoria
    for s, t in consultas[: min(warmup_queries, len(consultas))]:
        for fn in fast_metodos.values():
            fn(s, t)
        if G_nx is not None:
            nx.dijkstra_path_length(G_nx, s, t, weight="weight")

    rng_order = random.Random(seed + 1000)
    fast_names = list(fast_metodos.keys())
    filas: list[dict[str, Any]] = []
    nx_verificadas = 0

    for qi, (s, t) in enumerate(consultas):
        dist_recta = haversine(g.lat[s], g.lon[s], g.lat[t], g.lon[t])
        orden = list(fast_names)
        rng_order.shuffle(orden)

        resultados_q: dict[str, A.Result] = {}
        for nombre in orden:
            resultados_q[nombre] = fast_metodos[nombre](s, t)

        ref = resultados_q["dijkstra"].cost
        for nombre in fast_names:
            r = resultados_q[nombre]
            if not isclose(r.cost, ref, rel_tol=1e-9, abs_tol=1e-9):
                raise AssertionError(
                    f"{nombre} no óptimo en consulta {qi} ({s}->{t}): {r.cost} vs {ref}"
                )
            filas.append(
                dict(
                    q=qi,
                    s=s,
                    t=t,
                    algo=nombre,
                    coste=r.cost,
                    expandidos=r.expanded,
                    relajadas=r.relaxed,
                    tiempo_ms=r.time_s * 1e3,
                    dist_recta_m=dist_recta,
                    n_nodos_ruta=len(r.path) if r.path else 0,
                )
            )

        if qi < spfa_queries:
            r_spfa = A.spfa(g, crit, s, t)
            if not isclose(r_spfa.cost, ref, rel_tol=1e-9, abs_tol=1e-9):
                raise AssertionError(
                    f"spfa no óptimo en consulta {qi} ({s}->{t}): {r_spfa.cost} vs {ref}"
                )
            filas.append(
                dict(
                    q=qi,
                    s=s,
                    t=t,
                    algo="spfa",
                    coste=r_spfa.cost,
                    expandidos=r_spfa.expanded,
                    relajadas=r_spfa.relaxed,
                    tiempo_ms=r_spfa.time_s * 1e3,
                    dist_recta_m=dist_recta,
                    n_nodos_ruta=len(r_spfa.path) if r_spfa.path else 0,
                )
            )

        if qi < bf_queries:
            r_bf = A.bellman_ford(g, crit, s, t)
            if not isclose(r_bf.cost, ref, rel_tol=1e-9, abs_tol=1e-9):
                raise AssertionError(
                    f"bellman_ford no óptimo en consulta {qi} ({s}->{t}): {r_bf.cost} vs {ref}"
                )
            filas.append(
                dict(
                    q=qi,
                    s=s,
                    t=t,
                    algo="bellman_ford",
                    coste=r_bf.cost,
                    expandidos=r_bf.expanded,
                    relajadas=r_bf.relaxed,
                    tiempo_ms=r_bf.time_s * 1e3,
                    dist_recta_m=dist_recta,
                    n_nodos_ruta=len(r_bf.path) if r_bf.path else 0,
                )
            )
            if progreso and g.n >= 40_000:
                print(f"   [BF] {qi + 1}/{bf_queries} ({r_bf.time_s:.1f} s)", flush=True)

        if G_nx is not None and qi < nx_queries:
            t0 = time.perf_counter()
            try:
                nx_cost = float(nx.dijkstra_path_length(G_nx, s, t, weight="weight"))
            except nx.NetworkXNoPath:
                nx_cost = math.inf
            dt_nx = time.perf_counter() - t0
            if not isclose(nx_cost, ref, rel_tol=1e-9, abs_tol=1e-9):
                raise AssertionError(
                    f"Divergencia con NetworkX en consulta {qi} ({s}->{t}): propio={ref} vs nx={nx_cost}"
                )
            nx_verificadas += 1
            filas.append(
                dict(
                    q=qi,
                    s=s,
                    t=t,
                    algo="networkx_dijkstra",
                    coste=nx_cost,
                    expandidos=np.nan,
                    relajadas=np.nan,
                    tiempo_ms=dt_nx * 1e3,
                    dist_recta_m=dist_recta,
                    n_nodos_ruta=np.nan,
                )
            )

        if progreso and (qi + 1) % 200 == 0:
            progreso(qi + 1, len(consultas))

    # Fase aislada de medición de memoria pico (KiB) sin contaminar tiempos.
    # tracemalloc ralentiza ~8-15x bucles largos en Python puro; en algoritmos O(n) como
    # bellman_ford basta 1 consulta (su memoria de arrays [inf]*n es independiente de s,t)
    # y se acotan spfa/networkx para evitar bloqueos en grafos de >50k nodos.
    mem_metodos: dict[str, Callable[[int, int], Any]] = dict(fast_metodos)
    if spfa_queries > 0:
        mem_metodos["spfa"] = lambda s, t: A.spfa(g, crit, s, t)
    if bf_queries > 0:
        mem_metodos["bellman_ford"] = lambda s, t: A.bellman_ford(g, crit, s, t)
    if G_nx is not None and nx_queries > 0:
        mem_metodos["networkx_dijkstra"] = lambda s, t: nx.dijkstra_path_length(G_nx, s, t, weight="weight")

    fast_mem_cap = min(mem_queries, 15 if g.n >= 40_000 else mem_queries)
    mem_limites = {
        **{k: fast_mem_cap for k in fast_metodos},
        "bellman_ford": 1 if bf_queries > 0 else 0,
        "spfa": min(mem_queries, spfa_queries, 3 if g.n >= 40_000 else 5),
        "networkx_dijkstra": min(mem_queries, nx_queries, 5 if g.n >= 40_000 else 10),
    }
    bf_pool = sorted(
        consultas[: min(bf_queries, len(consultas))],
        key=lambda st: haversine(g.lat[st[0]], g.lon[st[0]], g.lat[st[1]], g.lon[st[1]]),
    )
    memoria_pico_kib = medir_memoria_pico(
        mem_metodos,
        consultas[: min(mem_queries, len(consultas))],
        limites=mem_limites,
        consultas_por_metodo={"bellman_ford": bf_pool} if bf_pool else None,
        log=(lambda msg: print(msg, flush=True)) if progreso else None,
    )

    info: dict[str, Any] = {
        "alt_preproceso_s": alt.preprocess_s,
        "alt_memoria_kib": alt.memory_bytes() / 1024.0,
        "landmarks": alt.k,
        "nx_verificadas": nx_verificadas,
        "memoria_pico_kib": memoria_pico_kib,
    }
    return pd.DataFrame(filas), info


def resumen(df: pd.DataFrame, info: dict[str, Any]) -> pd.DataFrame:
    """Tabla resumen completa por algoritmo + test de Wilcoxon pareado frente a Dijkstra."""
    from scipy.stats import wilcoxon

    base = df[df.algo == "dijkstra"].set_index("q")
    presentes = set(df.algo.unique())
    orden_algos = [a for a in ALGO_ORDER if a in presentes] + [
        a for a in df.algo.unique() if a not in ALGO_ORDER
    ]
    mem_map: dict[str, float] = info.get("memoria_pico_kib", {})

    filas: list[dict[str, Any]] = []
    for algo in orden_algos:
        d = df[df.algo == algo].set_index("q")
        comunes = d.index.intersection(base.index)
        has_exp = d.expandidos.notna().any()
        has_rel = d.relajadas.notna().any()

        exp_pct = (
            100.0 * d.loc[comunes].expandidos.mean() / base.loc[comunes].expandidos.mean()
            if has_exp and len(comunes) > 0 and base.loc[comunes].expandidos.mean() > 0
            else np.nan
        )
        t_algo = d.loc[comunes].tiempo_ms.mean() if len(comunes) > 0 else np.nan
        t_base = base.loc[comunes].tiempo_ms.mean() if len(comunes) > 0 else np.nan
        acel = (t_base / t_algo) if (t_algo and t_algo > 0) else np.nan

        fila: dict[str, Any] = dict(
            algoritmo=algo,
            consultas=len(d),
            expandidos_media=d.expandidos.mean() if has_exp else np.nan,
            expandidos_mediana=d.expandidos.median() if has_exp else np.nan,
            expandidos_pct_dijkstra=exp_pct,
            relajadas_media=d.relajadas.mean() if has_rel else np.nan,
            relajadas_mediana=d.relajadas.median() if has_rel else np.nan,
            tiempo_ms_media=d.tiempo_ms.mean(),
            tiempo_ms_std=d.tiempo_ms.std(),
            tiempo_ms_mediana=d.tiempo_ms.median(),
            aceleracion_vs_dijkstra=acel,
            wilcoxon_p_tiempo=np.nan,
            memoria_pico_kib=mem_map.get(algo, np.nan),
            preproceso_s=info.get("alt_preproceso_s", np.nan) if algo == "astar_alt" else np.nan,
        )
        if algo != "dijkstra" and len(comunes) >= 10:
            try:
                fila["wilcoxon_p_tiempo"] = float(
                    wilcoxon(d.loc[comunes].tiempo_ms, base.loc[comunes].tiempo_ms).pvalue
                )
            except ValueError:
                fila["wilcoxon_p_tiempo"] = np.nan
        filas.append(fila)

    return pd.DataFrame(filas)


def _fmt_float(val: Any, decimals: int = 2) -> str:
    if val is None or (isinstance(val, float) and not math.isfinite(val)):
        return "—"
    return f"{float(val):.{decimals}f}"


def _fmt_pvalue(val: Any) -> str:
    if val is None or (isinstance(val, float) and not math.isfinite(val)):
        return "—"
    p = float(val)
    if p < 1e-16:
        return "< 1e-16"
    return f"{p:.2e}"


def formatear_tabla_resumen(res: pd.DataFrame) -> str:
    """Genera una tabla Markdown limpia con p-valores en notación científica."""
    display = pd.DataFrame(
        {
            "algoritmo": res["algoritmo"],
            "consultas": res["consultas"].astype(int),
            "expandidos_media": res["expandidos_media"].map(lambda x: _fmt_float(x, 1)),
            "expandidos_mediana": res["expandidos_mediana"].map(lambda x: _fmt_float(x, 1)),
            "expandidos_pct_dijkstra": res["expandidos_pct_dijkstra"].map(lambda x: _fmt_float(x, 2)),
            "relajadas_media": res["relajadas_media"].map(lambda x: _fmt_float(x, 1)),
            "relajadas_mediana": res["relajadas_mediana"].map(lambda x: _fmt_float(x, 1)),
            "tiempo_ms_media": res["tiempo_ms_media"].map(lambda x: _fmt_float(x, 3)),
            "tiempo_ms_std": res["tiempo_ms_std"].map(lambda x: _fmt_float(x, 3)),
            "tiempo_ms_mediana": res["tiempo_ms_mediana"].map(lambda x: _fmt_float(x, 3)),
            "aceleracion_vs_dijkstra": res["aceleracion_vs_dijkstra"].map(lambda x: _fmt_float(x, 3)),
            "wilcoxon_p_tiempo": res["wilcoxon_p_tiempo"].map(_fmt_pvalue),
            "memoria_pico_kib": res["memoria_pico_kib"].map(lambda x: _fmt_float(x, 1)),
            "preproceso_s": res["preproceso_s"].map(lambda x: _fmt_float(x, 3)),
        }
    )
    return display.to_markdown(index=False)
