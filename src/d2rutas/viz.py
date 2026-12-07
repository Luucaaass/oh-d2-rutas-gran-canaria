"""Visualización de mapas interactivos (Folium) y gráficas científicas (Matplotlib)."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
import pandas as pd

from .graph import RoadGraph, format_elevation_gain

COLORES: list[str] = ["#d62728", "#1f77b4", "#2ca02c", "#9467bd", "#ff7f0e", "#17becf"]
EXPLORE_COLORS: dict[str, str] = {
    "dijkstra": "#1f77b4",
    "astar_haversine": "#ff7f0e",
    "astar_alt": "#2ca02c",
    "bidirectional": "#9467bd",
}


def _subsample_nodes(nodos: Sequence[int], max_puntos: int) -> list[int]:
    """Submuestrea uniformemente una traza de nodos para mantener mapas ligeros."""
    n = len(nodos)
    if n <= max_puntos:
        return list(nodos)
    step = n / max_puntos
    return [nodos[int(i * step)] for i in range(max_puntos)]


def mapa_rutas(
    g: RoadGraph,
    s: int,
    t: int,
    rutas: dict[str, list[int]],
    salida: str | Path,
    exploracion: Optional[dict[str, list[int]]] = None,
    max_puntos: int = 1200,
    titulo: str = "",
    edge_paths: Optional[dict[str, list[int]]] = None,
    criteria_map: Optional[dict[str, Any]] = None,
) -> None:
    """Genera un mapa Folium interactivo ligero (canvas + GeoJson) con rutas y exploración."""
    import folium

    m = folium.Map(
        location=[(g.lat[s] + g.lat[t]) / 2.0, (g.lon[s] + g.lon[t]) / 2.0],
        zoom_start=11,
        tiles=None,
        prefer_canvas=True,
    )
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles © Esri",
        name="Esri calles",
    ).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles © Esri",
        name="Esri topográfico",
        show=False,
    ).add_to(m)

    edge_paths = edge_paths or {}
    criteria_map = criteria_map or {}

    for i, (nombre, path) in enumerate(rutas.items()):
        if not path:
            continue
        ep = edge_paths.get(nombre)
        crit = criteria_map.get(nombre)
        est = g.path_stats(path, crit=crit, edge_path=ep)
        desn = format_elevation_gain(est["desnivel_pos_m"])
        desn_txt = f", desnivel+ {desn}" if desn != "N/D" else ""
        txt = f"{nombre}: {est['longitud_m'] / 1000.0:.2f} km, {est['tiempo_s'] / 60.0:.1f} min{desn_txt}"
        coords = g.path_coords(path, crit=crit, edge_path=ep)
        fg_ruta = folium.FeatureGroup(name=f"Ruta · {nombre}").add_to(m)
        folium.PolyLine(
            coords,
            color=COLORES[i % len(COLORES)],
            weight=5,
            opacity=0.85,
            tooltip=txt,
            popup=txt,
        ).add_to(fg_ruta)

    if exploracion:
        for i, (algo, nodos) in enumerate(exploracion.items()):
            if not nodos:
                continue
            muestra = _subsample_nodes(nodos, max_puntos)
            color = EXPLORE_COLORS.get(algo, COLORES[i % len(COLORES)])
            geojson_data = {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {
                            "type": "MultiPoint",
                            "coordinates": [[round(g.lon[v], 5), round(g.lat[v], 5)] for v in muestra],
                        },
                        "properties": {"algo": algo, "total_expanded": len(nodos)},
                    }
                ],
            }
            fg = folium.FeatureGroup(
                name=f"Explorados · {algo} ({len(nodos)} nodos)",
                show=False,
            ).add_to(m)
            folium.GeoJson(
                geojson_data,
                marker=folium.CircleMarker(
                    radius=2,
                    color=color,
                    fill=True,
                    fill_color=color,
                    fill_opacity=0.65,
                    weight=0,
                ),
            ).add_to(fg)

    folium.Marker([g.lat[s], g.lon[s]], tooltip="Origen", icon=folium.Icon(color="green")).add_to(m)
    folium.Marker([g.lat[t], g.lon[t]], tooltip="Destino", icon=folium.Icon(color="red")).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    if titulo:
        m.get_root().html.add_child(
            folium.Element(
                f"<h4 style='position:fixed;top:8px;left:60px;z-index:9999;"
                f"background:white;padding:4px 8px;border-radius:4px'>{titulo}</h4>"
            )
        )
    out_path = Path(salida)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(out_path))


def figuras_benchmark(
    df: pd.DataFrame, prefijo: str | Path, info: Optional[dict[str, Any]] = None
) -> None:
    """Genera boxplots de expandidos (doble panel), tiempo vs distancia con tendencias y amortización ALT."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pref = str(prefijo)
    Path(pref).parent.mkdir(parents=True, exist_ok=True)

    # 1) Nodos expandidos en dos paneles para que Bellman-Ford no aplaste la escala rápida
    algos_con_exp = [a for a in df.algo.unique() if df[df.algo == a].expandidos.notna().any()]
    fast_algos = [a for a in algos_con_exp if a != "bellman_ford"]
    has_bf = "bellman_ford" in algos_con_exp

    if has_bf and fast_algos:
        fig, (ax_l, ax_r) = plt.subplots(
            1, 2, figsize=(10.5, 4.6), gridspec_kw={"width_ratios": [4.5, 1.5]}
        )
        ax_l.boxplot([df[df.algo == a].expandidos.dropna() for a in fast_algos], showfliers=False)
        ax_l.set_xticks(range(1, len(fast_algos) + 1))
        ax_l.set_xticklabels(fast_algos, rotation=22, ha="right")
        ax_l.set_yscale("log")
        ax_l.set_ylabel("Nodos expandidos (escala log)")
        ax_l.set_title("Algoritmos rápidos y SPFA")
        ax_l.grid(axis="y", linestyle="--", alpha=0.4)

        ax_r.boxplot([df[df.algo == "bellman_ford"].expandidos.dropna()], showfliers=False)
        ax_r.set_xticks([1])
        ax_r.set_xticklabels(["bellman_ford"], rotation=22, ha="right")
        ax_r.set_yscale("log")
        ax_r.set_title("Bellman-Ford")
        ax_r.grid(axis="y", linestyle="--", alpha=0.4)
        fig.suptitle("Nodos expandidos por algoritmo", fontsize=12)
    else:
        fig, ax = plt.subplots(figsize=(8.5, 4.5))
        ax.boxplot([df[df.algo == a].expandidos.dropna() for a in algos_con_exp], showfliers=False)
        ax.set_xticks(range(1, len(algos_con_exp) + 1))
        ax.set_xticklabels(algos_con_exp, rotation=22, ha="right")
        ax.set_yscale("log")
        ax.set_ylabel("Nodos expandidos (escala log)")
        ax.set_title("Nodos expandidos por algoritmo")
        ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(f"{pref}_expandidos.png", dpi=150)
    plt.close(fig)

    # 2) Tiempo vs distancia ortodrómica con líneas de tendencia por bins (mediana)
    plot_algos = [
        a for a in df.algo.unique() if a not in ("bellman_ford", "spfa", "networkx_dijkstra")
    ]
    fig, ax = plt.subplots(figsize=(9.0, 4.8))
    max_dist_km = float((df["dist_recta_m"] / 1000.0).max())
    bins = np.linspace(0.0, max(max_dist_km, 0.1), 11)
    for idx, a in enumerate(plot_algos):
        d = df[df.algo == a]
        x_km = d["dist_recta_m"].to_numpy() / 1000.0
        y_ms = d["tiempo_ms"].to_numpy()
        color = COLORES[idx % len(COLORES)]
        ax.scatter(x_km, y_ms, s=4, alpha=0.18, color=color)
        # Curva de tendencia mediana por intervalo de distancia
        bx: list[float] = []
        by: list[float] = []
        for b0, b1 in zip(bins[:-1], bins[1:]):
            mask = (x_km >= b0) & (x_km < b1)
            if mask.sum() >= 5:
                bx.append(float(np.median(x_km[mask])))
                by.append(float(np.median(y_ms[mask])))
        if bx:
            ax.plot(bx, by, "-o", lw=2.0, ms=4, color=color, label=a)
        else:
            ax.plot([], [], "-o", lw=2.0, color=color, label=a)
    ax.set_xlabel("Distancia en línea recta (km)")
    ax.set_ylabel("Tiempo de cálculo (ms)")
    ax.set_title("Tiempo de cálculo frente a distancia (puntos y mediana por tramo)")
    ax.legend(fontsize=8)
    ax.grid(True, linestyle="--", alpha=0.35)
    fig.tight_layout()
    fig.savefig(f"{pref}_tiempo_vs_distancia.png", dpi=150)
    plt.close(fig)

    # 3) Gráfica de amortización del preproceso de ALT
    if info and "alt_preproceso_s" in info and "astar_alt" in set(df.algo.unique()):
        figura_amortizacion_alt(df, float(info["alt_preproceso_s"]), f"{pref}_alt_amortizacion.png")


