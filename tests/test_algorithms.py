"""Batería exhaustiva de pruebas (patrón AAA) para algoritmos, grafo, criterios y extensiones."""
from __future__ import annotations

import math
import random
from math import inf, isclose
from pathlib import Path
from unittest.mock import MagicMock, patch

import networkx as nx
import numpy as np
import pandas as pd
import pytest

from d2rutas import algorithms as A
from d2rutas import benchmark as B
from d2rutas import data as D
from d2rutas import viz
from d2rutas.criteria import (
    TimeDependentSpeedProfile,
    build_criteria,
    build_elevation_gain_criterion,
    make_criterion,
)
from d2rutas.graph import from_edges, haversine
from d2rutas.synthetic import make_synthetic


# ----------------------------------------------------------------------
# Helpers y fixtures
# ----------------------------------------------------------------------
def _to_nx(g, crit) -> nx.MultiDiGraph:
    G = nx.MultiDiGraph()
    G.add_nodes_from(range(g.n))
    for e in range(g.m):
        G.add_edge(g.tail[e], g.head[e], weight=crit.w[e])
    return G


def _queries(g, k: int = 25, seed: int = 3) -> list[tuple[int, int]]:
    rng = random.Random(seed)
    return [(rng.randrange(g.n), rng.randrange(g.n)) for _ in range(k)]


def _assert_valid_result(g, crit, res: A.Result, s: int, t: int) -> None:
    assert res.path is not None
    assert res.edge_path is not None
    assert res.path[0] == s and res.path[-1] == t
    assert len(res.edge_path) == len(res.path) - 1
    for e, (u, v) in zip(res.edge_path, zip(res.path[:-1], res.path[1:])):
        assert g.tail[e] == u and g.head[e] == v
    total = sum(crit.w[e] for e in res.edge_path)
    assert isclose(total, res.cost, rel_tol=1e-9, abs_tol=1e-9)


@pytest.fixture(scope="module")
def synthetic_networks():
    """Prepara grafos sintéticos con elevación para drive, bike y walk."""
    out = {}
    for idx, net in enumerate(("drive", "bike", "walk")):
        g = make_synthetic(n=450, seed=10 + idx, with_elevation=True, network=net)
        crits = build_criteria(g, net)
        nx_graphs = {name: _to_nx(g, c) for name, c in crits.items()}
        out[net] = (g, crits, nx_graphs)
    return out


# ----------------------------------------------------------------------
# 1. Coincidencia exacta con NetworkX en drive, bike y walk (con elevación)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("network", ["drive", "bike", "walk"])
def test_all_algorithms_match_networkx_across_networks(synthetic_networks, network):
    # Arrange
    g, crits, nx_graphs = synthetic_networks[network]
    queries = _queries(g, k=20, seed=7)

    # Act & Assert
    for cname, crit in crits.items():
        alt = A.ALT(g, crit, k=4, seed=0)
        for s, t in queries:
            ref = nx.dijkstra_path_length(nx_graphs[cname], s, t, weight="weight")
            results = [
                A.dijkstra(g, crit, s, t),
                A.astar_haversine(g, crit, s, t),
                A.astar_haversine(g, crit, s, t, factor=0.5, name="astar_h50"),
                A.astar_alt(g, crit, s, t, alt),
                A.bidirectional(g, crit, s, t),
            ]
            for r in results:
                assert isclose(r.cost, ref, rel_tol=1e-9, abs_tol=1e-9), (network, cname, r.algo, s, t)
                _assert_valid_result(g, crit, r, s, t)


