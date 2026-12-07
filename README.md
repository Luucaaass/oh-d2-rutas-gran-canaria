# D2 · Búsqueda de rutas óptimas en un mapa (Gran Canaria)

Proyecto de Optimización y Heurística (GCID, ULPGC, curso 2026-2027). Búsqueda de caminos
mínimos, optimización multicriterio (frente de Pareto) y enrutamiento dependiente de la hora
sobre la red viaria real de Gran Canaria (OpenStreetMap vía OSMnx) con algoritmos
**implementados desde cero**.

## Qué incluye

| Requisito del enunciado | Dónde está |
|---|---|
| Red real con OSMnx preservando aristas paralelas (distancia y tiempo) | `src/d2rutas/graph.py`, `data.py`, `criteria.py` |
| Dijkstra, A\* (Haversine, H50, ALT), Bidireccional, Bellman-Ford y SPFA | `src/d2rutas/algorithms.py` |
| Elevación real reproducible (Copernicus DEM GLO-30 30 m / GeoTIFF / OpenTopoData) | `scripts/download_dem.py`, `src/d2rutas/data.py` |
| Pendiente, Tobler (a pie), modelo bici, esfuerzo y preferencia de vías | `src/d2rutas/criteria.py` |
| Optimización multicriterio (escalarización normalizada + Martins exacto) | `pareto_scalarization()`, `biobjective_dijkstra()` en `algorithms.py` |
| Más allá: ALT (8 landmarks) + tráfico horario dependiente de la hora (FIFO) | `ALT`, `TimeDependentSpeedProfile`, `time_dependent_dijkstra()` |
| Benchmark riguroso (orden aleatorizado, NetworkX en red real, Wilcoxon, memoria) | `src/d2rutas/benchmark.py` |
| Visualización interactiva ligera (Folium canvas/GeoJson) y gráficas científicas | `src/d2rutas/viz.py` → `results/mapas/`, `results/figuras/` |
| Batería de tests unitarios y de integración | `tests/test_algorithms.py` |
| Memoria académica, exportación PDF y apartado de IA | `memoria/memoria_plantilla.md` → `memoria/memoria.md` → `memoria/memoria.pdf` (`scripts/build_memoria.py`, `scripts/render_memoria_pdf.py`) |

## Instalación

Flujo principal recomendado mediante `pyproject.toml` (instala el paquete `d2rutas` en modo editable junto con todas las dependencias, incluido `rasterio`, y `pytest` para ejecutar la batería de pruebas):

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -v
```

### Linux / macOS (bash / zsh)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -v
```

*(Usa `pip install -e .` si solo necesitas las dependencias de ejecución sin `pytest`. Como referencia reproducible, `requirements.txt` fija las versiones exactas verificadas en Python 3.11.9 con exactamente las mismas dependencias que `pyproject.toml`.)*

## Ejecución con datos reales (Gran Canaria)

1. **(Opcional, automático en el paso 2)** Descargar y recortar el DEM Copernicus GLO-30 (30 m)
   de Gran Canaria en local (sin API key ni límites diarios):

```powershell
python scripts/download_dem.py
```

2. Ejecutar el pipeline completo sobre `drive`, `walk` y `bike` con elevación real,
   validación contra NetworkX, frente de Pareto y tráfico horario FIFO:

```powershell
python scripts/run_all.py --networks drive,walk,bike --elevation dem --queries 2000 --bf-queries 15 --bf-queries-large 10 --spfa-queries 50 --nx-queries 80 --mem-queries 30 --out results
```

- Si prefieres un MDT propio en GeoTIFF (p. ej. CNIG): `--elevation raster --raster ruta.tif`.
- Si prefieres la API pública OpenTopoData (con guardado incremental por lotes): `--elevation opentopodata`.
- Si Nominatim no devuelve bien el polígono de la isla, añade `--bbox`.
- Todas las tablas, gráficas y mapas consolidados se escriben de forma incremental en `results/`.

3. Consolidar las tablas reales, figuras y enlaces en `memoria/memoria.md`:

```powershell
python scripts/build_memoria.py
```

4. Exportar `memoria/memoria.md` a `memoria/memoria.pdf` (requiere Google Chrome, Chromium o Microsoft Edge instalado y conexión para cargar Marked/KaTeX; el HTML intermedio se crea en un directorio temporal y se elimina automáticamente):

```powershell
python scripts/render_memoria_pdf.py
```

*(Puedes pasar `--browser /ruta/al/navegador` si el ejecutable no está en una ruta estándar.)*

## Prueba de humo sin internet

```powershell
python scripts/run_all.py --synthetic --networks bike --elevation dem --queries 200 --bf-queries-large 10 --nx-queries 20 --out results_synthetic
```

*(Con `--synthetic --elevation none` o `--synthetic` usa un grafo inventado con relieve sintético;
no usar esos resultados en la memoria.)*

## Reproducibilidad

- Semilla fija (`--seed 42`) para muestreo de consultas, aleatorización de orden de algoritmos y landmarks ALT.
- Todas las consultas verifican igualdad de coste óptimo frente a Dijkstra y una submuestra de
  consultas reales se contrasta directamente contra `networkx.dijkstra_path_length`.

## Mapas interactivos online (GitHub Pages)

| Ruta en Gran Canaria | Coche (`drive`) | Tráfico horario FIFO (`drive`) | Bicicleta (`bike`) | A pie (`walk`) |
|---|---|---|---|---|
| **ULPGC Tafira → Maspalomas** | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/drive_ulpgc_maspalomas.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/drive_trafico_ulpgc_maspalomas.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/bike_ulpgc_maspalomas.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/walk_ulpgc_maspalomas.html) |
| **Santa Catalina → Teror** | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/drive_las_teror.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/drive_trafico_las_teror.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/bike_las_teror.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/walk_las_teror.html) |
| **Santa Catalina → Agaete** | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/drive_las_agaete.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/drive_trafico_las_agaete.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/bike_las_agaete.html) | [Ver mapa](https://luucaaass.github.io/oh-d2-rutas-gran-canaria/results/mapas/walk_las_agaete.html) |

## Datos y licencias

- **Red viaria:** © colaboradores de OpenStreetMap, licencia ODbL 1.0
  (https://www.openstreetmap.org/copyright).
- **Elevación (DEM por defecto):** Copernicus DEM GLO-30 (30 m), © DLR e.V. 2010-2014 y
  © Airbus Defence and Space GmbH 2014-2018, provisto bajo el programa COPERNICUS por la
  Unión Europea y la ESA (licencia abierta con atribución), descargado desde AWS Open Data Registry.
- **Casos de estudio:** ULPGC Tafira → Maspalomas (faro), Santa Catalina → Teror y
  Santa Catalina → Agaete (`CASOS` en `scripts/run_all.py`).
