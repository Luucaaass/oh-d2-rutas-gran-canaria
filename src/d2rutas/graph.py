"""Estructura de grafo viario dirigido en formato CSR con soporte para aristas paralelas."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import asin, cos, isfinite, radians, sin, sqrt
from typing import Any, Optional, Sequence

R_TIERRA: float = 6371008.8  # metros (radio medio WGS84)
DEFAULT_CLAMP_GRADE: float = 0.35
KMH_PER_MPS: float = 3.6


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia ortodrómica en metros entre dos puntos en grados decimales."""
    p1, p2 = radians(lat1), radians(lat2)
    dphi = p2 - p1
    dl = radians(lon2) - radians(lon1)
    a = sin(dphi / 2.0) ** 2 + cos(p1) * cos(p2) * sin(dl / 2.0) ** 2
    a = min(1.0, max(0.0, a))
    return 2.0 * R_TIERRA * asin(sqrt(a))


def format_elevation_gain(desnivel_pos_m: Optional[float]) -> str:
    """Formatea un desnivel acumulado evitando imprimir 'nan m'."""
    if desnivel_pos_m is None or not isfinite(desnivel_pos_m):
        return "N/D"
    return f"{desnivel_pos_m:.0f} m"


@dataclass
class RoadGraph:
    """Grafo viario dirigido (multigrafo) en representación CSR directa e inversa."""

    n: int
    node_ids: list[Any]
    lat: list[float]
    lon: list[float]
    # CSR hacia delante (conserva todas las aristas paralelas; excluye autolazos u == v)
    ptr: list[int]
    head: list[int]
    tail: list[int]
    length: list[float]
    speed_kph: list[float]
    highway: list[str]
    geom: list[Optional[list[tuple[float, float]]]]

    # CSR hacia atrás
    rptr: list[int] = field(default_factory=list)
    rhead: list[int] = field(default_factory=list)
    rperm: list[int] = field(default_factory=list)  # índice de arista directa de cada arista inversa

    # Valores trigonométricos derivados
    latr: list[float] = field(default_factory=list)
    lonr: list[float] = field(default_factory=list)
    cosl: list[float] = field(default_factory=list)

    # Elevación (opcional) y metadatos de red
    elev: Optional[list[float]] = None
    grade: Optional[list[float]] = None  # pendiente con signo (subida > 0) por arista
    network: str = "drive"

    @property
    def m(self) -> int:
        return len(self.head)

    def set_elevation(self, elev: Sequence[float], clamp: float = DEFAULT_CLAMP_GRADE) -> None:
        """Asigna elevaciones nodales (m) y calcula pendientes recortadas a [-clamp, clamp]."""
        if len(elev) != self.n:
            raise ValueError(f"Se esperaban {self.n} elevaciones, recibidas {len(elev)}")
        clean_elev = [float(z) for z in elev]
        if any(not isfinite(z) for z in clean_elev):
            raise ValueError("Las elevaciones contienen valores no finitos (NaN/inf)")
        self.elev = clean_elev
        grades: list[float] = []
        for e in range(self.m):
            L = self.length[e]
            if L <= 0.0:
                grades.append(0.0)
                continue
            slope = (clean_elev[self.head[e]] - clean_elev[self.tail[e]]) / L
            grades.append(max(-clamp, min(clamp, slope)))
        self.grade = grades

    def edges_between(self, u: int, v: int) -> list[int]:
        """Devuelve todos los índices de arista dirigidos de u a v (soporta paralelas)."""
        return [e for e in range(self.ptr[u], self.ptr[u + 1]) if self.head[e] == v]

    def best_edge(self, u: int, v: int, crit: Any = None) -> int:
        """Devuelve la arista (u, v) de menor coste según `crit` (o menor longitud si crit=None)."""
        weights = crit.w if crit is not None else self.length
        best_e = -1
        best_w = float("inf")
        for e in range(self.ptr[u], self.ptr[u + 1]):
            if self.head[e] == v:
                we = weights[e]
                if we < best_w:
                    best_w = we
                    best_e = e
        if best_e < 0:
            raise KeyError(f"No existe arista dirigida ({u}, {v})")
        return best_e

    def resolve_edge_path(
        self,
        path: Optional[list[int]],
        crit: Any = None,
        edge_path: Optional[list[int]] = None,
    ) -> list[int]:
        """Resuelve la secuencia exacta de aristas de una ruta."""
        if edge_path is not None:
            return edge_path
        if not path or len(path) < 2:
            return []
        return [self.best_edge(u, v, crit=crit) for u, v in zip(path[:-1], path[1:])]

    def nearest_node(self, lat: float, lon: float) -> int:
        """Devuelve el nodo más cercano por distancia ortodrómica."""
        if self.n == 0:
            raise ValueError("El grafo está vacío")
        best = float("inf")
        best_idx = 0
        for i in range(self.n):
            d = haversine(lat, lon, self.lat[i], self.lon[i])
            if d < best:
                best = d
                best_idx = i
        return best_idx

    def _edge_speed_kph(self, edge_idx: int, crit: Any = None, network: Optional[str] = None) -> float:
        """Velocidad realista (km/h) de la arista según red, criterio y pendiente."""
        net = network or self.network
        crit_name = getattr(crit, "name", "") if crit is not None else ""
        if self.grade is not None:
            if net == "walk" or crit_name == "tiempo_pie_tobler":
                from .criteria import tobler_kph

                return tobler_kph(self.grade[edge_idx])
            if net == "bike" or crit_name in ("tiempo_bici", "esfuerzo_bici", "preferencia_vias_bici"):
                from .criteria import bici_kph

                return bici_kph(self.grade[edge_idx])
        return self.speed_kph[edge_idx]

    def path_stats(
        self,
        path: Optional[list[int]],
        crit: Any = None,
        edge_path: Optional[list[int]] = None,
        network: Optional[str] = None,
    ) -> dict[str, Optional[float]]:
        """Calcula longitud (m), tiempo realista (s) y desnivel positivo acumulado (m)."""
        if not path:
            return {"longitud_m": 0.0, "tiempo_s": 0.0, "desnivel_pos_m": None}
        edges = self.resolve_edge_path(path, crit=crit, edge_path=edge_path)
        total_len = 0.0
        total_time = 0.0
        asc = 0.0
        for e in edges:
            L = self.length[e]
            v_kph = self._edge_speed_kph(e, crit=crit, network=network)
            total_len += L
            total_time += L / (v_kph / KMH_PER_MPS)
            if self.elev is not None:
                asc += max(0.0, self.elev[self.head[e]] - self.elev[self.tail[e]])
        return {
            "longitud_m": total_len,
            "tiempo_s": total_time,
            "desnivel_pos_m": asc if self.elev is not None else None,
        }

    def path_coords(
        self,
        path: Optional[list[int]],
        crit: Any = None,
        edge_path: Optional[list[int]] = None,
    ) -> list[tuple[float, float]]:
        """Devuelve la polilínea (lat, lon) de la ruta respetando geometrías de aristas paralelas."""
        if not path:
            return []
        if len(path) == 1:
            u = path[0]
            return [(self.lat[u], self.lon[u])]
        edges = self.resolve_edge_path(path, crit=crit, edge_path=edge_path)
        pts: list[tuple[float, float]] = []
        for e in edges:
            u, v = self.tail[e], self.head[e]
            gm = self.geom[e]
            seg = gm if gm else [(self.lat[u], self.lon[u]), (self.lat[v], self.lon[v])]
            pts.extend(seg if not pts else seg[1:])
        return pts