def test_astar_expands_fewer_nodes_than_dijkstra(synthetic_networks):
    # Arrange
    g, crits, _ = synthetic_networks["bike"]
    crit = crits["esfuerzo_bici"]
    alt = A.ALT(g, crit, k=6, seed=1)
    queries = _queries(g, k=30, seed=5)

    # Act
    exp_d = sum(A.dijkstra(g, crit, s, t).expanded for s, t in queries)
    exp_h = sum(A.astar_haversine(g, crit, s, t).expanded for s, t in queries)
    exp_alt = sum(A.astar_alt(g, crit, s, t, alt).expanded for s, t in queries)

    # Assert
    assert exp_h < exp_d
    assert exp_alt < exp_h


# ----------------------------------------------------------------------
# 2. Preservación de aristas paralelas (más corta != más rápida != preferida bici)
# ----------------------------------------------------------------------
def test_parallel_edges_choose_optimal_edge_per_criterion():
    # Arrange: 2 nodos conectados por 3 aristas paralelas (0 -> 1)
    #   e_short_slow_trunk : 100 m, 20 km/h (18.0 s), trunk (penalización 3.0 -> 300)
    #   e_mid_fast_primary : 120 m, 90 km/h ( 4.8 s), primary (penalización 2.0 -> 240)
    #   e_long_cycleway    : 140 m, 18 km/h (28.0 s), cycleway (penalización 1.0 -> 140)
    lat = [28.1000, 28.1008]
    lon = [-15.4300, -15.4300]
    geom_short = [(28.1000, -15.4300), (28.1008, -15.4300)]
    geom_fast = [(28.1000, -15.4300), (28.1004, -15.4295), (28.1008, -15.4300)]
    geom_cycle = [(28.1000, -15.4300), (28.1004, -15.4305), (28.1008, -15.4300)]
    edges = [
        (0, 1, 100.0, 20.0, "trunk", geom_short),
        (0, 1, 120.0, 90.0, "primary", geom_fast),
        (0, 1, 140.0, 18.0, "cycleway", geom_cycle),
        (1, 0, 100.0, 30.0, "residential", None),
    ]
    g_drive = from_edges([0, 1], lat, lon, edges, network="drive")
    g_bike = from_edges([0, 1], lat, lon, edges, network="bike")

    crits_drive = build_criteria(g_drive, "drive")
    crits_bike = build_criteria(g_bike, "bike")

    # Act & Assert: se preservan las 4 aristas dirigidas (3 paralelas 0->1 + 1 inversa)
    assert g_drive.m == 4
    assert len(g_drive.edges_between(0, 1)) == 3

    # Distancia: debe elegir 100 m
    for fn in (A.dijkstra, A.astar_haversine, A.bidirectional, A.bellman_ford, A.spfa):
        r = fn(g_drive, crits_drive["distancia"], 0, 1)
        assert isclose(r.cost, 100.0, rel_tol=1e-9)
        _assert_valid_result(g_drive, crits_drive["distancia"], r, 0, 1)
        assert g_drive.path_coords(r.path, edge_path=r.edge_path) == geom_short

    # Tiempo (drive): debe elegir la arista de 120 m a 90 km/h (4.8 s), NO la de 100 m (18 s)
    expected_time = 120.0 / (90.0 / 3.6)
    alt_t = A.ALT(g_drive, crits_drive["tiempo"], k=2, seed=0)
    for r in (
        A.dijkstra(g_drive, crits_drive["tiempo"], 0, 1),
        A.astar_haversine(g_drive, crits_drive["tiempo"], 0, 1),
        A.astar_alt(g_drive, crits_drive["tiempo"], 0, 1, alt_t),
        A.bidirectional(g_drive, crits_drive["tiempo"], 0, 1),
        A.bellman_ford(g_drive, crits_drive["tiempo"], 0, 1),
        A.spfa(g_drive, crits_drive["tiempo"], 0, 1),
    ):
        assert isclose(r.cost, expected_time, rel_tol=1e-9)
        _assert_valid_result(g_drive, crits_drive["tiempo"], r, 0, 1)
        assert g_drive.path_coords(r.path, edge_path=r.edge_path) == geom_fast
        st = g_drive.path_stats(r.path, crit=crits_drive["tiempo"], edge_path=r.edge_path)
        assert isclose(st["longitud_m"], 120.0, rel_tol=1e-9)
        assert isclose(st["tiempo_s"], expected_time, rel_tol=1e-9)

    # Preferencia bici: debe elegir cycleway de 140 m (coste 140), NO trunk 100 m (300) ni primary 120 m (240)
    for fn in (A.dijkstra, A.astar_haversine, A.bidirectional, A.bellman_ford, A.spfa):
        r = fn(g_bike, crits_bike["preferencia_vias_bici"], 0, 1)
        assert isclose(r.cost, 140.0, rel_tol=1e-9)
        _assert_valid_result(g_bike, crits_bike["preferencia_vias_bici"], r, 0, 1)
        assert g_bike.path_coords(r.path, edge_path=r.edge_path) == geom_cycle


