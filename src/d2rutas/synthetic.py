"""Generador de grafos viarios sintéticos fuertemente conexos para pruebas unitarias y de humo."""
from __future__ import annotations

import random
from math import exp

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from .graph import RoadGraph, from_edges, haversine

HIGHWAYS: list[tuple[str, float]] = [
    ("residential", 30.0),
    ("tertiary", 50.0),
    ("secondary", 70.0),
    ("primary", 90.0),
    ("cycleway", 20.0),
]


def make_synthetic(
    n: int = 3000,
    k: int = 4,
    seed: int = 0,
    one_way_frac: float = 0.1,
    with_elevation: bool = True,
    network: str = "bike",
) -> RoadGraph:
    """Construye un grafo dirigido fuertemente conexo sobre coordenadas de Gran Canaria."""
    rng = random.Random(seed)
    nprng = np.random.default_rng(seed)
    lat = nprng.uniform(27.75, 28.17, n)
    lon = nprng.uniform(-15.85, -15.38, n)
    pts = np.column_stack([lat, lon * 0.88])
    _, nb = cKDTree(pts).query(pts, k=k + 1)
    pairs = {(min(i, j), max(i, j)) for i in range(n) for j in nb[i, 1:]}
    rows = [p[0] for p in pairs] + [p[1] for p in pairs]
    cols = [p[1] for p in pairs] + [p[0] for p in pairs]
    _, lab = connected_components(coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n)))
    keep = np.flatnonzero(lab == np.bincount(lab).argmax())
    remap = {int(old): new for new, old in enumerate(keep)}
    lat, lon = lat[keep], lon[keep]

    edges = []
    for a, b in sorted(pairs):
        if a not in remap or b not in remap:
            continue
        u, v = remap[a], remap[b]
        hw, sp = rng.choice(HIGHWAYS)
        L = haversine(float(lat[u]), float(lon[u]), float(lat[v]), float(lon[v])) * (1.0 + 0.3 * rng.random())
        edges.append((u, v, L, sp, hw, None))
        if rng.random() > one_way_frac:
            edges.append((v, u, L, sp, hw, None))

    g = from_edges(list(range(len(keep))), [float(x) for x in lat], [float(x) for x in lon], edges, network=network)
    g = _largest_scc(g)
    if with_elevation:
        elev = [
            1800.0 * exp(-(((la - 27.96) / 0.12) ** 2 + ((lo + 15.6) / 0.12) ** 2))
            for la, lo in zip(g.lat, g.lon)
        ]
        g.set_elevation(elev)
    return g


def _largest_scc(g: RoadGraph) -> RoadGraph:
    """Extrae la mayor componente fuertemente conexa preservando aristas paralelas."""
    adj = coo_matrix((np.ones(g.m), (g.tail, g.head)), shape=(g.n, g.n))
    _, lab = connected_components(adj, directed=True, connection="strong")
    keep = np.flatnonzero(lab == np.bincount(lab).argmax())
    remap = {int(o): i for i, o in enumerate(keep)}
    edges = [
        (remap[g.tail[e]], remap[g.head[e]], g.length[e], g.speed_kph[e], g.highway[e], g.geom[e])
        for e in range(g.m)
        if g.tail[e] in remap and g.head[e] in remap
    ]
    return from_edges(
        list(range(len(keep))),
        [g.lat[i] for i in keep],
        [g.lon[i] for i in keep],
        edges,
        network=g.network,
    )
