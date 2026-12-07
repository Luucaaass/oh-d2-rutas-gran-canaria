#!/usr/bin/env python3
"""Pipeline reproducible completo del proyecto D2 (Gran Canaria)."""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

# Permite ejecución directa sin pip install -e . (aunque se recomienda pip install -e .)
SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import pandas as pd  # noqa: E402

from d2rutas import algorithms as A  # noqa: E402
from d2rutas import benchmark as B  # noqa: E402
from d2rutas import data as D  # noqa: E402
from d2rutas import viz  # noqa: E402
from d2rutas.criteria import (  # noqa: E402
    TimeDependentSpeedProfile,
    build_criteria,
    build_elevation_gain_criterion,
)

CASOS: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {
    "ULPGC Tafira -> Maspalomas (faro)": ((28.0716, -15.4522), (27.7392, -15.5862)),
    "Las Palmas (Santa Catalina) -> Teror": ((28.1380, -15.4350), (28.0594, -15.5481)),
    "Las Palmas (Santa Catalina) -> Agaete": ((28.1380, -15.4350), (28.1006, -15.7012)),
}

HORA_VALLE_S: float = 3.0 * 3600.0       # 03:00
HORA_PUNTA_S: float = 8.5 * 3600.0       # 08:30


def _safe_case_tag(nombre: str) -> str:
    origen = nombre.split("->")[0].strip().split()[0].lower()
    destino = nombre.split("->")[-1].strip().split()[0].lower()
    return f"{origen}_{destino}"


def _flush_md(out: Path, sections: list[str]) -> None:
    (out / "tablas.md").write_text("\n".join(sections), encoding="utf-8")


def _estimate_alt_kib(n_nodes: int, k_landmarks: int) -> float:
    per_list = sys.getsizeof([0.0] * n_nodes) + n_nodes * sys.getsizeof(0.0)
    return (2 * min(k_landmarks, n_nodes) * per_list) / 1024.0


def cargar(network: str, args: argparse.Namespace):
    if args.synthetic:
        from d2rutas.synthetic import make_synthetic

        return make_synthetic(
            n=args.synthetic_n,
            seed=args.seed,
            with_elevation=args.elevation != "none",
            network=network,
        )
    G = D.descargar_grafo(network, args.cache, usar_bbox=args.bbox)
    g = D.a_roadgraph(G, network)
    # Elevación habilitada para TODAS las redes (incluida drive)
    D.anadir_elevacion(g, network, args.elevation, args.cache, args.raster)
    return g


def _run_pareto_experiments(
    g,
    network: str,
    crits: dict,
    out: Path,
    md: list[str],
    max_labels: int,
    timeout_s: float,
    skip_existing: bool = False,
) -> None:
    pareto_csv = out / f"pareto_{network}.csv"
    if skip_existing and pareto_csv.exists():
        print(f"[{network}] reutilizando Pareto existente ({pareto_csv.name})", flush=True)
        df_p = pd.read_csv(pareto_csv)
        md.append(f"### Optimización multicriterio Pareto ({network})\n")
        md.append(df_p.to_markdown(index=False) + "\n")
        md.append(f"Figuras: `figuras/pareto_{network}_*.png`\n")
        _flush_md(out, md)
        return

    pairs: list[tuple[str, object, object, str, str]] = []
    if network in ("bike", "walk") and g.elev is not None:
        crit_desn = build_elevation_gain_criterion(g)
        pairs.append(
            (
                "distancia_vs_desnivel",
                crits["distancia"],
                crit_desn,
                "Distancia (m)",
                "Desnivel positivo (m)",
            )
        )
    if network == "bike" and "preferencia_vias_bici" in crits:
        c_time = crits.get("tiempo_bici", crits["distancia"])
        lbl1 = "Tiempo bici (s)" if "tiempo_bici" in crits else "Distancia (m)"
        pairs.append(
            (
                "tiempo_vs_preferencia_bici",
                c_time,
                crits["preferencia_vias_bici"],
                lbl1,
                "Coste preferencia vías bici",
            )
        )

    if not pairs:
        return

    filas: list[dict] = []
    for pair_tag, c1, c2, lbl1, lbl2 in pairs:
        for nombre, (o, d) in CASOS.items():
            s, t = g.nearest_node(*o), g.nearest_node(*d)
            print(f"   [Pareto {network}/{pair_tag}] {nombre}...", flush=True)
            scalar_sols = A.pareto_scalarization(g, c1, c2, s, t)
            exact_res = A.biobjective_dijkstra(
                g, c1, c2, s, t, max_labels=max_labels, timeout_s=timeout_s
            )
            exact_sols = exact_res.solutions

            n_non_supported = sum(
                1
                for es in exact_sols
                if not any(
                    math.isclose(es.cost1, sc.cost1, rel_tol=1e-6, abs_tol=1e-6)
                    and math.isclose(es.cost2, sc.cost2, rel_tol=1e-6, abs_tol=1e-6)
                    for sc in scalar_sols
                )
            )
            safe = _safe_case_tag(nombre)
            fig_path = out / "figuras" / f"pareto_{network}_{pair_tag}_{safe}.png"
            viz.figura_pareto(
                scalar_sols,
                exact_sols,
                lbl1,
                lbl2,
                fig_path,
                titulo=f"Pareto ({network}) · {nombre}",
            )
            filas.append(
                dict(
                    red=network,
                    par=pair_tag,
                    caso=nombre,
                    soluciones_escalarizacion=len(scalar_sols),
                    soluciones_martins=len(exact_sols),
                    no_soportadas=n_non_supported,
                    etiquetas_expandidas=exact_res.expanded_labels,
                    tiempo_martins_s=round(exact_res.time_s, 3),
                    truncado=exact_res.truncated,
                    motivo_truncado=exact_res.trunc_reason or "—",
                )
            )

    df_p = pd.DataFrame(filas)
    df_p.to_csv(pareto_csv, index=False)
    md.append(f"### Optimización multicriterio Pareto ({network})\n")
    md.append(df_p.to_markdown(index=False) + "\n")
    md.append(f"Figuras: `figuras/pareto_{network}_*.png`\n")
    _flush_md(out, md)