# ----------------------------------------------------------------------
# 3. Casos borde: s == t, nodos inalcanzables, haversine extremo, speed <= 0
# ----------------------------------------------------------------------
def test_same_node_consistency_across_all_algorithms(synthetic_networks):
    # Arrange
    g, crits, _ = synthetic_networks["drive"]
    crit = crits["distancia"]
    alt = A.ALT(g, crit, k=3, seed=0)
    profile = TimeDependentSpeedProfile()
    node = 5

    # Act
    results = [
        A.dijkstra(g, crit, node, node, trace=True),
        A.astar_haversine(g, crit, node, node, trace=True),
        A.astar_alt(g, crit, node, node, alt, trace=True),
        A.bidirectional(g, crit, node, node, trace=True),
        A.bellman_ford(g, crit, node, node),
        A.spfa(g, crit, node, node, trace=True),
        A.time_dependent_dijkstra(g, profile, node, node, 28800.0, trace=True),
    ]

    # Assert
    for r in results:
        assert r.cost == 0.0, r.algo
        assert r.path == [node], r.algo
        assert r.edge_path == [], r.algo
        assert r.expanded == 1, r.algo
        if r.algo != "bellman_ford":
            assert r.trace == [node], r.algo


def test_unreachable_nodes_handled_cleanly_without_nan():
    # Arrange: dos componentes desconectadas {0, 1} y {2, 3}
    lat = [28.00, 28.01, 28.10, 28.11]
    lon = [-15.50, -15.50, -15.40, -15.40]
    edges = [
        (0, 1, 1200.0, 50.0, "primary", None),
        (1, 0, 1200.0, 50.0, "primary", None),
        (2, 3, 1200.0, 50.0, "primary", None),
        (3, 2, 1200.0, 50.0, "primary", None),
    ]
    g = from_edges([0, 1, 2, 3], lat, lon, edges, network="drive")
    crits = build_criteria(g, "drive")
    crit = crits["distancia"]
    alt = A.ALT(g, crit, k=2, seed=0)
    profile = TimeDependentSpeedProfile()

    # Act
    results = [
        A.dijkstra(g, crit, 0, 3),
        A.astar_haversine(g, crit, 0, 3),
        A.astar_alt(g, crit, 0, 3, alt),
        A.bidirectional(g, crit, 0, 3),
        A.bellman_ford(g, crit, 0, 3),
        A.spfa(g, crit, 0, 3),
        A.time_dependent_dijkstra(g, profile, 0, 3, 28800.0),
    ]
    pareto_res = A.biobjective_dijkstra(g, crits["distancia"], crits["tiempo"], 0, 3)
    scalar_res = A.pareto_scalarization(g, crits["distancia"], crits["tiempo"], 0, 3)

    # Assert
    h_fn = alt.heuristic(3)
    assert math.isfinite(h_fn(0)) and h_fn(0) >= 0.0
    for r in results:
        assert r.cost == inf, r.algo
        assert r.path is None, r.algo
        assert r.edge_path is None, r.algo
    assert pareto_res.solutions == []
    assert scalar_res == []


