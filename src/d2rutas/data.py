"""Descarga de la red viaria (OpenStreetMap vía OSMnx) y de datos de elevación.

Fuentes y licencias:
  - Red viaria: © colaboradores de OpenStreetMap, licencia ODbL 1.0
    (https://www.openstreetmap.org/copyright).
  - Elevación (Copernicus DEM GLO-30, 30 m): © DLR e.V. 2010-2014 y
    © Airbus Defence and Space GmbH 2014-2018, provisto bajo el programa
    COPERNICUS de la Unión Europea y la ESA (licencia abierta con atribución),
    alojado en AWS Open Data Registry (https://registry.opendata.aws/copernicus-dem/).
  - Alternativa de elevación: SRTM 30 m vía OpenTopoData API o GeoTIFF MDT local (CNIG).
"""
from __future__ import annotations

import json
import math
import os
import tempfile
import time
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from .graph import RoadGraph, from_edges

LUGAR_POR_DEFECTO: str = "Gran Canaria, Canarias, España"
# (oeste, sur, este, norte): respaldo si Nominatim no devuelve el polígono de la isla
BBOX_GRAN_CANARIA: tuple[float, float, float, float] = (-15.90, 27.72, -15.33, 28.19)

DEFAULT_SPEED_KPH: dict[str, float] = {
    "drive": 30.0,
    "bike": 18.0,
    "walk": 5.0,
}

COPERNICUS_DEM_BASE_URL: str = "https://copernicus-dem-30m.s3.amazonaws.com"
COPERNICUS_DEM_TILES_GC: tuple[str, ...] = (
    "Copernicus_DSM_COG_10_N27_00_W016_00_DEM",
    "Copernicus_DSM_COG_10_N28_00_W016_00_DEM",
)
DEFAULT_DEM_FILENAME: str = "gran_canaria_dem.tif"

OPENTOPODATA_TIMEOUT_S: int = 30
DEM_DOWNLOAD_TIMEOUT_S: int = 60
MAX_NEIGHBOR_INTERP_DEG: float = 0.005  # ~500 m; más allá (costa/mar) se asigna 0.0 m


def descargar_grafo(
    network: str,
    cache_dir: str | Path = "data",
    lugar: str = LUGAR_POR_DEFECTO,
    usar_bbox: bool = False,
):
    """Devuelve el MultiDiGraph de OSMnx (componente fuertemente conexa) con caché GraphML."""
    import osmnx as ox

    if network not in DEFAULT_SPEED_KPH:
        raise ValueError(f"Tipo de red desconocido: {network!r}. Usa 'drive', 'bike' o 'walk'.")

    ox.settings.use_cache = True
    ox.settings.log_console = False
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    f = cache / f"gran_canaria_{network}.graphml"
    if f.exists():
        return ox.load_graphml(f)

    if usar_bbox:
        G = ox.graph_from_bbox(BBOX_GRAN_CANARIA, network_type=network, simplify=True)
    else:
        G = ox.graph_from_place(lugar, network_type=network, simplify=True)
    G = ox.truncate.largest_component(G, strongly=True)
    ox.save_graphml(G, f)
    return G


def _sanitize_speed_kph(raw_speed, network: str) -> float:
    """Devuelve una velocidad estrictamente positiva en km/h con fallback seguro."""
    default_sp = DEFAULT_SPEED_KPH.get(network, 30.0)
    if raw_speed is None:
        return default_sp
    if isinstance(raw_speed, (list, tuple)):
        raw_speed = raw_speed[0] if raw_speed else default_sp
    try:
        sp = float(raw_speed)
    except (TypeError, ValueError):
        return default_sp
    return sp if (math.isfinite(sp) and sp > 0.0) else default_sp


def a_roadgraph(G, network: str) -> RoadGraph:
    """Convierte el MultiDiGraph de OSMnx en un RoadGraph preservando aristas paralelas."""
    import osmnx as ox

    if network not in DEFAULT_SPEED_KPH:
        raise ValueError(f"Tipo de red desconocido: {network!r}")
    if network == "drive":
        G = ox.routing.add_edge_speeds(G)

    nodes = list(G.nodes)
    idx = {n: i for i, n in enumerate(nodes)}
    lat = [float(G.nodes[n]["y"]) for n in nodes]
    lon = [float(G.nodes[n]["x"]) for n in nodes]

    edges = []
    for u, v, d in G.edges(data=True):
        hw_raw = d.get("highway", "unclassified")
        if isinstance(hw_raw, list):
            hw = str(hw_raw[0]) if hw_raw else "unclassified"
        else:
            hw = str(hw_raw) if hw_raw else "unclassified"
        sp = _sanitize_speed_kph(d.get("speed_kph"), network)
        length_m = max(0.0, float(d.get("length", 0.0)))
        geom = None
        if "geometry" in d and d["geometry"] is not None:
            geom = [(float(y), float(x)) for x, y in d["geometry"].coords]
        edges.append((idx[u], idx[v], length_m, sp, hw, geom))

    return from_edges(nodes, lat, lon, edges, network=network)