def _run_time_dependent_experiments(
    g, out: Path, md: list[str], skip_existing: bool = False
) -> None:
    comp_csv = out / "drive_trafico_horario.csv"
    h24_csv = out / "drive_trafico_24h.csv"
    fig_path = out / "figuras" / "drive_trafico_horario.png"

    if skip_existing and comp_csv.exists() and h24_csv.exists() and fig_path.exists():
        print("[drive] reutilizando tráfico horario existente", flush=True)
        df_comp = pd.read_csv(comp_csv)
        md.append("### Extensión temporal: tráfico dependiente de la hora del día (`drive`, FIFO)\n")
        md.append(df_comp.to_markdown(index=False) + "\n")
        md.append("Figura: `figuras/drive_trafico_horario.png` · Mapas: `mapas/drive_trafico_*.html`\n")
        _flush_md(out, md)
        return

    profile = TimeDependentSpeedProfile()
    filas_comp: list[dict] = []
    filas_24h: list[dict] = []

    for nombre, (o, d) in CASOS.items():
        s, t = g.nearest_node(*o), g.nearest_node(*d)
        r_valle = A.time_dependent_dijkstra(g, profile, s, t, HORA_VALLE_S)
        r_punta = A.time_dependent_dijkstra(g, profile, s, t, HORA_PUNTA_S)

        st_valle = g.path_stats(r_valle.path, edge_path=r_valle.edge_path)
        st_punta = g.path_stats(r_punta.path, edge_path=r_punta.edge_path)
        set_v = set(r_valle.edge_path or [])
        set_p = set(r_punta.edge_path or [])
        union = set_v | set_p
        jaccard = (len(set_v & set_p) / len(union)) if union else 1.0
        inc_pct = 100.0 * (r_punta.cost - r_valle.cost) / r_valle.cost if r_valle.cost > 0 else 0.0

        filas_comp.append(
            dict(
                caso=nombre,
                longitud_valle_km=round(st_valle["longitud_m"] / 1000.0, 2),
                tiempo_valle_min=round(r_valle.cost / 60.0, 2),
                longitud_punta_km=round(st_punta["longitud_m"] / 1000.0, 2),
                tiempo_punta_min=round(r_punta.cost / 60.0, 2),
                incremento_pct=round(inc_pct, 1),
                similitud_jaccard=round(jaccard, 3),
                cambia_ruta=r_valle.edge_path != r_punta.edge_path,
            )
        )

        safe = _safe_case_tag(nombre)
        viz.mapa_rutas(
            g,
            s,
            t,
            rutas={
                "Hora valle (03:00)": r_valle.path or [],
                "Hora punta (08:30)": r_punta.path or [],
            },
            salida=out / "mapas" / f"drive_trafico_{safe}.html",
            titulo=f"Tráfico horario · {nombre}",
            edge_paths={
                "Hora valle (03:00)": r_valle.edge_path or [],
                "Hora punta (08:30)": r_punta.edge_path or [],
            },
        )

        for hora in range(24):
            rh = A.time_dependent_dijkstra(g, profile, s, t, hora * 3600.0)
            filas_24h.append(dict(caso=nombre, hora=hora, tiempo_min=rh.cost / 60.0))

    df_comp = pd.DataFrame(filas_comp)
    df_24h = pd.DataFrame(filas_24h)
    df_comp.to_csv(comp_csv, index=False)
    df_24h.to_csv(h24_csv, index=False)
    viz.figura_trafico_horario(df_comp, df_24h, fig_path)

    md.append("### Extensión temporal: tráfico dependiente de la hora del día (`drive`, FIFO)\n")
    md.append(df_comp.to_markdown(index=False) + "\n")
    md.append("Figura: `figuras/drive_trafico_horario.png` · Mapas: `mapas/drive_trafico_*.html`\n")
    _flush_md(out, md)