def test_haversine_numerical_stability_and_invalid_speed():
    # Arrange & Act & Assert: puntos idénticos y antípodas no lanzan ValueError
    assert haversine(28.1, -15.4, 28.1, -15.4) == 0.0
    antipodal = haversine(0.0, 0.0, 0.0, 180.0)
    assert math.isfinite(antipodal) and antipodal > 20_000_000.0

    # Velocidad nula o negativa debe fallar explícitamente
    with pytest.raises(ValueError, match="Velocidad"):
        from_edges([0, 1], [28.0, 28.1], [-15.5, -15.5], [(0, 1, 100.0, 0.0, "residential", None)])


# ----------------------------------------------------------------------
# 4. Detección de ciclos negativos en Bellman-Ford y SPFA
# ----------------------------------------------------------------------
def test_bellman_ford_and_spfa_detect_negative_cycle():
    # Arrange: 0 -> 1 (1), 1 -> 2 (-3), 2 -> 1 (1) forma ciclo negativo 1 <-> 2 de peso -2
    lat = [28.0, 28.01, 28.02, 28.03]
    lon = [-15.5, -15.5, -15.5, -15.5]
    edges = [
        (0, 1, 10.0, 30.0, "residential", None),
        (1, 2, 10.0, 30.0, "residential", None),
        (2, 1, 10.0, 30.0, "residential", None),
        (2, 3, 10.0, 30.0, "residential", None),
    ]
    g = from_edges([0, 1, 2, 3], lat, lon, edges, network="drive")
    neg_crit = make_criterion(g, "neg_test", [1.0, -3.0, 1.0, 2.0], 0.0, "Pesos con ciclo negativo")

    # Act & Assert
    with pytest.raises(ValueError, match="Ciclo negativo"):
        A.bellman_ford(g, neg_crit, 0, 3)
    with pytest.raises(ValueError, match="Ciclo negativo"):
        A.spfa(g, neg_crit, 0, 3)


# ----------------------------------------------------------------------
# 5. ALT en grafo dirigido asimétrico (admisibilidad, consistencia y exactitud)
# ----------------------------------------------------------------------
def test_alt_admissible_consistent_and_exact_on_asymmetric_directed_graph():
    # Arrange: grafo fuertemente conexo muy asimétrico (ida muy barata, vuelta muy cara)
    lat = [28.00, 28.01, 28.02, 28.03, 28.04, 28.05]
    lon = [-15.50, -15.49, -15.48, -15.47, -15.46, -15.45]
    edges = [
        (0, 1, 10.0, 50.0, "primary", None),
        (1, 2, 10.0, 50.0, "primary", None),
        (2, 3, 10.0, 50.0, "primary", None),
        (3, 4, 10.0, 50.0, "primary", None),
        (4, 5, 10.0, 50.0, "primary", None),
        (5, 0, 5000.0, 50.0, "primary", None),  # retorno muy largo
        (5, 3, 800.0, 50.0, "secondary", None),
        (3, 1, 900.0, 50.0, "secondary", None),
        (2, 0, 700.0, 50.0, "secondary", None),
    ]
    g = from_edges(list(range(6)), lat, lon, edges, network="drive")
    crit = build_criteria(g, "drive")["distancia"]
    alt = A.ALT(g, crit, k=3, seed=42)
    G_nx = _to_nx(g, crit)

    # Act & Assert: verifica admisibilidad h(v) <= d*(v, t), consistencia y coste exacto
    for t in range(g.n):
        h = alt.heuristic(t)
        assert isclose(h(t), 0.0, abs_tol=1e-12)
        for v in range(g.n):
            true_vt = nx.dijkstra_path_length(G_nx, v, t, weight="weight")
            assert h(v) <= true_vt + 1e-9, f"Heurística no admisible: h({v}->{t})={h(v)} > {true_vt}"
        for e in range(g.m):
            u, v = g.tail[e], g.head[e]
            assert h(u) <= crit.w[e] + h(v) + 1e-9, "Heurística ALT no consistente"
        for s in range(g.n):
            r = A.astar_alt(g, crit, s, t, alt)
            ref = nx.dijkstra_path_length(G_nx, s, t, weight="weight")
            assert isclose(r.cost, ref, rel_tol=1e-9, abs_tol=1e-9)
            _assert_valid_result(g, crit, r, s, t)