def figura_amortizacion_alt(
    df: pd.DataFrame, preprocess_s: float, salida: str | Path
) -> Optional[float]:
    """Grafica el tiempo acumulado frente al número de consultas marcando el equilibrio Q* de ALT."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    means_s: dict[str, float] = {}
    for a in ("dijkstra", "astar_haversine", "bidirectional", "astar_alt"):
        sub = df[df.algo == a]
        if not sub.empty:
            means_s[a] = float(sub["tiempo_ms"].mean()) / 1000.0

    if "dijkstra" not in means_s or "astar_alt" not in means_s:
        return None

    diff = means_s["dijkstra"] - means_s["astar_alt"]
    q_star = (preprocess_s / diff) if diff > 0.0 else None

    q_max = max(2000, int(q_star * 2.5)) if (q_star is not None and math.isfinite(q_star)) else 2000
    q_max = min(q_max, 25000)
    qs = np.linspace(0, q_max, 300)

    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    for idx, (algo, t_s) in enumerate(means_s.items()):
        offset = preprocess_s if algo == "astar_alt" else 0.0
        lbl = f"{algo} (preproc. {preprocess_s:.2f} s)" if algo == "astar_alt" else algo
        ax.plot(qs, offset + qs * t_s, lw=2.0, color=COLORES[idx % len(COLORES)], label=lbl)

    if q_star is not None and 0 < q_star <= q_max:
        t_eq = preprocess_s + q_star * means_s["astar_alt"]
        ax.axvline(q_star, color="#333333", linestyle="--", lw=1.2)
        ax.scatter([q_star], [t_eq], color="#000000", zorder=5, s=45)
        ax.annotate(
            f"Equilibrio vs Dijkstra\nQ* ≈ {math.ceil(q_star)} consultas",
            xy=(q_star, t_eq),
            xytext=(min(q_max * 0.62, q_star + q_max * 0.08), t_eq * 1.12),
            arrowprops={"arrowstyle": "->", "color": "#333333"},
            fontsize=8.5,
            bbox={"boxstyle": "round,pad=0.3", "fc": "white", "ec": "#666666"},
        )

    ax.set_xlabel("Número de consultas (Q)")
    ax.set_ylabel("Tiempo total acumulado (s)")
    ax.set_title("Amortización del preprocesado ALT frente a búsqueda sin preproceso")
    ax.legend(fontsize=8.5)
    ax.grid(True, linestyle="--", alpha=0.35)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(str(salida), dpi=150)
    plt.close(fig)
    return q_star


def figura_pareto(
    scalar_sols: Sequence[Any],
    exact_sols: Sequence[Any],
    label1: str,
    label2: str,
    salida: str | Path,
    titulo: str = "Frente de Pareto: escalarización vs. Martins exacto",
) -> None:
    """Compara el frente de Pareto exacto (Martins) con los puntos soportados (escalarización)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    if exact_sols:
        ex1 = [s.cost1 for s in exact_sols]
        ex2 = [s.cost2 for s in exact_sols]
        ax.plot(ex1, ex2, "-", color="#1f77b4", lw=1.6, alpha=0.7, label=f"Frente exacto Martins ({len(exact_sols)} pts)")

        # Identifica soluciones no soportadas (no cubiertas por escalarización)
        sup_x: list[float] = []
        sup_y: list[float] = []
        nonsup_x: list[float] = []
        nonsup_y: list[float] = []
        for s in exact_sols:
            matched = any(
                math.isclose(s.cost1, sc.cost1, rel_tol=1e-6, abs_tol=1e-6)
                and math.isclose(s.cost2, sc.cost2, rel_tol=1e-6, abs_tol=1e-6)
                for sc in scalar_sols
            )
            if matched:
                sup_x.append(s.cost1)
                sup_y.append(s.cost2)
            else:
                nonsup_x.append(s.cost1)
                nonsup_y.append(s.cost2)
        if sup_x:
            ax.scatter(sup_x, sup_y, color="#1f77b4", s=38, zorder=4)
        if nonsup_x:
            ax.scatter(
                nonsup_x,
                nonsup_y,
                color="#d62728",
                marker="D",
                s=34,
                zorder=5,
                label=f"No soportadas ({len(nonsup_x)} pts)",
            )

    if scalar_sols:
        sc1 = [s.cost1 for s in scalar_sols]
        sc2 = [s.cost2 for s in scalar_sols]
        ax.scatter(
            sc1,
            sc2,
            facecolors="none",
            edgecolors="#2ca02c",
            marker="o",
            s=110,
            linewidths=2.0,
            zorder=6,
            label=f"Escalarización α ({len(scalar_sols)} pts)",
        )

    ax.set_xlabel(label1)
    ax.set_ylabel(label2)
    ax.set_title(titulo)
    ax.legend(fontsize=8.5)
    ax.grid(True, linestyle="--", alpha=0.35)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(str(salida), dpi=150)
    plt.close(fig)


