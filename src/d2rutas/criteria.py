"""Criterios de coste por arista, perfiles de congestión horaria FIFO y cotas admisibles.

Cada criterio aporta `h_scale`: una cota inferior del coste por metro de
distancia en línea recta. Con ella la heurística `h(v) = h_scale * haversine(v, t)`
es admisible y consistente, porque ninguna arista cuesta menos de `h_scale * longitud`
y la longitud real nunca es menor que la distancia ortodrómica entre sus extremos.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import exp, isfinite
from typing import Optional, Sequence

from .graph import KMH_PER_MPS, RoadGraph

TOBLER_VMAX_KPH: float = 6.0
BICI_FLAT_KPH: float = 18.0
BICI_VMIN_KPH: float = 6.0
BICI_VMAX_KPH: float = 40.0
BICI_SLOPE_COEFF: float = 120.0
ESFUERZO_BICI_SLOPE_WEIGHT: float = 10.0
DEFAULT_BIKE_PENALTY: float = 1.2

SECONDS_PER_HOUR: float = 3600.0
SECONDS_PER_DAY: float = 86400.0

# Penalización por tipo de vía para ir en bici (>= 1.0 para mantener h_scale = 1.0)
PENALIZACION_BICI: dict[str, float] = {
    "cycleway": 1.0,
    "path": 1.0,
    "living_street": 1.0,
    "residential": 1.0,
    "track": 1.1,
    "pedestrian": 1.1,
    "service": 1.1,
    "unclassified": 1.2,
    "tertiary": 1.3,
    "tertiary_link": 1.3,
    "secondary": 1.6,
    "secondary_link": 1.6,
    "primary": 2.0,
    "primary_link": 2.0,
    "trunk": 3.0,
    "trunk_link": 3.0,
    "motorway": 3.5,
    "motorway_link": 3.5,
}

# Multiplicadores horarios (00:00–23:00) de velocidad efectiva respecto a flujo libre.
# Picos de congestión a las 08:00 (entrada laboral/universitaria) y 18:00 (regreso),
# con impacto diferenciado por jerarquía viaria (GC-1/GC-2 frente a vías urbanas y locales).
DEFAULT_HOURLY_FACTORS: dict[str, tuple[float, ...]] = {
    "arterial_fast": (
        1.00, 1.00, 1.00, 1.00, 1.00, 0.98,  # 00–05 noche flujo libre
        0.88, 0.58, 0.42, 0.55, 0.78, 0.85,  # 06–11 pico mañana (08:00 = 42%)
        0.84, 0.74, 0.72, 0.80, 0.76, 0.56,  # 12–17 valle mediodía e inicio tarde
        0.48, 0.62, 0.80, 0.92, 0.96, 1.00,  # 18–23 pico tarde (18:00 = 48%)
    ),
    "urban_major": (
        1.00, 1.00, 1.00, 1.00, 1.00, 0.98,
        0.90, 0.66, 0.55, 0.65, 0.82, 0.86,
        0.84, 0.76, 0.74, 0.82, 0.78, 0.64,
        0.58, 0.70, 0.84, 0.92, 0.96, 1.00,
    ),
    "local": (
        1.00, 1.00, 1.00, 1.00, 1.00, 1.00,
        0.96, 0.88, 0.82, 0.88, 0.94, 0.95,
        0.94, 0.90, 0.90, 0.94, 0.92, 0.86,
        0.82, 0.88, 0.94, 0.97, 0.99, 1.00,
    ),
}

ARTERIAL_FAST_HIGHWAYS: frozenset[str] = frozenset(
    {"motorway", "motorway_link", "trunk", "trunk_link"}
)
URBAN_MAJOR_HIGHWAYS: frozenset[str] = frozenset(
    {"primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link"}
)


@dataclass
class Criterion:
    """Peso no negativo por arista (directo e inverso) y cota admisible h_scale."""

    name: str
    w: list[float]
    rw: list[float]
    h_scale: float
    description: str


def make_criterion(g: RoadGraph, name: str, w: list[float], h_scale: float, description: str) -> Criterion:
    """Construye un Criterion sincronizando automáticamente los pesos inversos vía g.rperm."""
    if len(w) != g.m:
        raise ValueError(f"Longitud de pesos ({len(w)}) distinta de g.m ({g.m})")
    rw = [w[p] for p in g.rperm]
    return Criterion(name=name, w=w, rw=rw, h_scale=float(h_scale), description=description)


def tobler_kph(grade: float) -> float:
    """Función de marcha de Tobler (1993): velocidad a pie (km/h) según pendiente con signo."""
    return TOBLER_VMAX_KPH * exp(-3.5 * abs(grade + 0.05))


def bici_kph(grade: float) -> float:
    """Modelo de velocidad en bicicleta (km/h): 18 km/h en llano, acotado en [6, 40] km/h."""
    return max(BICI_VMIN_KPH, min(BICI_VMAX_KPH, BICI_FLAT_KPH - BICI_SLOPE_COEFF * grade))


def build_elevation_gain_criterion(g: RoadGraph) -> Criterion:
    """Criterio de desnivel positivo acumulado (metros) por arista para optimización biobjetivo."""
    if g.elev is None:
        raise ValueError("El grafo no dispone de datos de elevación para calcular desnivel positivo")
    w = [max(0.0, g.elev[g.head[e]] - g.elev[g.tail[e]]) for e in range(g.m)]
    return make_criterion(
        g,
        "desnivel_positivo",
        w,
        0.0,
        "Desnivel positivo acumulado (m)",
    )


def build_criteria(g: RoadGraph, network: str) -> dict[str, Criterion]:
    """Devuelve el diccionario de criterios aplicables a `network` ('drive', 'walk', 'bike').

    Los criterios dependientes de pendiente solo se generan si `g.grade` está cargado.
    """
    crit: dict[str, Criterion] = {}
    crit["distancia"] = make_criterion(g, "distancia", list(g.length), 1.0, "Longitud en metros")

    if g.m == 0:
        return crit

    if network == "drive":
        if any(not isfinite(sp) or sp <= 0.0 for sp in g.speed_kph):
            raise ValueError("Todas las aristas deben tener speed_kph > 0 para calcular tiempo")
        vmax_mps = max(g.speed_kph) / KMH_PER_MPS
        w_time = [g.length[e] / (g.speed_kph[e] / KMH_PER_MPS) for e in range(g.m)]
        crit["tiempo"] = make_criterion(
            g,
            "tiempo",
            w_time,
            1.0 / vmax_mps,
            "Tiempo a la velocidad máxima de la vía (s)",
        )

    if g.grade is not None:
        if network == "walk":
            w_tobler = [g.length[e] / (tobler_kph(g.grade[e]) / KMH_PER_MPS) for e in range(g.m)]
            crit["tiempo_pie_tobler"] = make_criterion(
                g,
                "tiempo_pie_tobler",
                w_tobler,
                KMH_PER_MPS / TOBLER_VMAX_KPH,
                "Tiempo a pie con la función de Tobler (s)",
            )
        if network == "bike":
            w_bici = [g.length[e] / (bici_kph(g.grade[e]) / KMH_PER_MPS) for e in range(g.m)]
            crit["tiempo_bici"] = make_criterion(
                g,
                "tiempo_bici",
                w_bici,
                KMH_PER_MPS / BICI_VMAX_KPH,
                "Tiempo en bici con modelo de pendiente (s)",
            )
            w_esf = [
                g.length[e] * (1.0 + ESFUERZO_BICI_SLOPE_WEIGHT * max(0.0, g.grade[e]))
                for e in range(g.m)
            ]
            crit["esfuerzo_bici"] = make_criterion(
                g,
                "esfuerzo_bici",
                w_esf,
                1.0,
                "Longitud penalizada por subida: L*(1+10*pendiente+)",
            )

    if network == "bike":
        w_pref = [
            g.length[e] * PENALIZACION_BICI.get(g.highway[e], DEFAULT_BIKE_PENALTY)
            for e in range(g.m)
        ]
        crit["preferencia_vias_bici"] = make_criterion(
            g,
            "preferencia_vias_bici",
            w_pref,
            1.0,
            "Longitud ponderada por tipo de vía (evita primarias/trunk)",
        )

    return crit


# ----------------------------------------------------------------------
# Perfil de velocidades dependientes de la hora (propiedad FIFO exacta)
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class TimeDependentSpeedProfile:
    """Modelo horario de congestión (Ichoua, Gendreau y Potvin, 2003) con garantía FIFO.

    Al integrar velocidades estrictamente positivas constantes a tramos por hora
    (cambiando la velocidad al cruzar el límite horario mientras se recorre la arista),
    se satisface matemáticamente `arrival(t1) < arrival(t2)` para todo `t1 < t2`.
    """

    hourly_factors: dict[str, tuple[float, ...]] = field(
        default_factory=lambda: dict(DEFAULT_HOURLY_FACTORS)
    )

    def __post_init__(self) -> None:
        for tier, factors in self.hourly_factors.items():
            if len(factors) != 24:
                raise ValueError(f"El perfil horario '{tier}' debe tener exactamente 24 valores")
            if any(not isfinite(f) or f <= 0.0 for f in factors):
                raise ValueError(f"Todos los factores horarios de '{tier}' deben ser > 0")

    @staticmethod
    def edge_tier(highway: str) -> str:
        """Asigna la categoría de congestión de una vía OSM."""
        if highway in ARTERIAL_FAST_HIGHWAYS:
            return "arterial_fast"
        if highway in URBAN_MAJOR_HIGHWAYS:
            return "urban_major"
        return "local"

    def factor(self, highway: str, hour: int) -> float:
        """Factor multiplicativo de velocidad en (0, 1] para un tipo de vía y hora [0..23]."""
        tier = self.edge_tier(highway)
        return self.hourly_factors[tier][hour % 24]

    def arrival_time_s(self, g: RoadGraph, edge_idx: int, departure_s: float) -> float:
        """Instante de llegada (s) al recorrer `edge_idx` saliendo en `departure_s` (FIFO)."""
        remaining = g.length[edge_idx]
        if remaining <= 0.0:
            return departure_s
        base_mps = g.speed_kph[edge_idx] / KMH_PER_MPS
        if base_mps <= 0.0:
            raise ValueError(f"Velocidad no positiva en arista {edge_idx}: {g.speed_kph[edge_idx]}")

        tier_factors = self.hourly_factors[self.edge_tier(g.highway[edge_idx])]
        cur_t = float(departure_s)
        while remaining > 1e-9:
            sec_of_day = cur_t % SECONDS_PER_DAY
            hour = int(sec_of_day // SECONDS_PER_HOUR)
            dt_avail = (hour + 1) * SECONDS_PER_HOUR - sec_of_day
            v_mps = base_mps * tier_factors[hour]
            max_dist = v_mps * dt_avail
            if remaining <= max_dist:
                cur_t += remaining / v_mps
                break
            remaining -= max_dist
            cur_t += dt_avail
        return cur_t

    def travel_time_s(self, g: RoadGraph, edge_idx: int, departure_s: float) -> float:
        """Tiempo de recorrido (s) de `edge_idx` saliendo en `departure_s`."""
        return self.arrival_time_s(g, edge_idx, departure_s) - departure_s

    def verify_fifo(
        self,
        g: RoadGraph,
        sample_edges: Optional[Sequence[int]] = None,
        step_s: float = 300.0,
    ) -> bool:
        """Verifica empíricamente la propiedad FIFO sobre una malla de 24 h y transiciones horarias."""
        edges = list(sample_edges) if sample_edges is not None else list(range(min(g.m, 100)))
        times_set = {float(k * step_s) for k in range(int(SECONDS_PER_DAY // step_s) + 1)}
        for h in range(1, 24):
            boundary = h * SECONDS_PER_HOUR
            times_set.update((boundary - 15.0, boundary - 1.0, boundary, boundary + 1.0, boundary + 15.0))
        times = sorted(times_set)

        for e in edges:
            prev_arr = -float("inf")
            for dep in times:
                arr = self.arrival_time_s(g, e, dep)
                if arr < prev_arr - 1e-12:
                    return False
                prev_arr = arr
        return True