# ----------------------------------------------------------------------
# 6. Consistencia entre SPFA, Bellman-Ford y Dijkstra
# ----------------------------------------------------------------------
def test_spfa_and_bellman_ford_match_dijkstra_and_networkx(synthetic_networks):
    # Arrange
    g, crits, nx_graphs = synthetic_networks["bike"]
    crit = crits["esfuerzo_bici"]
    queries = _queries(g, k=5, seed=9)

    # Act & Assert
    for s, t in queries:
        r_d = A.dijkstra(g, crit, s, t)
        r_bf = A.bellman_ford(g, crit, s, t)
        r_spfa = A.spfa(g, crit, s, t)
        ref = nx.dijkstra_path_length(nx_graphs["esfuerzo_bici"], s, t, weight="weight")

        assert isclose(r_bf.cost, ref, rel_tol=1e-9, abs_tol=1e-9)
        assert isclose(r_spfa.cost, ref, rel_tol=1e-9, abs_tol=1e-9)
        assert isclose(r_bf.cost, r_d.cost, rel_tol=1e-9, abs_tol=1e-9)
        _assert_valid_result(g, crit, r_bf, s, t)
        _assert_valid_result(g, crit, r_spfa, s, t)
        assert r_bf.expanded > 0 and r_spfa.expanded > 0


# ----------------------------------------------------------------------
# 7. Optimización multicriterio (Pareto: escalarización vs. Martins exacto)
# ----------------------------------------------------------------------
def test_biobjective_dijkstra_finds_nonsupported_pareto_solution():
    # Arrange: 3 caminos de 0 a 1 con costes (c1, c2):
    #   A = (1, 10)  [soportado]
    #   B = (6,  6)  [NO soportado: está por encima del segmento A-C que en c1=6 vale c2=5.0 -> wait:
    #                 para ser NO soportado pero Pareto-óptimo, B=(6, 6) debe quedar en el interior
    #                 de la envolvente convexa: en c1=6, el segmento de (1,10) a (10,1) vale y=5,
    #                 y (6,6) > 5 NO está dominado por (1,10) ni por (10,1)!]
    #   C = (10, 1)  [soportado]
    #   D = (7,  8)  [dominado por B=(6, 6)]
    lat = [28.0, 28.01]
    lon = [-15.5, -15.5]
    edges = [
        (0, 1, 1.0, 30.0, "residential", None),
        (0, 1, 6.0, 30.0, "residential", None),
        (0, 1, 10.0, 30.0, "residential", None),
        (0, 1, 7.0, 30.0, "residential", None),
    ]
    g = from_edges([0, 1], lat, lon, edges, network="bike")
    # Orden tras sort por longitud: e0=1.0, e1=6.0, e2=7.0, e3=10.0
    c1 = make_criterion(g, "obj1", [1.0, 6.0, 7.0, 10.0], 0.0, "Obj 1")
    c2 = make_criterion(g, "obj2", [10.0, 6.0, 8.0, 1.0], 0.0, "Obj 2")

    # Act
    scalar_sols = A.pareto_scalarization(g, c1, c2, 0, 1)
    exact_res = A.biobjective_dijkstra(g, c1, c2, 0, 1)

    # Assert: la escalarización lineal solo encuentra A=(1,10) y C=(10,1);
    # Martins exacto encuentra además B=(6,6) y descarta D=(7,8).
    scalar_pts = [(round(s.cost1, 6), round(s.cost2, 6)) for s in scalar_sols]
    exact_pts = [(round(s.cost1, 6), round(s.cost2, 6)) for s in exact_res.solutions]
    assert scalar_pts == [(1.0, 10.0), (10.0, 1.0)]
    assert exact_pts == [(1.0, 10.0), (6.0, 6.0), (10.0, 1.0)]
    assert not exact_res.truncated