def figura_trafico_horario(
    df_comparativa: pd.DataFrame,
    df_24h: Optional[pd.DataFrame],
    salida: str | Path,
    titulo: str = "Impacto del tráfico horario (hora valle 03:00 vs. hora punta 08:30)",
) -> None:
    """Grafica comparativa valle vs. punta y evolución horaria de tiempos en 24 h."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ncols = 2 if (df_24h is not None and not df_24h.empty) else 1
    fig, axes = plt.subplots(1, ncols, figsize=(11.5 if ncols == 2 else 6.8, 4.6))
    ax0 = axes[0] if ncols == 2 else axes

    casos = list(df_comparativa["caso"])
    x = np.arange(len(casos))
    w = 0.36
    t_valle = df_comparativa["tiempo_valle_min"].to_numpy()
    t_punta = df_comparativa["tiempo_punta_min"].to_numpy()

    ax0.bar(x - w / 2, t_valle, w, label="Hora valle (03:00)", color="#1f77b4")
    b2 = ax0.bar(x + w / 2, t_punta, w, label="Hora punta (08:30)", color="#d62728")
    for idx, rect in enumerate(b2):
        inc = float(df_comparativa.iloc[idx]["incremento_pct"])
        cambia = "*" if bool(df_comparativa.iloc[idx]["cambia_ruta"]) else ""
        ax0.text(
            rect.get_x() + rect.get_width() / 2.0,
            rect.get_height() + 0.8,
            f"+{inc:.0f}%{cambia}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )
    short_labels = [c.replace("Las Palmas (Santa Catalina)", "Sta. Catalina").replace(" (faro)", "") for c in casos]
    ax0.set_xticks(x)
    ax0.set_xticklabels(short_labels, rotation=12, ha="right", fontsize=8.5)
    ax0.set_ylabel("Tiempo óptimo de viaje (min)")
    ax0.set_title("Valle vs. Punta (* cambia ruta óptima)")
    ax0.legend(fontsize=8.5)
    ax0.grid(axis="y", linestyle="--", alpha=0.35)

    if ncols == 2 and df_24h is not None:
        ax1 = axes[1]
        for idx, (caso, grp) in enumerate(df_24h.groupby("caso", sort=False)):
            lbl = caso.replace("Las Palmas (Santa Catalina)", "Sta. Catalina").replace(" (faro)", "")
            ax1.plot(
                grp["hora"],
                grp["tiempo_min"],
                "-o",
                ms=3.5,
                lw=1.8,
                color=COLORES[idx % len(COLORES)],
                label=lbl,
            )
        ax1.axvspan(7, 9.5, color="#d62728", alpha=0.10, label="Pico mañana")
        ax1.axvspan(17, 19.5, color="#ff7f0e", alpha=0.10, label="Pico tarde")
        ax1.set_xlabel("Hora de salida")
        ax1.set_ylabel("Tiempo óptimo (min)")
        ax1.set_xticks(range(0, 24, 3))
        ax1.set_title("Perfil horario 24 h (Dijkstra FIFO)")
        ax1.legend(fontsize=7.5)
        ax1.grid(True, linestyle="--", alpha=0.35)

    fig.suptitle(titulo, fontsize=11.5)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(str(salida), dpi=150)
    plt.close(fig)