# ----------------------------------------------------------------------
# Elevación: Copernicus GLO-30 GeoTIFF, raster genérico y OpenTopoData
# ----------------------------------------------------------------------
def descargar_dem_gran_canaria(
    salida: str | Path = Path("data") / DEFAULT_DEM_FILENAME,
    bbox: tuple[float, float, float, float] = BBOX_GRAN_CANARIA,
    force: bool = False,
    timeout: int = DEM_DOWNLOAD_TIMEOUT_S,
    max_reintentos: int = 4,
) -> Path:
    """Descarga y recorta el DEM Copernicus GLO-30 (30 m) para Gran Canaria en un GeoTIFF local.

    Combina las dos teselas públicas 1°×1° que cubren Gran Canaria (N27_W016 y N28_W016)
    desde AWS Open Data sin clave de API ni cuota diaria, recortándolas a `bbox`.
    """
    import rasterio
    from rasterio.merge import merge
    import requests

    out_path = Path(salida)
    if out_path.exists() and not force:
        return out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_root = Path(tmpdir)
        tile_paths: list[Path] = []
        for tile_name in COPERNICUS_DEM_TILES_GC:
            url = f"{COPERNICUS_DEM_BASE_URL}/{tile_name}/{tile_name}.tif"
            local_tile = tmp_root / f"{tile_name}.tif"
            last_err: Optional[Exception] = None
            for intento in range(max_reintentos):
                try:
                    with requests.get(url, stream=True, timeout=timeout) as resp:
                        resp.raise_for_status()
                        with local_tile.open("wb") as fh:
                            for chunk in resp.iter_content(chunk_size=1 << 16):
                                if chunk:
                                    fh.write(chunk)
                    break
                except requests.RequestException as exc:
                    last_err = exc
                    time.sleep(2 ** intento)
            else:
                raise RuntimeError(f"Error descargando tesela DEM {url}: {last_err}")
            tile_paths.append(local_tile)

        datasets = [rasterio.open(p) for p in tile_paths]
        try:
            mosaic, out_transform = merge(datasets, bounds=bbox)
            meta = datasets[0].meta.copy()
            meta.update(
                driver="GTiff",
                height=mosaic.shape[1],
                width=mosaic.shape[2],
                transform=out_transform,
                compress="deflate",
                tiled=True,
            )
            tmp_out = out_path.with_suffix(".tif.tmp")
            with rasterio.open(tmp_out, "w", **meta) as dst:
                dst.write(mosaic)
            os.replace(tmp_out, out_path)
        finally:
            for ds in datasets:
                ds.close()

    return out_path


def _clean_elevation_samples(
    lat: Sequence[float],
    lon: Sequence[float],
    raw_vals: Sequence[float],
    nodata: Optional[float] = None,
) -> list[float]:
    """Filtra nodata/NaN interpolando desde el nodo válido más cercano o 0.0 m en costa."""
    n = len(raw_vals)
    arr = np.empty(n, dtype=np.float64)
    valid = np.ones(n, dtype=bool)
    nodata_is_nan = nodata is not None and isinstance(nodata, float) and math.isnan(nodata)

    for i, val in enumerate(raw_vals):
        v = float(val)
        is_nodata = (nodata is not None and not nodata_is_nan and v == nodata)
        if not math.isfinite(v) or is_nodata:
            valid[i] = False
            arr[i] = 0.0
        else:
            arr[i] = v

    if valid.all():
        return arr.tolist()
    if not valid.any():
        return [0.0] * n

    from scipy.spatial import cKDTree

    valid_idx = np.flatnonzero(valid)
    invalid_idx = np.flatnonzero(~valid)
    pts_valid = np.column_stack([np.asarray(lat)[valid_idx], np.asarray(lon)[valid_idx]])
    pts_invalid = np.column_stack([np.asarray(lat)[invalid_idx], np.asarray(lon)[invalid_idx]])
    tree = cKDTree(pts_valid)
    dists, nearest = tree.query(pts_invalid, k=1)
    for k_idx, node_i in enumerate(invalid_idx):
        if float(dists[k_idx]) <= MAX_NEIGHBOR_INTERP_DEG:
            arr[node_i] = arr[valid_idx[int(nearest[k_idx])]]
        else:
            arr[node_i] = 0.0
    return arr.tolist()