def test_pareto_on_synthetic_elevation_graph_is_nondominated(synthetic_networks):
    # Arrange
    g, crits, _ = synthetic_networks["bike"]
    c_dist = crits["distancia"]
    c_desn = build_elevation_gain_criterion(g)
    s, t = 0, g.n - 1

    # Act
    scalar_sols = A.pareto_scalarization(g, c_dist, c_desn, s, t)
    exact_res = A.biobjective_dijkstra(g, c_dist, c_desn, s, t, max_labels=50_000)
    exact_sols = exact_res.solutions

    # Assert: frente no vacío, estrictamente ordenado y mutuamente no dominado
    assert len(exact_sols) >= 1
    assert len(scalar_sols) >= 1
    for a, b in zip(exact_sols[:-1], exact_sols[1:]):
        assert a.cost1 < b.cost1 - 1e-9
        assert a.cost2 > b.cost2 + 1e-9

    # Toda solución de escalarización debe ser igualada o dominada por el frente exacto
    for sc in scalar_sols:
        assert any(
            ex.cost1 <= sc.cost1 + 1e-6 and ex.cost2 <= sc.cost2 + 1e-6
            for ex in exact_sols
        )

    # Verifica corte limpio por timeout_s=0.0
    timed_res = A.biobjective_dijkstra(g, c_dist, c_desn, s, t, timeout_s=0.0)
    assert timed_res.truncated is True
    assert timed_res.trunc_reason == "timeout"


# ----------------------------------------------------------------------
# 8. Tráfico dependiente de la hora (propiedad FIFO y cambio valle vs. punta)
# ----------------------------------------------------------------------
def test_time_dependent_profile_satisfies_fifo_and_changes_route_in_rush_hour():
    # Arrange: 2 rutas entre 0 y 2:
    #   Ruta autopista (0 -> 1 -> 2): 10 km total, motorway 120 km/h
    #     - Valle (03:00, factor 1.00): 10 km / 120 km/h = 300 s (5.0 min)
    #     - Punta (08:30, factor 0.42): 10 km / 50.4 km/h = 714.3 s (11.9 min)
    #   Ruta alternativa urbana (0 -> 3 -> 2): 8 km total, secondary 80 km/h -> espera:
    #     - Valle (03:00, factor 1.00): 8 km / 80 km/h = 360 s (6.0 min > 5.0 min autopista)
    #     - Punta (08:30, factor 0.55): 8 km / 44 km/h = 654.5 s (10.9 min < 11.9 min autopista!)
    lat = [28.00, 28.04, 28.08, 28.04]
    lon = [-15.50, -15.48, -15.50, -15.52]
    edges = [
        (0, 1, 5000.0, 120.0, "motorway", None),
        (1, 2, 5000.0, 120.0, "motorway", None),
        (0, 3, 4000.0, 80.0, "secondary", None),
        (3, 2, 4000.0, 80.0, "secondary", None),
    ]
    g = from_edges([0, 1, 2, 3], lat, lon, edges, network="drive")
    profile = TimeDependentSpeedProfile()

    # Act
    fifo_ok = profile.verify_fifo(g)
    r_valle = A.time_dependent_dijkstra(g, profile, 0, 2, departure_time_s=3.0 * 3600.0)
    r_punta = A.time_dependent_dijkstra(g, profile, 0, 2, departure_time_s=8.5 * 3600.0)
    # Comprueba cruce exacto de frontera horaria 08:59:59 -> 09:00:01 (donde velocidad sube)
    arr_before = profile.arrival_time_s(g, 0, 9.0 * 3600.0 - 1.0)
    arr_after = profile.arrival_time_s(g, 0, 9.0 * 3600.0 + 1.0)

    # Assert
    assert fifo_ok is True
    assert arr_before < arr_after  # FIFO estricto al despejarse la congestión
    assert r_valle.path == [0, 1, 2]
    assert r_punta.path == [0, 3, 2]
    assert r_punta.cost > r_valle.cost
    assert isclose(r_valle.cost, 300.0, rel_tol=1e-6)