def main() -> None:
    ap = argparse.ArgumentParser(description="Benchmark, visualización y extensiones del proyecto D2.")
    ap.add_argument("--networks", default="drive,walk,bike")
    ap.add_argument("--queries", type=int, default=2000)
    ap.add_argument("--bf-queries", type=int, default=15, help="Consultas Bellman-Ford en drive")
    ap.add_argument(
        "--bf-queries-large",
        type=int,
        default=10,
        help="Consultas Bellman-Ford en bike/walk (>=10 para test de Wilcoxon)",
    )
    ap.add_argument("--spfa-queries", type=int, default=50)
    ap.add_argument("--nx-queries", type=int, default=80)
    ap.add_argument("--mem-queries", type=int, default=30)
    ap.add_argument("--landmarks", type=int, default=8)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument(
        "--elevation",
        choices=["dem", "raster", "opentopodata", "none"],
        default="dem",
        help="Fuente de elevación (por defecto: 'dem' Copernicus GLO-30 local).",
    )
    ap.add_argument("--raster", default=None, help="GeoTIFF de elevación si --elevation raster")
    ap.add_argument("--bbox", action="store_true", help="Usar bounding box en vez de geocodificar la isla")
    ap.add_argument("--cache", default="data")
    ap.add_argument("--out", default="results")
    ap.add_argument("--pareto-max-labels", type=int, default=200_000)
    ap.add_argument("--pareto-timeout", type=float, default=20.0, help="Límite de tiempo (s) por caso en Martins")
    ap.add_argument(
        "--skip-existing",
        action="store_true",
        help="Reutiliza CSVs/mapas ya generados en --out sin recalcularlos.",
    )
    ap.add_argument("--synthetic", action="store_true", help="Grafo inventado, solo prueba de humo")
    ap.add_argument("--synthetic-n", type=int, default=3000)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    md: list[str] = []
    if args.synthetic:
        md.append("> **AVISO: resultados con grafo SINTÉTICO. Solo prueba de humo; no usar en la memoria.**\n")

    for network in [net.strip() for net in args.networks.split(",") if net.strip()]:
        g = cargar(network, args)
        elev_lbl = f"con elevación ({args.elevation})" if g.elev is not None else "sin elevación"
        print(f"[{network}] nodos={g.n} aristas={g.m} ({elev_lbl})", flush=True)
        md.append(f"## Red `{network}`: {g.n} nodos, {g.m} aristas dirigidas ({elev_lbl})\n")
        _flush_md(out, md)

        crits = build_criteria(g, network)
        bf_q = args.bf_queries if network == "drive" else args.bf_queries_large

        for cname, crit in crits.items():
            tag = f"{network}_{cname}"
            consultas_csv = out / f"{tag}_consultas.csv"
            resumen_csv = out / f"{tag}_resumen.csv"

            if args.skip_existing and consultas_csv.exists() and resumen_csv.exists():
                print(f"[{network}/{cname}] reutilizando benchmark existente ({resumen_csv.name})", flush=True)
                res = pd.read_csv(resumen_csv)
                df_existing = pd.read_csv(consultas_csv)
                nx_ver = int((df_existing["algo"] == "networkx_dijkstra").sum())
                alt_row = res[res["algoritmo"] == "astar_alt"]
                pre_s = float(alt_row["preproceso_s"].iloc[0]) if not alt_row.empty else 0.0
                info = {
                    "nx_verificadas": nx_ver,
                    "alt_memoria_kib": _estimate_alt_kib(g.n, args.landmarks),
                    "alt_preproceso_s": pre_s,
                }
                if not (out / "figuras" / f"{tag}_alt_amortizacion.png").exists():
                    viz.figuras_benchmark(df_existing, out / "figuras" / tag, info=info)
            else:
                print(
                    f"[{network}/{cname}] benchmark {args.queries} consultas "
                    f"(BF={bf_q}, SPFA={args.spfa_queries}, NX={args.nx_queries})...",
                    flush=True,
                )
                df, info = B.ejecutar(
                    g,
                    crit,
                    n_queries=args.queries,
                    bf_queries=bf_q,
                    seed=args.seed,
                    k_landmarks=args.landmarks,
                    spfa_queries=args.spfa_queries,
                    nx_queries=args.nx_queries,
                    mem_queries=args.mem_queries,
                    progreso=lambda i, n: print(f"   {i}/{n}", flush=True),
                )
                res = B.resumen(df, info)
                df.to_csv(consultas_csv, index=False)
                res.to_csv(resumen_csv, index=False)
                viz.figuras_benchmark(df, out / "figuras" / tag, info=info)

            md.append(f"### {network} · criterio `{cname}` ({crit.description})\n")
            md.append(B.formatear_tabla_resumen(res) + "\n")
            md.append(
                f"Validación NetworkX: {info['nx_verificadas']} consultas exactas · "
                f"Tablas ALT: {info['alt_memoria_kib'] / 1024.0:.2f} MiB.\n"
            )
            md.append(
                f"Figuras: `figuras/{tag}_expandidos.png`, `figuras/{tag}_tiempo_vs_distancia.png`, "
                f"`figuras/{tag}_alt_amortizacion.png`\n"
            )
            _flush_md(out, md)

        if not args.synthetic:
            casos_csv = out / f"{network}_casos.csv"
            expected_maps = [out / "mapas" / f"{network}_{_safe_case_tag(nombre)}.html" for nombre in CASOS]
            if args.skip_existing and casos_csv.exists() and all(p.exists() for p in expected_maps):
                print(f"[{network}] reutilizando casos reales y mapas existentes", flush=True)
                cs = pd.read_csv(casos_csv)
            else:
                c0_name = next(iter(crits.keys()))
                c0 = crits[c0_name]
                alt_c0 = A.ALT(g, c0, k=args.landmarks, seed=args.seed)
                filas_casos: list[dict] = []
                for nombre, (o, d) in CASOS.items():
                    s, t = g.nearest_node(*o), g.nearest_node(*d)
                    rutas: dict[str, list[int]] = {}
                    edge_paths: dict[str, list[int]] = {}
                    for cname, crit in crits.items():
                        r = A.astar_haversine(g, crit, s, t)
                        rutas[cname] = r.path or []
                        edge_paths[cname] = r.edge_path or []
                        st = g.path_stats(r.path, crit=crit, edge_path=r.edge_path)
                        filas_casos.append(dict(red=network, caso=nombre, criterio=cname, coste=r.cost, **st))

                    expl = {
                        "dijkstra": A.dijkstra(g, c0, s, t, trace=True).trace or [],
                        "astar_haversine": A.astar_haversine(g, c0, s, t, trace=True).trace or [],
                        "astar_alt": A.astar_alt(g, c0, s, t, alt_c0, trace=True).trace or [],
                        "bidirectional": A.bidirectional(g, c0, s, t, trace=True).trace or [],
                    }
                    safe = _safe_case_tag(nombre)
                    viz.mapa_rutas(
                        g,
                        s,
                        t,
                        rutas=rutas,
                        salida=out / "mapas" / f"{network}_{safe}.html",
                        exploracion=expl,
                        titulo=f"{network}: {nombre}",
                        edge_paths=edge_paths,
                        criteria_map=crits,
                    )

                cs = pd.DataFrame(filas_casos)
                cs.to_csv(casos_csv, index=False)

            md.append(f"### Casos reales ({network})\n")
            md.append(cs.round(2).fillna("—").to_markdown(index=False) + "\n")
            md.append(f"Mapas interactivos en `mapas/{network}_*.html`\n")
            _flush_md(out, md)

            if network in ("bike", "walk"):
                print(f"[{network}] ejecutando frente de Pareto (escalarización + Martins)...", flush=True)
                _run_pareto_experiments(
                    g,
                    network,
                    crits,
                    out,
                    md,
                    max_labels=args.pareto_max_labels,
                    timeout_s=args.pareto_timeout,
                    skip_existing=args.skip_existing,
                )
            if network == "drive":
                print("[drive] ejecutando extensión temporal (tráfico horario FIFO)...", flush=True)
                _run_time_dependent_experiments(g, out, md, skip_existing=args.skip_existing)

    _flush_md(out, md)
    print(f"Listo. Resultados consolidados en {out}/")


if __name__ == "__main__":
    main()