def from_edges(
    node_ids: Sequence[Any],
    lat: Sequence[float],
    lon: Sequence[float],
    edges: Sequence[tuple[int, int, float, float, str, Optional[list[tuple[float, float]]]]],
    network: str = "drive",
) -> RoadGraph:
    """Construye un RoadGraph CSR conservando todas las aristas paralelas (sin autolazos)."""
    n = len(node_ids)
    if len(lat) != n or len(lon) != n:
        raise ValueError("node_ids, lat y lon deben tener la misma longitud")

    clean_edges: list[tuple[int, int, float, float, str, Optional[list[tuple[float, float]]]]] = []
    for u, v, L, sp, hw, gm in edges:
        if u == v:
            continue
        Lf = float(L)
        spf = float(sp)
        if not isfinite(Lf) or Lf < 0.0:
            raise ValueError(f"Longitud de arista inválida ({u}->{v}): {L}")
        if not isfinite(spf) or spf <= 0.0:
            raise ValueError(f"Velocidad de arista debe ser > 0 ({u}->{v}): {sp}")
        clean_edges.append((int(u), int(v), Lf, spf, str(hw), gm))

    # Orden determinista por (origen, destino, longitud, velocidad, tipo de vía)
    clean_edges.sort(key=lambda item: (item[0], item[1], item[2], item[3], item[4]))

    ptr = [0] * (n + 1)
    head: list[int] = []
    tail: list[int] = []
    length: list[float] = []
    speed: list[float] = []
    hwy: list[str] = []
    geom: list[Optional[list[tuple[float, float]]]] = []

    for u, v, Lf, spf, hw, gm in clean_edges:
        ptr[u + 1] += 1
        head.append(v)
        tail.append(u)
        length.append(Lf)
        speed.append(spf)
        hwy.append(hw)
        geom.append(gm)
    for i in range(n):
        ptr[i + 1] += ptr[i]

    # Grafo inverso CSR (preserva mapeo exacto 1-a-1 con aristas paralelas vía rperm)
    m = len(head)
    order = sorted(range(m), key=lambda e: (head[e], tail[e], e))
    rptr = [0] * (n + 1)
    rhead: list[int] = []
    rperm: list[int] = []
    for e in order:
        rptr[head[e] + 1] += 1
        rhead.append(tail[e])
        rperm.append(e)
    for i in range(n):
        rptr[i + 1] += rptr[i]

    lat_list = [float(x) for x in lat]
    lon_list = [float(x) for x in lon]
    latr = [radians(x) for x in lat_list]
    lonr = [radians(x) for x in lon_list]
    return RoadGraph(
        n=n,
        node_ids=list(node_ids),
        lat=lat_list,
        lon=lon_list,
        ptr=ptr,
        head=head,
        tail=tail,
        length=length,
        speed_kph=speed,
        highway=hwy,
        geom=geom,
        rptr=rptr,
        rhead=rhead,
        rperm=rperm,
        latr=latr,
        lonr=lonr,
        cosl=[cos(x) for x in latr],
        network=network,
    )