# ----------------------------------------------------------------------
# 9. Pruebas de integración ligeras: elevación raster/checkpointing, benchmark y viz
# ----------------------------------------------------------------------
def test_elevaciones_raster_filters_nodata_and_nan(tmp_path: Path):
    # Arrange: GeoTIFF sintético 3x3 con un píxel NaN y un píxel nodata (-9999)
    from affine import Affine
    import rasterio

    tif_path = tmp_path / "test_dem.tif"
    data = np.array(
        [
            [100.0, np.nan, 200.0],
            [120.0, 150.0, -9999.0],
            [110.0, 130.0, 140.0],
        ],
        dtype=np.float32,
    )
    transform = Affine(0.001, 0.0, -15.6, 0.0, -0.001, 28.2)
    with rasterio.open(
        tif_path,
        "w",
        driver="GTiff",
        height=3,
        width=3,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=transform,
        nodata=-9999.0,
    ) as dst:
        dst.write(data, 1)

    lats = [28.1995, 28.1995, 28.1985]  # fila 0 col 0 (100), fila 0 col 1 (NaN), fila 1 col 2 (-9999)
    lons = [-15.5995, -15.5985, -15.5975]

    # Act
    elevs = D.elevaciones_raster(lats, lons, tif_path)

    # Assert
    assert len(elevs) == 3
    assert all(math.isfinite(z) for z in elevs)
    assert isclose(elevs[0], 100.0, abs_tol=1e-3)
    assert elevs[1] != -9999.0 and elevs[2] != -9999.0


def test_opentopodata_incremental_checkpoint_resumes(tmp_path: Path):
    # Arrange: 4 puntos con lote=2; el primer intento falla en lote 2 y el segundo reanuda desde lote 2
    cache_file = tmp_path / "elev_test.json"
    lats = [28.0, 28.01, 28.02, 28.03]
    lons = [-15.5, -15.5, -15.5, -15.5]

    resp_ok_1 = MagicMock(status_code=200)
    resp_ok_1.json.return_value = {"results": [{"elevation": 10.0}, {"elevation": 20.0}]}
    resp_fail = MagicMock(status_code=429)
    resp_ok_2 = MagicMock(status_code=200)
    resp_ok_2.json.return_value = {"results": [{"elevation": 30.0}, {"elevation": 40.0}]}

    # Act 1: falla en el 2º lote pero guarda el 1º en disco
    with patch("requests.get", side_effect=[resp_ok_1, resp_fail, resp_fail]), patch("time.sleep"):
        with pytest.raises(RuntimeError, match="progreso guardado: 2/4"):
            D.elevaciones_opentopodata(lats, lons, cache_file, lote=2, pausa=0.0, max_reintentos=2)

    assert cache_file.exists()

    # Act 2: reanuda haciendo SOLO 1 petición (para el 2º lote)
    with patch("requests.get", side_effect=[resp_ok_2]) as mock_get, patch("time.sleep"):
        elevs = D.elevaciones_opentopodata(lats, lons, cache_file, lote=2, pausa=0.0, max_reintentos=2)

    # Assert
    assert elevs == [10.0, 20.0, 30.0, 40.0]
    assert mock_get.call_count == 1