def elevaciones_raster(lat: Sequence[float], lon: Sequence[float], tif: str | Path) -> list[float]:
    """Muestrea un GeoTIFF de elevación filtrando nodata y NaN de forma segura."""
    import rasterio
    from rasterio.warp import transform

    if len(lat) != len(lon):
        raise ValueError("lat y lon deben tener la misma longitud")
    if not lat:
        return []

    with rasterio.open(tif) as src:
        xs: Sequence[float] = lon
        ys: Sequence[float] = lat
        if src.crs and src.crs.to_epsg() != 4326:
            xs, ys = transform("EPSG:4326", src.crs, list(lon), list(lat))
        vals = [float(v[0]) for v in src.sample(zip(xs, ys))]
        nod = src.nodata
    return _clean_elevation_samples(lat, lon, vals, nodata=nod)


def _save_checkpoint(cf: Path, n_total: int, elevations: list[float]) -> None:
    """Guarda el progreso incremental de OpenTopoData de forma atómica."""
    cf.parent.mkdir(parents=True, exist_ok=True)
    payload = {"n": n_total, "completed": len(elevations), "elevations": elevations}
    tmp = cf.with_suffix(cf.suffix + ".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(tmp, cf)


def _load_checkpoint(cf: Path, n_total: int) -> list[float]:
    """Carga un archivo de caché completo o parcial de OpenTopoData."""
    if not cf.exists():
        return []
    raw = json.loads(cf.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return [float(x) for x in raw] if len(raw) == n_total else []
    if isinstance(raw, dict) and raw.get("n") == n_total and isinstance(raw.get("elevations"), list):
        return [float(x) for x in raw["elevations"]]
    return []


def elevaciones_opentopodata(
    lat: Sequence[float],
    lon: Sequence[float],
    cache_file: str | Path,
    dataset: str = "srtm30m",
    lote: int = 100,
    pausa: float = 1.1,
    timeout: int = OPENTOPODATA_TIMEOUT_S,
    max_reintentos: int = 5,
) -> list[float]:
    """Consulta OpenTopoData con checkpointing incremental en disco tras cada lote."""
    import requests

    n_total = len(lat)
    if n_total != len(lon):
        raise ValueError("lat y lon deben tener la misma longitud")
    if n_total == 0:
        return []

    cf = Path(cache_file)
    out = _load_checkpoint(cf, n_total)
    if len(out) == n_total:
        return out

    start_idx = len(out)
    for i in range(start_idx, n_total, lote):
        locs = "|".join(f"{a:.6f},{b:.6f}" for a, b in zip(lat[i : i + lote], lon[i : i + lote]))
        last_status: Optional[int] = None
        last_err: Optional[Exception] = None
        for intento in range(max_reintentos):
            try:
                r = requests.get(
                    f"https://api.opentopodata.org/v1/{dataset}",
                    params={"locations": locs},
                    timeout=timeout,
                )
                last_status = r.status_code
                if r.status_code == 200:
                    results = r.json()["results"]
                    batch = [
                        float(x["elevation"]) if (x["elevation"] is not None and math.isfinite(float(x["elevation"])))
                        else 0.0
                        for x in results
                    ]
                    out.extend(batch)
                    _save_checkpoint(cf, n_total, out)
                    break
            except (requests.RequestException, ValueError, KeyError) as exc:
                last_err = exc
            time.sleep(2 ** intento)
        else:
            raise RuntimeError(
                f"OpenTopoData falló en el lote {i // lote} (progreso guardado: {len(out)}/{n_total}; "
                f"status={last_status}, err={last_err})"
            )
        if i + lote < n_total:
            time.sleep(pausa)

    return out


def anadir_elevacion(
    g: RoadGraph,
    network: str,
    modo: str,
    cache_dir: str | Path = "data",
    raster: Optional[str] = None,
) -> None:
    """Añade elevaciones nodales y pendientes al RoadGraph según el modo indicado."""
    if modo == "none":
        return
    if modo == "dem":
        dem_path = descargar_dem_gran_canaria(Path(cache_dir) / DEFAULT_DEM_FILENAME)
        elev = elevaciones_raster(g.lat, g.lon, dem_path)
    elif modo == "raster":
        if not raster:
            raise SystemExit("--elevation raster requiere --raster RUTA.tif")
        elev = elevaciones_raster(g.lat, g.lon, raster)
    elif modo == "opentopodata":
        elev = elevaciones_opentopodata(g.lat, g.lon, Path(cache_dir) / f"elev_{network}.json")
    else:
        raise SystemExit(f"Modo de elevación desconocido: {modo!r}")
    g.set_elevation(elev)
