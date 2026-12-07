#!/usr/bin/env python3
"""Descarga reproducible del Modelo Digital de Elevaciones (DEM) de Gran Canaria.

Fuente:
  Copernicus Digital Elevation Model (GLO-30, resolución 30 m)
  AWS Open Data Registry: https://registry.opendata.aws/copernicus-dem/
  Teselas cubriendo Gran Canaria (bbox -15.90, 27.72, -15.33, 28.19):
    - Copernicus_DSM_COG_10_N27_00_W016_00_DEM
    - Copernicus_DSM_COG_10_N28_00_W016_00_DEM

Licencia:
  © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, provisto
  bajo el programa COPERNICUS por la Unión Europea y la ESA (acceso libre y
  gratuito con atribución obligatoria).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from d2rutas.data import BBOX_GRAN_CANARIA, DEFAULT_DEM_FILENAME, descargar_dem_gran_canaria


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Descarga y recorta el DEM Copernicus GLO-30 (30 m) para Gran Canaria."
    )
    parser.add_argument(
        "--out",
        default=str(Path("data") / DEFAULT_DEM_FILENAME),
        help="Ruta de salida del GeoTIFF recortado (por defecto: data/gran_canaria_dem.tif).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-descarga y sobrescribe el GeoTIFF aunque ya exista.",
    )
    args = parser.parse_args()

    out_path = descargar_dem_gran_canaria(salida=args.out, bbox=BBOX_GRAN_CANARIA, force=args.force)
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"DEM listo en {out_path} ({size_mb:.2f} MB) — Copernicus GLO-30 (30 m, EPSG:4326)")


if __name__ == "__main__":
    main()