def test_benchmark_and_visualizations_end_to_end(synthetic_networks, tmp_path: Path):
    # Arrange
    g, crits, _ = synthetic_networks["bike"]
    crit = crits["distancia"]

    # Act
    df, info = B.ejecutar(
        g,
        crit,
        n_queries=12,
        bf_queries=10,
        spfa_queries=10,
        nx_queries=10,
        mem_queries=5,
        k_landmarks=4,
        seed=42,
    )
    res = B.resumen(df, info)
    md_table = B.formatear_tabla_resumen(res)

    viz.figuras_benchmark(df, tmp_path / "bike_dist", info=info)
    alt = A.ALT(g, crit, k=4, seed=42)
    s, t = 0, g.n - 1
    r_d = A.dijkstra(g, crit, s, t, trace=True)
    r_alt = A.astar_alt(g, crit, s, t, alt, trace=True)
    html_path = tmp_path / "map_test.html"
    viz.mapa_rutas(
        g,
        s,
        t,
        rutas={"distancia": r_d.path or []},
        salida=html_path,
        exploracion={"dijkstra": r_d.trace or [], "astar_alt": r_alt.trace or []},
        edge_paths={"distancia": r_d.edge_path or []},
        criteria_map={"distancia": crit},
        titulo="Test Map",
    )

    # Act: también comprueba figuras Pareto, tráfico horario y mapa sin elevación
    c_desn = build_elevation_gain_criterion(g)
    sc_sols = A.pareto_scalarization(g, crit, c_desn, s, t)
    ex_res = A.biobjective_dijkstra(g, crit, c_desn, s, t, max_labels=30_000)
    pareto_png = tmp_path / "pareto_test.png"
    viz.figura_pareto(sc_sols, ex_res.solutions, "Distancia (m)", "Desnivel+ (m)", pareto_png)

    df_traf = pd.DataFrame(
        [dict(caso="Caso A", tiempo_valle_min=10.0, tiempo_punta_min=16.5, incremento_pct=65.0, cambia_ruta=True)]
    )
    df_24h = pd.DataFrame([dict(caso="Caso A", hora=h, tiempo_min=10.0 + (h % 6)) for h in range(24)])
    traf_png = tmp_path / "trafico_test.png"
    viz.figura_trafico_horario(df_traf, df_24h, traf_png)

    # Assert
    assert info["nx_verificadas"] == 10
    assert "networkx_dijkstra" in set(res["algoritmo"])
    assert "spfa" in set(res["algoritmo"])
    assert "relajadas_media" in res.columns and "memoria_pico_kib" in res.columns
    assert "nan" not in md_table.lower()
    assert (tmp_path / "bike_dist_expandidos.png").exists()
    assert (tmp_path / "bike_dist_tiempo_vs_distancia.png").exists()
    assert (tmp_path / "bike_dist_alt_amortizacion.png").exists()
    assert pareto_png.exists() and traf_png.exists()
    assert html_path.exists()
    html_text = html_path.read_text(encoding="utf-8")
    assert "nan m" not in html_text.lower()
    assert "astar_alt" in html_text
    assert '"preferCanvas": true' in html_text

    # Verifica path_stats realista en walk (Tobler) y bike (bici_kph) frente a plano
    g_walk, crits_walk, _ = synthetic_networks["walk"]
    r_walk = A.dijkstra(g_walk, crits_walk["tiempo_pie_tobler"], 0, g_walk.n - 1)
    st_walk = g_walk.path_stats(r_walk.path, crit=crits_walk["tiempo_pie_tobler"], edge_path=r_walk.edge_path)
    assert isclose(st_walk["tiempo_s"], r_walk.cost, rel_tol=1e-9)

    r_bike = A.dijkstra(g, crits["tiempo_bici"], s, t)
    st_bike = g.path_stats(r_bike.path, crit=crits["tiempo_bici"], edge_path=r_bike.edge_path)
    assert isclose(st_bike["tiempo_s"], r_bike.cost, rel_tol=1e-9)
