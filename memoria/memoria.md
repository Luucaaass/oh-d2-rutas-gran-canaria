# D2 · Búsqueda de rutas óptimas en la red viaria de Gran Canaria

**Autor/es:** Lucas Rodríguez Hernández y Jaime Ercilla Martín · Optimización y Heurística · Grado en Ciencia e Ingeniería de Datos (GCID) · Universidad de Las Palmas de Gran Canaria (ULPGC) · Curso 2026-2027

---

## 1. Resumen

Este proyecto aborda el problema de búsqueda de caminos mínimos, optimización multicriterio y enrutamiento dependiente de la hora del día sobre la red viaria real de **Gran Canaria** (OpenStreetMap vía OSMnx) con elevación real (**Copernicus DEM GLO-30**, 30 m). Sobre las componentes fuertemente conexas de las redes `drive` (23.039 nodos, 46.334 aristas), `bike` (59.808 nodos, 132.800 aristas) y `walk` (71.901 nodos, 191.668 aristas) —preservando todas las aristas paralelas— se implementan **desde cero** en Python puro los algoritmos de Dijkstra, A\* con tres heurísticas admisibles y consistentes (`astar_haversine`, `astar_h50` y `astar_alt` con 8 *landmarks*), Dijkstra bidireccional, Bellman-Ford con detección de ciclos negativos y SPFA, junto con optimización biobjetivo exacta (Martins/BOA\* frente a escalarización normalizada) y Dijkstra temporal FIFO.

En una evaluación de **16.000 consultas principales** (2.000 por cada uno de los 8 criterios, semilla `42`, orden aleatorizado tras calentamiento, test de Wilcoxon pareado y perfilado aislado de memoria), **640 consultas reales** contrastadas con `networkx.dijkstra_path_length` obtuvieron **0 discrepancias**, siendo nuestro Dijkstra CSR **2,78×–3,46× más rápido que NetworkX**. `astar_alt` reduce los nodos expandidos al **12,1 %–14,6 %** de Dijkstra en todos los criterios, minimiza la memoria por consulta (`221–1.079 KiB`) y amortiza su preprocesado (`0,29–1,29 s`) en **75–136 consultas**. En los casos reales, incorporar la orografía reduce hasta un **66,6 % el desnivel positivo** (de 1.958 m a 654 m en bicicleta en *ULPGC Tafira → Maspalomas*), Martins descubre hasta **380 soluciones Pareto no soportadas** que la escalarización lineal ignora, y la congestión horaria FIFO cambia las tres rutas reales en hora punta con aumentos de tiempo del **+70,9 % al +90,9 %**.

---

## 2. Introducción y motivación

Los sistemas modernos de navegación resuelven millones de consultas de camino mínimo por segundo sobre redes viarias con decenas de miles o millones de nodos. Desde el punto de vista de la optimización combinatoria, este problema constituye un banco de pruebas ideal para estudiar el compromiso entre exploración no informada, guiado heurístico admisible, búsqueda bidireccional, preprocesado con cotas métricas y optimización multiobjetivo.

**Gran Canaria** presenta una morfología especialmente exigente para el enrutamiento: una isla volcánica de unos 1.560 km² con desniveles continuos desde el nivel del mar hasta los **1.946 m** en el Pico de las Nieves, una densa red de barrancos radiales y pocos corredores rápidos de circunvalación (GC-1, GC-2, GC-3). En este contexto, el concepto de «ruta óptima» cambia drásticamente según el modo de transporte y el criterio de coste: la ruta más corta en distancia puede atravesar pendientes inviables para un ciclista o peatón, la más rápida en coche puede saturarse en hora punta, y un ciclista que evita vías rápidas puede asumir más de 9 km adicionales y el doble de desnivel.

Los objetivos del proyecto son: (i) modelar con rigor la red real de Gran Canaria preservando su naturaleza de multigrafo dirigido e integrando elevación real sin valores perdidos; (ii) implementar desde cero todos los algoritmos de búsqueda sin delegar el núcleo en librerías externas; (iii) contrastar empíricamente rendimiento, nodos expandidos, aristas relajadas, significación estadística y consumo de memoria; y (iv) extender el modelo a optimización biobjetivo exacta (frente de Pareto) y tráfico dependiente de la hora del día con garantía FIFO.

---

## 3. Descripción del problema y estado del arte

El problema de camino mínimo origen-destino (*point-to-point shortest path*) en un multigrafo dirigido con pesos no negativos se resuelve en tiempo polinómico. El algoritmo de **Dijkstra (1959)** expande vértices por distancia acumulada creciente usando una cola de prioridad. **A\* (Hart, Nilsson y Raphael, 1968)** incorpora una función heurística admisible $h(v)$ que acota inferiormente la distancia al destino, preservando la optimalidad y podando la búsqueda en dirección a $t$. La **búsqueda bidireccional (Pohl, 1971)** lanza dos exploraciones simultáneas desde $s$ (grafo directo) y desde $t$ (grafo inverso), deteniéndose cuando la suma de las claves mínimas de ambas fronteras alcanza la mejor ruta completa conocida.

Cuando el grafo puede contener pesos negativos se emplea **Bellman-Ford (Bellman, 1958; Ford, 1956)**, de coste $O(n \cdot m)$ y capaz de detectar ciclos de peso negativo, o su variante con cola activa FIFO **SPFA** (*Shortest Path Faster Algorithm*, originado en Moore, 1959 y analizado por Duan, 1994), mucho más veloz en la práctica aunque con idéntica complejidad asintótica de peor caso.

En redes viarias reales, las heurísticas puramente euclídeas/ortodrómicas se degradan cuando el peso no es proporcional a la distancia (p. ej., tiempo con autopistas rápidas o pendientes pronunciadas). **ALT** (*A\*, Landmarks, Triangle inequality*; **Goldberg y Harrelson, 2005**) resuelve esta limitación precalculando distancias hacia y desde $k$ puntos de referencia (*landmarks*) para derivar cotas inferiores muy ajustadas mediante la desigualdad triangular del propio criterio. Técnicas con preprocesado jerárquico más intensivo, como las **Contraction Hierarchies (Geisberger et al., 2008)**, logran tiempos de consulta de microsegundos y se plantean como trabajo futuro.

Cuando intervienen dos criterios en conflicto (p. ej., distancia y desnivel acumulado), la solución ya no es única sino un **frente de Pareto**. La escalarización lineal ponderada solo alcanza las soluciones situadas sobre la envolvente convexa (*soportadas*), mientras que el algoritmo exacto de etiquetado de **Martins (1984)** —y su aceleración moderna mediante cotas exactas inversas **BOA\*** (**Hernández Ulloa et al., 2020**)— permite hallar todas las soluciones no dominadas, incluidas las no soportadas. Por último, en redes urbanas con congestión variable a lo largo del día, el modelo de velocidades constantes a tramos por franja horaria de **Ichoua, Gendreau y Potvin (2003)** garantiza matemáticamente la propiedad **FIFO** (no adelantamiento), preservando la optimalidad exacta de Dijkstra sobre tiempos de llegada.

Para la adquisición de la red viaria real se emplea **OSMnx (Boeing, 2017)** sobre OpenStreetMap, y para el desplazamiento peatonal con pendiente se adopta la función empírica de marcha de **Tobler (1993)**.

---

## 4. Formulación matemática

### 4.1. Grafo viario y formulación monocriterio

- **Multigrafo dirigido:** $G = (V, E)$, donde $V$ son las intersecciones y extremos de vía ($|V| = n$) y $E$ son los tramos dirigidos ($|E| = m$), respetando sentidos únicos y **preservando aristas paralelas** entre un mismo par $(u, v)$ (excluyendo únicamente autolazos $u = v$). Cada red se restringe a su componente fuertemente conexa mayor para garantizar la existencia de camino entre cualquier par $(s, t) \in V \times V$.
- **Variables de decisión:** $x_e \in \{0, 1\}$ para cada arista $e \in E$ (equivale a elegir una secuencia de aristas $P = (e_1, \dots, e_r)$ que conecta $s$ con $t$).
- **Función objetivo monocriterio:**

$$\min_{x \in \{0,1\}^{|E|}} \; C_c(x) = \sum_{e \in E} w_c(e) \, x_e$$

- **Restricciones de conservación de flujo:**

$$\sum_{e \in \delta^+(v)} x_e - \sum_{e \in \delta^-(v)} x_e = \begin{cases} 1 & \text{si } v = s, \\ -1 & \text{si } v = t, \\ 0 & \text{si } v \in V \setminus \{s, t\}, \end{cases} \qquad x_e \in \{0, 1\} \; \forall e \in E.$$

Dado que la matriz de incidencia de un grafo dirigido es totalmente unimodular y $w_c(e) \ge 0$, el problema es discreto, determinista y resoluble de forma exacta en tiempo $O((n + m)\log n)$ con Dijkstra y cola binaria.

### 4.2. Criterios de coste por arista

Sea $\ell(e) \ge 0$ la longitud real del tramo $e = (u, v)$ en metros, $v_{\max}(e) > 0$ su velocidad en km/h y $g(e) = \mathrm{clip}\!\left(\frac{z(v) - z(u)}{\ell(e)}, -0{,}35, +0{,}35\right)$ su pendiente con signo (subida $> 0$, recortada a $\pm 35\,\%$ frente al ruido local del MDT de 30 m):

| Criterio $c$ | Red | Peso de arista $w_c(e)$ | Cota inferior $h_{\text{scale}}$ | Unidades |
|---|---|---|---|---|
| `distancia` | `drive`, `walk`, `bike` | $\ell(e)$ | $1{,}0$ | m |
| `tiempo` | `drive` | $\dfrac{\ell(e)}{v_{\max}(e)/3{,}6}$ | $\dfrac{3{,}6}{\max_{e' \in E} v_{\max}(e')}$ | s |
| `tiempo_pie_tobler` | `walk` | $\dfrac{\ell(e)}{v_{\text{Tobler}}(g(e))/3{,}6}$, con $v_{\text{Tobler}}(g)=6\,e^{-3{,}5|g+0{,}05|}$ | $\dfrac{3{,}6}{6{,}0} = 0{,}6$ | s |
| `tiempo_bici` | `bike` | $\dfrac{\ell(e)}{v_{\text{bici}}(g(e))/3{,}6}$, con $v_{\text{bici}}(g)=\mathrm{clip}(18 - 120g, 6, 40)$ | $\dfrac{3{,}6}{40{,}0} = 0{,}09$ | s |
| `esfuerzo_bici` | `bike` | $\ell(e)\cdot\bigl(1 + 10\max(0, g(e))\bigr)$ | $1{,}0$ | m eq. |
| `preferencia_vias_bici` | `bike` | $\ell(e)\cdot \pi(\text{highway}(e))$, con $\pi \in [1{,}0,\, 3{,}5]$ | $1{,}0$ | m eq. |
| `desnivel_positivo` | `walk`, `bike` (Pareto) | $\max\bigl(0,\, z(v) - z(u)\bigr)$ | $0{,}0$ | m |

### 4.3. Admisibilidad y consistencia de las heurísticas

1. **Heurística ortodrómica (`astar_haversine` y `astar_h50`):**
   Se define $h(v) = \gamma \cdot h_{\text{scale}} \cdot d_{\text{hav}}(v, t)$, con $\gamma = 1{,}0$ (o $\gamma = 0{,}5$ en `astar_h50`) y $R_{\text{Tierra}} = 6.371.008{,}8\text{ m}$ (ligeramente inferior al radio $6.371.009\text{ m}$ de OSMnx). Para cualquier arista $e = (u, v)$ se cumple $w_c(e) \ge h_{\text{scale}} \cdot \ell(e) \ge h_{\text{scale}} \cdot d_{\text{hav}}(u, v)$. Por la desigualdad triangular sobre la esfera, $d_{\text{hav}}(u, t) - d_{\text{hav}}(v, t) \le d_{\text{hav}}(u, v)$, de donde:

$$h(u) - h(v) \le \gamma \, h_{\text{scale}} \, d_{\text{hav}}(u, v) \le w_c(e), \qquad h(t) = 0.$$

   Por tanto, $h$ es **consistente** y **admisible** en todos los criterios, con estricta coherencia dimensional ($\text{s/m} \cdot \text{m} = \text{s}$ en criterios de tiempo y $1 \cdot \text{m} = \text{m}$ en criterios métricos).

2. **Heurística ALT (`astar_alt`):**
   Para un conjunto $\mathcal{L} \subset V$ de $k = 8$ *landmarks*, en un **grafo dirigido** las desigualdades triangulares válidas son $d(v, L) \le d(v, t) + d(t, L)$ y $d(L, t) \le d(L, v) + d(v, t)$, lo que produce la cota dirigida (sin valor absoluto):

$$h_{\text{ALT}}(v) = \max\!\left(0,\; \max_{L \in \mathcal{L}} \max\bigl\{d(v, L) - d(t, L),\; d(L, t) - d(L, v)\bigr\}\right).$$

   Esta heurística es matemáticamente **admisible y consistente** para cualquier criterio no negativo $w_c \ge 0$, ya que utiliza directamente las distancias exactas del propio criterio sobre $G$ y $G^{-1}$.

### 4.4. Optimización multicriterio biobjetivo (frente de Pareto)

Dados dos criterios no negativos $(w_1, w_2)$, una ruta $P$ **domina** a $P'$ ($P \prec P'$) si $C_1(P) \le C_1(P')$, $C_2(P) \le C_2(P')$ y al menos una desigualdad es estricta. El objetivo es hallar el conjunto de soluciones eficientes (frente de Pareto):

- **Escalarización ponderada normalizada:** calcula primero los extremos lexicográficos $(c_1^{\min}, c_2^{\text{en }1})$ y $(c_1^{\text{en }2}, c_2^{\min})$, normaliza mediante $\Delta_1 = c_1^{\text{en }2} - c_1^{\min}$ y $\Delta_2 = c_2^{\text{en }1} - c_2^{\min}$, y resuelve Dijkstra para $\alpha \in \{0{,}0, 0{,}1, \dots, 1{,}0\}$ sobre $w_\alpha(e) = \alpha \frac{w_1(e)}{\Delta_1} + (1 - \alpha) \frac{w_2(e)}{\Delta_2}$, aplicando después filtrado estricto de dominancia.
- **Martins exacto con cotas BOA\* (`biobjective_dijkstra`):** precalcula las distancias mínimas exactas al destino $h_1(v) = d_1^*(v, t)$ y $h_2(v) = d_2^*(v, t)$ en el grafo inverso y expande etiquetas $(c_1, c_2)$ por orden lexicográfico de $(f_1, f_2) = (c_1 + h_1(u), c_2 + h_2(u))$. Como $h_1$ es exacta y consistente, las etiquetas en cualquier nodo $u$ se extraen en orden no decreciente de $c_1$, reduciendo la comprobación de dominancia local a $O(1)$ (`c2 >= min_c2[u]`) y podando cualquier rama con $c_2 + h_2(v) \ge \mathrm{min\_c}_2[t]$.

### 4.5. Enrutamiento dependiente de la hora del día (propiedad FIFO)

Sobre la red viaria y las velocidades base $v_{\text{base}}(e)$ reales de OpenStreetMap, para cada arista $e$ y hora $h \in \{0, \dots, 23\}$ se define una velocidad efectiva estrictamente positiva $v_e(\tau) = v_{\text{base}}(e) \cdot \phi(\text{tier}(e), \lfloor \tau \bmod 86400 / 3600 \rfloor) > 0$, donde el perfil $\phi \in (0, 1]$ constituye un **escenario paramétrico sintético calibrado por tipo de vía** (no telemetría real de tráfico) que modela los picos de congestión a las 08:00 y 18:00 diferenciando vías rápidas (`motorway`/`trunk`, hasta $0{,}42$ a las 08:00), arterias urbanas (`primary`/`secondary`/`tertiary`, hasta $0{,}55$) y red local (hasta $0{,}82$). Siguiendo a Ichoua, Gendreau y Potvin (2003), el vehículo ajusta su velocidad al cruzar cada cambio de hora mientras recorre la arista. Al satisfacer la ecuación diferencial $\frac{dx}{d\tau} = v_e(\tau) > 0$, para todo $t_1 < t_2$ se cumple estrictamente $\text{arrival}_e(t_1) < \text{arrival}_e(t_2)$ (**propiedad FIFO**), lo que garantiza la optimalidad exacta de Dijkstra sobre tiempos de llegada.

---

## 5. Métodos

| Método | Función / Clase | Idea algorítmica | Complejidad temporal | Espacio / Preproceso |
|---|---|---|---|---|
| **Dijkstra** | `dijkstra()` | Expansión por coste acumulado; cola binaria de 2-tuplas `(d, u)` independiente de A\* | $O((n+m)\log n)$ | $O(n + m)$ |
| **A\* Haversine** | `astar_haversine()` | Prioridad $g + h_{\text{scale}}\cdot d_{\text{hav}}$ con caché local de $h(v)$ | $O((n+m)\log n)$ peor caso | $O(n + m)$ |
| **A\* H50** | `astar_haversine(..., 0.5)` | Control con heurística admisible debilitada al 50 % | $O((n+m)\log n)$ peor caso | $O(n + m)$ |
| **A\* ALT (8 landmarks)** | `ALT` + `astar_alt()` | Heurística dirigida por desigualdad triangular con selección *farthest* (descartando semilla inicial) | Consulta muy podada; preproc. $O(k(n+m)\log n)$ | Tablas $O(k \cdot n)$ (`11–35 MiB`) |
| **Dijkstra bidireccional** | `bidirectional()` | Dos búsquedas en $G$ y $G^{-1}$; limpieza de tope obsoleto, parada `hf[0][0]+hb[0][0] >= mu`, alternancia por frontera activa real | $O((n+m)\log n)$ | $O(n + m)$ |
| **Bellman-Ford** | `bellman_ford()` | Pasadas CSR sobre nodos alcanzados con parada anticipada y $n$-ésima pasada detectora de ciclos negativos | $O(n \cdot m)$ | $O(n)$ |
| **SPFA** | `spfa()` | Bellman-Ford con cola FIFO de nodos activos y detección de ciclos negativos (`enqueue >= n`) | $O(n \cdot m)$ peor caso; mucho menor en práctica | $O(n)$ |
| **Martins / BOA\*** | `biobjective_dijkstra()` | Etiquetado biobjetivo exacto con cotas inversas exactas y poda $O(1)$ por dominancia | Exponencial en peor caso (acotado por `max_labels`/`timeout_s`) | $O(\text{etiquetas})$ |
| **Dijkstra temporal FIFO** | `time_dependent_dijkstra()` | Dijkstra sobre instantes de llegada con integración exacta por tramos horarios | $O((n+m)\log n)$ | $O(n + m)$ |

Pseudocódigo esencial de A\* con caché de heurística (`dijkstra` omite `h` y usa tuplas `(d, u)`):

```text
dist[s] ← 0; h_cache[s] ← h(s); push(heap, (h_cache[s], 0, s))
mientras heap no vacía:
    (_, d, u) ← pop(heap)
    si d > dist[u]: continuar              # descarte lazy de entradas obsoletas
    expandidos ← expandidos + 1
    si u == t: reconstruir (path, edge_path) y terminar
    para cada arista e = (u, v) de G:
        nd ← d + w[e]; relajadas ← relajadas + 1
        si nd < dist.get(v, ∞):
            dist[v] ← nd; parent[v] ← u; parent_edge[v] ← e
            hv ← h_cache.setdefault(v, h(v))
            push(heap, (nd + hv, nd, v))
```

---

## 6. Implementación

El paquete instalable `d2rutas` (`pyproject.toml` con `src`-layout) se organiza de forma modular en `src/d2rutas/`:

- **`graph.py` (`RoadGraph`, `from_edges`):** almacena el multigrafo en formato CSR directo (`ptr`, `head`, `tail`, `length`, `speed_kph`, `highway`, `geom`) e inverso (`rptr`, `rhead`, `rperm`). Preserva **todas las aristas paralelas** (recuperando **+225 aristas** en `drive` y **+1.536** en `bike` respecto a un colapso por longitud mínima), valida `speed_kph > 0`, protege `asin(sqrt(a))` recortando $a \in [0, 1]$ y calcula estadísticas realistas en `path_stats()` usando la velocidad real de cada criterio (Tobler, bici o coche) y la secuencia exacta `edge_path`.
- **`data.py` y `scripts/download_dem.py`:** descarga y caché GraphML vía OSMnx, descarga automática y recorte del DEM Copernicus GLO-30 (`data/gran_canaria_dem.tif`), muestreo raster con filtrado de `nodata`/`NaN` (interpolación al vecino válido más cercano o `0,0 m` en costa) y soporte alternativo a OpenTopoData con guardado atómico incremental por lote.
- **`criteria.py`:** construcción de los 8 criterios monocriterio, `desnivel_positivo` y `TimeDependentSpeedProfile` con verificación empírica `verify_fifo()`.
- **`algorithms.py`:** implementación 100 % propia de los 9 algoritmos sin llamadas a NetworkX ni SciPy. Destacan la separación de `dijkstra()` en 2-tuplas (eliminando el sobrecoste de A\* que sesgaba los tiempos en versiones iniciales), la alternancia por frontera activa real en `bidirectional()`, la protección `isfinite` en `ALT`, y la detección de ciclos negativos en `bellman_ford()` y `spfa()`.
- **`benchmark.py`:** calentamiento (*warmup*), aleatorización del orden de algoritmos por consulta con semilla fija, validación directa contra `nx.dijkstra_path_length` sobre un `MultiDiGraph` real, test de Wilcoxon pareado, perfilado de memoria pico en fase aislada (`tracemalloc`) y formateo de p-valores en notación científica.
- **`viz.py`:** mapas interactivos Folium ligeros (`prefer_canvas=True` y trazas `GeoJson MultiPoint`, reduciendo el tamaño de ~4 MB a **49–378 KB** por mapa e incorporando la capa de exploración de `astar_alt`), boxplots en doble panel (aislando Bellman-Ford), dispersión con medianas por tramo, gráfica de amortización $Q^*$ de ALT, frente de Pareto y comparativa de tráfico horario 24 h.
- **`tests/test_algorithms.py`:** batería de **17 tests `pytest`** (patrón AAA) que verifican coincidencia con NetworkX en `drive`/`bike`/`walk`, aristas paralelas, `s == t`, nodos inalcanzables, ciclos negativos, admisibilidad/consistencia de ALT en grafos asimétricos, soluciones Pareto no soportadas, propiedad FIFO en transiciones horarias, filtrado `nodata`/`NaN` del raster, reanudación de checkpoints y generación de figuras/mapas.

---

## 7. Datos y reproducibilidad

- **Red viaria (OpenStreetMap vía OSMnx 2.1.1):** descargada el **7 de noviembre de 2026** mediante `graph_from_place("Gran Canaria, Canarias, España")` (relación OSM `2214683` vía Nominatim, CRS `EPSG:4326`, `simplify=True`, componente fuertemente conexa mayor). Licencia **ODbL 1.0** (© colaboradores de OpenStreetMap). Velocidades en `drive` imputadas con `osmnx.routing.add_edge_speeds()`.
- **Elevación (Copernicus DEM GLO-30, 30 m):** teselas públicas `Copernicus_DSM_COG_10_N27_00_W016_00_DEM` y `Copernicus_DSM_COG_10_N28_00_W016_00_DEM` descargadas de AWS Open Data Registry (`scripts/download_dem.py`), fusionadas y recortadas al *bounding box* `(-15.90, 27.72, -15.33, 28.19)` en `data/gran_canaria_dem.tif` (`6,19 MB`, `1692 × 2052` px, `EPSG:4326`). Licencia abierta COPERNICUS/ESA (© DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018).
- **Verificación de calidad del DEM:** muestreo continuo a través del paralelo 28° N (`1.301,07 m` en 27,999° N → `1.280,39 m` en 28,000° N → `1.212,54 m` en 28,001° N, lon `-15.571`) y cotas contrastadas en 4 hitos de control: Maspalomas (`27,26 m`), Santa Catalina (`12,44 m`), Teror (`588,96 m`) y Pico de las Nieves (`1.890,30 m`). **0 valores `NaN`** en las tres redes.

| Red | Nodos ($n$) | Aristas dirigidas ($m$) | Elevación mín. (m) | Elevación máx. (m) | Elevación media (m) | Nodos `NaN` |
|---|---:|---:|---:|---:|---:|---:|
| `drive` | 23.039 | 46.334 | 0,00 | 1.940,13 | 195,02 | 0 |
| `bike` | 59.808 | 132.800 | −1,13 | 1.945,55 | 325,46 | 0 |
| `walk` | 71.901 | 191.668 | −1,13 | 1.945,55 | 292,51 | 0 |

*(El mínimo de −1,13 m en nodos costeros de `bike`/`walk` se debe al error vertical del modelo digital de superficie Copernicus GLO-30 respecto al geoide EGM2008; al medir la superficie del terreno y no la cota de la calzada, también induce pendientes locales artificiales sobre túneles y viaductos, analizadas en la §10.8.)*

- **Consultas y casos de estudio:** 2.000 pares aleatorios $(s, t)$ con $s \neq t$ generados con semilla fija `--seed 42` por red y criterio, más 3 casos reales sobre Gran Canaria: *ULPGC Tafira → Maspalomas (faro)*, *Las Palmas (Santa Catalina) → Teror* y *Las Palmas (Santa Catalina) → Agaete*.

---

## 8. Diseño experimental

- **Igualdad de condiciones:** todos los algoritmos resuelven exactamente los mismos pares $(s, t)$ sobre la misma estructura CSR en memoria. Tras 5 consultas de calentamiento (*warmup*), el orden de ejecución de los 5 algoritmos rápidos se aleatoriza en cada consulta con semilla fija (`seed + 1000`) para neutralizar sesgos de localidad de caché de la CPU.
- **Tamaños muestrales y validación externa:** por cada uno de los 8 criterios se ejecutan $n = 2.000$ pares emparejados para los 5 métodos rápidos (`dijkstra`, `astar_haversine`, `astar_h50`, `astar_alt`, `bidirectional`), $n = 50$ para `spfa`, $n = 15$ para `bellman_ford` en `drive` y $n = 10$ en `walk`/`bike` (tamaño muestral emparejado mínimo para aplicar el test bilateral de Wilcoxon sobre exactamente los mismos pares $(s, t)$), y **$n = 80$ consultas directas contra `networkx.dijkstra_path_length`** sobre el `MultiDiGraph` real (**640 validaciones externas totales**). Si cualquier algoritmo diverge en más de `1e-9` respecto al óptimo, el script aborta.
- **Métricas y control estadístico:** se distinguen explícitamente las **métricas algorítmicas independientes del intérprete** (nodos expandidos, aristas relajadas y porcentaje de expandidos frente a Dijkstra) de las **métricas dependientes de la implementación en CPython** (tiempo de reloj con `time.perf_counter()` en ms —media, desviación típica y mediana—, aceleración frente a Dijkstra y pico de memoria en KiB con `tracemalloc` medido en fase aislada para no distorsionar tiempos). Además se informa por separado el tiempo y la RAM del preprocesado de ALT y el p-valor del test de Wilcoxon pareado de tiempos (48 contrastes de algoritmos propios frente a `dijkstra`, más 8 frente a NetworkX).
- **Entorno de ejecución:** Python `3.11.9`, Windows 10/11 (`10.0.26300`), CPU Intel64 (16 núcleos lógicos), `63,4 GiB` RAM; librerías principales: `osmnx 2.1.2`, `networkx 3.6.1`, `numpy 2.4.6`, `pandas 3.1.2`, `scipy 1.17.1`, `matplotlib 3.11.2`, `folium 0.20.0`, `rasterio 1.4.4`, `pytest 9.2.0`.

---

## 9. Resultados

Las tablas siguientes proceden íntegra y automáticamente de la ejecución real consolidada en `../results/tablas.md` (0 discrepancias en las 640 comprobaciones contra NetworkX, `max_diff = 0,00e+00`, y 0 valores `NaN` en casos reales, Pareto y tráfico horario). Todas las figuras embebidas y enlaces a mapas interactivos resuelven a `../results/figuras/` y `../results/mapas/`.

## Red `drive`: 23039 nodos, 46334 aristas dirigidas (con elevación (dem))

### drive · criterio `distancia` (Longitud en metros)

| algoritmo         |   consultas | expandidos_media   | expandidos_mediana   | expandidos_pct_dijkstra   | relajadas_media   | relajadas_mediana   |   tiempo_ms_media |   tiempo_ms_std |   tiempo_ms_mediana |   aceleracion_vs_dijkstra | wilcoxon_p_tiempo   |   memoria_pico_kib | preproceso_s   |
|:------------------|------------:|:-------------------|:---------------------|:--------------------------|:------------------|:--------------------|------------------:|----------------:|--------------------:|--------------------------:|:--------------------|-------------------:|:---------------|
| dijkstra          |        2000 | 11689.8            | 11758.5              | 100.00                    | 23363.6           | 23322.0             |            10.044 |           6.386 |               9.714 |                     1     | —                   |             1405.2 | —              |
| astar_haversine   |        2000 | 6023.5             | 4351.5               | 51.53                     | 12027.5           | 8714.0              |             9.76  |           9.423 |               6.522 |                     1.029 | 9.84e-16            |              865.1 | —              |
| astar_h50         |        2000 | 9250.1             | 8179.5               | 79.13                     | 18462.9           | 16329.0             |            14.712 |          11.173 |              12.083 |                     0.683 | < 1e-16             |             1725.8 | —              |
| astar_alt         |        2000 | 1700.8             | 901.0                | 14.55                     | 3388.1            | 1801.0              |             7.669 |           9.149 |               4.578 |                     1.31  | < 1e-16             |              221.4 | 0.320          |
| bidirectional     |        2000 | 8022.7             | 7165.5               | 68.63                     | 16074.5           | 14333.0             |             9.879 |           7.057 |               8.621 |                     1.017 | 7.43e-02            |              894.4 | —              |
| spfa              |          50 | 272089.9           | 224838.5             | 2235.90                   | 557614.7          | 459943.0            |           141.767 |          67.682 |             118.831 |                     0.076 | 1.78e-15            |             2178.9 | —              |
| bellman_ford      |          15 | 2497931.2          | 2560895.0            | 21519.54                  | 5019432.3         | 5137482.0           |           867.071 |         146.704 |             869.822 |                     0.012 | 6.10e-05            |             2292   | —              |
| networkx_dijkstra |          80 | —                  | —                    | —                         | —                 | —                   |            31.576 |          18.388 |              33.877 |                     0.345 | 7.85e-15            |              858.4 | —              |

Validación NetworkX: 80 consultas exactas · Tablas ALT: 11.25 MiB.

![Drive distancia expandidos](../results/figuras/drive_distancia_expandidos.png)

![Drive distancia tiempo vs distancia](../results/figuras/drive_distancia_tiempo_vs_distancia.png)

![Drive distancia alt amortizacion](../results/figuras/drive_distancia_alt_amortizacion.png)

### drive · criterio `tiempo` (Tiempo a la velocidad máxima de la vía (s))

| algoritmo         |   consultas | expandidos_media   | expandidos_mediana   | expandidos_pct_dijkstra   | relajadas_media   | relajadas_mediana   |   tiempo_ms_media |   tiempo_ms_std |   tiempo_ms_mediana |   aceleracion_vs_dijkstra | wilcoxon_p_tiempo   |   memoria_pico_kib | preproceso_s   |
|:------------------|------------:|:-------------------|:---------------------|:--------------------------|:------------------|:--------------------|------------------:|----------------:|--------------------:|--------------------------:|:--------------------|-------------------:|:---------------|
| dijkstra          |        2000 | 11678.2            | 11762.5              | 100.00                    | 23191.6           | 23175.0             |            10.351 |           6.654 |              10     |                     1     | —                   |             1352.8 | —              |
| astar_haversine   |        2000 | 8020.1             | 6483.0               | 68.68                     | 15866.1           | 12784.0             |            13.181 |          11.053 |              10.288 |                     0.785 | < 1e-16             |              937.6 | —              |
| astar_h50         |        2000 | 9965.4             | 9325.5               | 85.33                     | 19755.8           | 18354.0             |            16.266 |          11.605 |              14.767 |                     0.636 | < 1e-16             |             1730.5 | —              |
| astar_alt         |        2000 | 1651.7             | 1028.5               | 14.14                     | 3205.6            | 1992.0              |             8.017 |           8.578 |               5.163 |                     1.291 | < 1e-16             |              349.1 | 0.292          |
| bidirectional     |        2000 | 6494.9             | 5301.0               | 55.62                     | 12918.0           | 10551.5             |             8.162 |           6.228 |               6.503 |                     1.268 | < 1e-16             |              761.7 | —              |
| spfa              |          50 | 123004.1           | 100076.5             | 1043.23                   | 254499.0          | 207667.5            |            63.065 |          32.27  |              51.504 |                     0.16  | 1.78e-15            |             2169.8 | —              |
| bellman_ford      |          15 | 1453496.5          | 1439770.0            | 13121.83                  | 2918957.7         | 2889121.0           |           489.702 |          57.424 |             460.948 |                     0.019 | 6.10e-05            |             2292.2 | —              |
| networkx_dijkstra |          80 | —                  | —                    | —                         | —                 | —                   |            32.755 |          19.502 |              30.356 |                     0.313 | 7.85e-15            |              862.6 | —              |

Validación NetworkX: 80 consultas exactas · Tablas ALT: 11.25 MiB.

![Drive tiempo expandidos](../results/figuras/drive_tiempo_expandidos.png)

![Drive tiempo tiempo vs distancia](../results/figuras/drive_tiempo_tiempo_vs_distancia.png)

![Drive tiempo alt amortizacion](../results/figuras/drive_tiempo_alt_amortizacion.png)

### Casos reales (drive)

| red   | caso                                  | criterio   |    coste |   longitud_m |   tiempo_s |   desnivel_pos_m |
|:------|:--------------------------------------|:-----------|---------:|-------------:|-----------:|-----------------:|
| drive | ULPGC Tafira -> Maspalomas (faro)     | distancia  | 55411.9  |      55411.9 |    2573.49 |           292.38 |
| drive | ULPGC Tafira -> Maspalomas (faro)     | tiempo     |  2239.85 |      56571   |    2239.85 |           279.26 |
| drive | Las Palmas (Santa Catalina) -> Teror  | distancia  | 20146.4  |      20146.4 |    1692.01 |           761.68 |
| drive | Las Palmas (Santa Catalina) -> Teror  | tiempo     |  1569.66 |      21429.4 |    1569.66 |           766.81 |
| drive | Las Palmas (Santa Catalina) -> Agaete | distancia  | 32576.2  |      32576.2 |    1724.46 |           528.07 |
| drive | Las Palmas (Santa Catalina) -> Agaete | tiempo     |  1669.32 |      32767.9 |    1669.32 |           530.35 |

**Mapas interactivos:** [drive_las_agaete.html](../results/mapas/drive_las_agaete.html) · [drive_las_teror.html](../results/mapas/drive_las_teror.html) · [drive_ulpgc_maspalomas.html](../results/mapas/drive_ulpgc_maspalomas.html)

### Extensión temporal: tráfico dependiente de la hora del día (`drive`, FIFO)

| caso                                  |   longitud_valle_km |   tiempo_valle_min |   longitud_punta_km |   tiempo_punta_min |   incremento_pct |   similitud_jaccard | cambia_ruta   |
|:--------------------------------------|--------------------:|-------------------:|--------------------:|-------------------:|-----------------:|--------------------:|:--------------|
| ULPGC Tafira -> Maspalomas (faro)     |               56.57 |              37.33 |               56.61 |              71.2  |             90.7 |               0.611 | True          |
| Las Palmas (Santa Catalina) -> Teror  |               21.43 |              26.16 |               21.44 |              44.71 |             70.9 |               0.116 | True          |
| Las Palmas (Santa Catalina) -> Agaete |               32.77 |              27.82 |               32.6  |              53.11 |             90.9 |               0.61  | True          |

![Drive trafico horario](../results/figuras/drive_trafico_horario.png)

**Mapas interactivos:** [drive_trafico_las_agaete.html](../results/mapas/drive_trafico_las_agaete.html) · [drive_trafico_las_teror.html](../results/mapas/drive_trafico_las_teror.html) · [drive_trafico_ulpgc_maspalomas.html](../results/mapas/drive_trafico_ulpgc_maspalomas.html)

## Red `walk`: 71901 nodos, 191668 aristas dirigidas (con elevación (dem))

### walk · criterio `distancia` (Longitud en metros)

| algoritmo         |   consultas | expandidos_media   | expandidos_mediana   | expandidos_pct_dijkstra   | relajadas_media   | relajadas_mediana   |   tiempo_ms_media |   tiempo_ms_std |   tiempo_ms_mediana |   aceleracion_vs_dijkstra | wilcoxon_p_tiempo   |   memoria_pico_kib | preproceso_s   |
|:------------------|------------:|:-------------------|:---------------------|:--------------------------|:------------------|:--------------------|------------------:|----------------:|--------------------:|--------------------------:|:--------------------|-------------------:|:---------------|
| dijkstra          |        2000 | 36714.8            | 36664.0              | 100.00                    | 97667.8           | 97250.5             |            49.466 |          29.84  |              47.427 |                     1     | —                   |             5751.7 | —              |
| astar_haversine   |        2000 | 13468.7            | 10764.0              | 36.68                     | 35819.4           | 28620.5             |            30.874 |          27.485 |              22.614 |                     1.602 | < 1e-16             |             3457.5 | —              |
| astar_h50         |        2000 | 25355.7            | 22873.0              | 69.06                     | 67332.3           | 60780.5             |            57.72  |          41.728 |              50.835 |                     0.857 | < 1e-16             |             7412.1 | —              |
| astar_alt         |        2000 | 4937.8             | 3049.5               | 13.45                     | 13328.7           | 8245.0              |            32.195 |          34.308 |              20.464 |                     1.536 | < 1e-16             |              958.4 | 1.287          |
| bidirectional     |        2000 | 23506.9            | 22000.0              | 64.03                     | 63137.7           | 58726.0             |            41.696 |          27.568 |              38.449 |                     1.186 | < 1e-16             |             3937.8 | —              |
| spfa              |          50 | 4356051.9          | 4774604.5            | 12290.14                  | 11832032.5        | 12820190.5          |          4701.27  |        1754.95  |            4928.08  |                     0.01  | 1.78e-15            |             6931.9 | —              |
| bellman_ford      |          10 | 18069130.9         | 17817506.5           | 49767.90                  | 48132584.6        | 47458048.0          |         13305.7   |        2188.66  |           13119.3   |                     0.003 | 1.95e-03            |             7113   | —              |
| networkx_dijkstra |          80 | —                  | —                    | —                         | —                 | —                   |           147.259 |          82.978 |             139.734 |                     0.348 | 7.85e-15            |             3659.5 | —              |

Validación NetworkX: 80 consultas exactas · Tablas ALT: 35.11 MiB.

![Walk distancia expandidos](../results/figuras/walk_distancia_expandidos.png)

![Walk distancia tiempo vs distancia](../results/figuras/walk_distancia_tiempo_vs_distancia.png)

![Walk distancia alt amortizacion](../results/figuras/walk_distancia_alt_amortizacion.png)

### walk · criterio `tiempo_pie_tobler` (Tiempo a pie con la función de Tobler (s))

| algoritmo         |   consultas | expandidos_media   | expandidos_mediana   | expandidos_pct_dijkstra   | relajadas_media   | relajadas_mediana   |   tiempo_ms_media |   tiempo_ms_std |   tiempo_ms_mediana |   aceleracion_vs_dijkstra | wilcoxon_p_tiempo   |   memoria_pico_kib | preproceso_s   |
|:------------------|------------:|:-------------------|:---------------------|:--------------------------|:------------------|:--------------------|------------------:|----------------:|--------------------:|--------------------------:|:--------------------|-------------------:|:---------------|
| dijkstra          |        2000 | 36662.0            | 36737.0              | 100.00                    | 97945.8           | 97898.0             |            47.475 |          28.844 |              45.985 |                     1     | —                   |             5612.6 | —              |
| astar_haversine   |        2000 | 20306.8            | 16918.5              | 55.39                     | 54363.7           | 45262.0             |            45.965 |          37.132 |              36.003 |                     1.033 | 1.52e-07            |             3643.1 | —              |
| astar_h50         |        2000 | 28737.1            | 26796.5              | 78.38                     | 76787.4           | 71677.0             |            64.202 |          44.852 |              59.897 |                     0.739 | < 1e-16             |             3980.9 | —              |
| astar_alt         |        2000 | 4894.8             | 2881.5               | 13.35                     | 13367.6           | 7885.5              |            31.548 |          35.349 |              18.894 |                     1.505 | < 1e-16             |             1079.1 | 1.266          |
| bidirectional     |        2000 | 24334.0            | 22657.0              | 66.37                     | 65590.6           | 61313.5             |            41.152 |          27.683 |              37.005 |                     1.154 | < 1e-16             |             3639.1 | —              |
| spfa              |          50 | 4499625.7          | 4728145.5            | 12729.69                  | 12243041.2        | 12745692.5          |          4434.82  |        1830.72  |            4645.97  |                     0.01  | 1.78e-15            |             7012.6 | —              |
| bellman_ford      |          10 | 20779798.6         | 20081283.5           | 56789.06                  | 55358468.2        | 53480873.0          |         14692.4   |        2950.57  |           14073.6   |                     0.003 | 1.95e-03            |             7139.1 | —              |
| networkx_dijkstra |          80 | —                  | —                    | —                         | —                 | —                   |           152.525 |          86.341 |             149.788 |                     0.324 | 7.85e-15            |             3692.4 | —              |

Validación NetworkX: 80 consultas exactas · Tablas ALT: 35.11 MiB.

![Walk tiempo pie tobler expandidos](../results/figuras/walk_tiempo_pie_tobler_expandidos.png)

![Walk tiempo pie tobler tiempo vs distancia](../results/figuras/walk_tiempo_pie_tobler_tiempo_vs_distancia.png)

![Walk tiempo pie tobler alt amortizacion](../results/figuras/walk_tiempo_pie_tobler_alt_amortizacion.png)

### Casos reales (walk)

| red   | caso                                  | criterio          |   coste |   longitud_m |   tiempo_s |   desnivel_pos_m |
|:------|:--------------------------------------|:------------------|--------:|-------------:|-----------:|-----------------:|
| walk  | ULPGC Tafira -> Maspalomas (faro)     | distancia         | 53699.4 |      53699.4 |    46093.9 |          2144.64 |
| walk  | ULPGC Tafira -> Maspalomas (faro)     | tiempo_pie_tobler | 40249.1 |      54708.4 |    40249.1 |           758.7  |
| walk  | Las Palmas (Santa Catalina) -> Teror  | distancia         | 18050.9 |      18050.9 |    15746.6 |           907.91 |
| walk  | Las Palmas (Santa Catalina) -> Teror  | tiempo_pie_tobler | 15703.1 |      18080.7 |    15703.1 |           896.61 |
| walk  | Las Palmas (Santa Catalina) -> Agaete | distancia         | 32250.1 |      32250.1 |    23640.8 |           522.1  |
| walk  | Las Palmas (Santa Catalina) -> Agaete | tiempo_pie_tobler | 23599.8 |      32385.6 |    23599.8 |           498.77 |

**Mapas interactivos:** [walk_las_agaete.html](../results/mapas/walk_las_agaete.html) · [walk_las_teror.html](../results/mapas/walk_las_teror.html) · [walk_ulpgc_maspalomas.html](../results/mapas/walk_ulpgc_maspalomas.html)

### Optimización multicriterio Pareto (walk)

| red   | par                   | caso                                  |   soluciones_escalarizacion |   soluciones_martins |   no_soportadas |   etiquetas_expandidas |   tiempo_martins_s | truncado   | motivo_truncado   |
|:------|:----------------------|:--------------------------------------|----------------------------:|---------------------:|----------------:|-----------------------:|-------------------:|:-----------|:------------------|
| walk  | distancia_vs_desnivel | ULPGC Tafira -> Maspalomas (faro)     |                          11 |                  350 |             345 |                 200000 |              0.725 | True       | max_labels        |
| walk  | distancia_vs_desnivel | Las Palmas (Santa Catalina) -> Teror  |                          11 |                  391 |             380 |                 187339 |              0.629 | False      | —                 |
| walk  | distancia_vs_desnivel | Las Palmas (Santa Catalina) -> Agaete |                          10 |                  115 |             105 |                  11982 |              0.152 | False      | —                 |

![Pareto walk distancia vs desnivel las agaete](../results/figuras/pareto_walk_distancia_vs_desnivel_las_agaete.png)

![Pareto walk distancia vs desnivel las teror](../results/figuras/pareto_walk_distancia_vs_desnivel_las_teror.png)

![Pareto walk distancia vs desnivel ulpgc maspalomas](../results/figuras/pareto_walk_distancia_vs_desnivel_ulpgc_maspalomas.png)

## Red `bike`: 59808 nodos, 132800 aristas dirigidas (con elevación (dem))

### bike · criterio `distancia` (Longitud en metros)

| algoritmo         |   consultas | expandidos_media   | expandidos_mediana   | expandidos_pct_dijkstra   | relajadas_media   | relajadas_mediana   |   tiempo_ms_media |   tiempo_ms_std |   tiempo_ms_mediana |   aceleracion_vs_dijkstra | wilcoxon_p_tiempo   |   memoria_pico_kib | preproceso_s   |
|:------------------|------------:|:-------------------|:---------------------|:--------------------------|:------------------|:--------------------|------------------:|----------------:|--------------------:|--------------------------:|:--------------------|-------------------:|:---------------|
| dijkstra          |        2000 | 29220.4            | 29428.0              | 100.00                    | 64842.7           | 65116.5             |            34.794 |          22.205 |              34.534 |                     1     | —                   |             5613.7 | —              |
| astar_haversine   |        2000 | 10709.6            | 8397.0               | 36.65                     | 23845.2           | 18883.0             |            22.135 |          19.972 |              16.153 |                     1.572 | < 1e-16             |             3456.8 | —              |
| astar_h50         |        2000 | 19972.7            | 17666.0              | 68.35                     | 44361.1           | 39234.5             |            41.218 |          31.211 |              34.048 |                     0.844 | < 1e-16             |             7410.8 | —              |
| astar_alt         |        2000 | 3828.8             | 2304.5               | 13.10                     | 8540.5            | 5233.0              |            23.538 |          24.964 |              14.715 |                     1.478 | < 1e-16             |              883.8 | 1.009          |
| bidirectional     |        2000 | 17883.9            | 16353.5              | 61.20                     | 39791.2           | 36166.0             |            28.237 |          19.887 |              25.07  |                     1.232 | < 1e-16             |             2769.4 | —              |
| spfa              |          50 | 2118349.6          | 2055414.0            | 7766.60                   | 4705628.5         | 4554104.0           |          1587.31  |         613.484 |            1456.95  |                     0.02  | 1.78e-15            |             5691.8 | —              |
| bellman_ford      |          10 | 11756891.5         | 12802344.5           | 33357.52                  | 26125420.7        | 28407222.0          |          6617.22  |        1404.26  |            7191.86  |                     0.006 | 1.95e-03            |             5885.2 | —              |
| networkx_dijkstra |          80 | —                  | —                    | —                         | —                 | —                   |            96.729 |          64.85  |              94.592 |                     0.34  | 7.85e-15            |             3662.7 | —              |

Validación NetworkX: 80 consultas exactas · Tablas ALT: 29.20 MiB.

![Bike distancia expandidos](../results/figuras/bike_distancia_expandidos.png)

![Bike distancia tiempo vs distancia](../results/figuras/bike_distancia_tiempo_vs_distancia.png)

![Bike distancia alt amortizacion](../results/figuras/bike_distancia_alt_amortizacion.png)

### bike · criterio `tiempo_bici` (Tiempo en bici con modelo de pendiente (s))

| algoritmo         |   consultas | expandidos_media   | expandidos_mediana   | expandidos_pct_dijkstra   | relajadas_media   | relajadas_mediana   |   tiempo_ms_media |   tiempo_ms_std |   tiempo_ms_mediana |   aceleracion_vs_dijkstra | wilcoxon_p_tiempo   |   memoria_pico_kib | preproceso_s   |
|:------------------|------------:|:-------------------|:---------------------|:--------------------------|:------------------|:--------------------|------------------:|----------------:|--------------------:|--------------------------:|:--------------------|-------------------:|:---------------|
| dijkstra          |        2000 | 29291.5            | 28836.5              | 100.00                    | 64703.5           | 64049.5             |            35.818 |          23.008 |              34.887 |                     1     | —                   |             5611.2 | —              |
| astar_haversine   |        2000 | 22696.5            | 20718.0              | 77.48                     | 50081.5           | 45618.5             |            48.178 |          35.036 |              43.068 |                     0.743 | < 1e-16             |             7408   | —              |
| astar_h50         |        2000 | 25964.4            | 24704.5              | 88.64                     | 57327.6           | 54287.5             |            55.273 |          37.631 |              52.12  |                     0.648 | < 1e-16             |             7410.7 | —              |
| astar_alt         |        2000 | 3552.3             | 2035.5               | 12.13                     | 7890.5            | 4604.0              |            23.072 |          27.119 |              13.886 |                     1.552 | < 1e-16             |              447.4 | 0.994          |
| bidirectional     |        2000 | 19056.3            | 17468.5              | 65.06                     | 42309.0           | 38675.5             |            30.972 |          22.285 |              27.075 |                     1.156 | < 1e-16             |             2897.6 | —              |
| spfa              |          50 | 2232268.8          | 2179009.0            | 8292.10                   | 4958702.0         | 4872408.5           |          1649.69  |         766.762 |            1438     |                     0.02  | 1.78e-15            |             5687.9 | —              |
| bellman_ford      |          10 | 14669541.1         | 15501946.5           | 44908.36                  | 32592780.7        | 34390533.5          |          8847.28  |        2034.23  |            9246.6   |                     0.005 | 1.95e-03            |             5884.1 | —              |
| networkx_dijkstra |          80 | —                  | —                    | —                         | —                 | —                   |           110.67  |          71.341 |             101.41  |                     0.321 | 7.85e-15            |             3660.5 | —              |

Validación NetworkX: 80 consultas exactas · Tablas ALT: 29.20 MiB.

![Bike tiempo bici expandidos](../results/figuras/bike_tiempo_bici_expandidos.png)

![Bike tiempo bici tiempo vs distancia](../results/figuras/bike_tiempo_bici_tiempo_vs_distancia.png)

![Bike tiempo bici alt amortizacion](../results/figuras/bike_tiempo_bici_alt_amortizacion.png)

### bike · criterio `esfuerzo_bici` (Longitud penalizada por subida: L*(1+10*pendiente+))

| algoritmo         |   consultas | expandidos_media   | expandidos_mediana   | expandidos_pct_dijkstra   | relajadas_media   | relajadas_mediana   |   tiempo_ms_media |   tiempo_ms_std |   tiempo_ms_mediana |   aceleracion_vs_dijkstra | wilcoxon_p_tiempo   |   memoria_pico_kib | preproceso_s   |
|:------------------|------------:|:-------------------|:---------------------|:--------------------------|:------------------|:--------------------|------------------:|----------------:|--------------------:|--------------------------:|:--------------------|-------------------:|:---------------|
| dijkstra          |        2000 | 29264.8            | 29312.5              | 100.00                    | 64709.8           | 64475.0             |            34.188 |          21.927 |              33.685 |                     1     | —                   |             5611.1 | —              |
| astar_haversine   |        2000 | 15686.2            | 12257.5              | 53.60                     | 34640.1           | 26850.0             |            32.325 |          27.477 |              24.785 |                     1.058 | 3.54e-14            |             3641.6 | —              |
| astar_h50         |        2000 | 22557.8            | 20196.5              | 77.08                     | 49843.6           | 44806.0             |            46.092 |          33.895 |              39.795 |                     0.742 | < 1e-16             |             7410.4 | —              |
| astar_alt         |        2000 | 3558.4             | 2022.0               | 12.16                     | 7907.0            | 4631.5              |            24.936 |          30.166 |              14.732 |                     1.371 | < 1e-16             |              267.2 | 1.048          |
| bidirectional     |        2000 | 18926.6            | 17326.5              | 64.67                     | 42020.6           | 38269.5             |            29.306 |          21.019 |              25.483 |                     1.167 | < 1e-16             |             2879.8 | —              |
| spfa              |          50 | 2163323.9          | 2066662.5            | 8049.61                   | 4799126.2         | 4596369.0           |          1466.25  |         616.589 |            1318.61  |                     0.022 | 1.78e-15            |             5680.5 | —              |
| bellman_ford      |          10 | 14508059.5         | 15713936.5           | 43838.54                  | 32234220.7        | 34933929.5          |          7445.78  |        1647.05  |            8088.1   |                     0.005 | 1.95e-03            |             5885.7 | —              |
| networkx_dijkstra |          80 | —                  | —                    | —                         | —                 | —                   |           112.954 |          74.059 |             104.804 |                     0.296 | 7.85e-15            |             3660.8 | —              |

Validación NetworkX: 80 consultas exactas · Tablas ALT: 29.20 MiB.

![Bike esfuerzo bici expandidos](../results/figuras/bike_esfuerzo_bici_expandidos.png)

![Bike esfuerzo bici tiempo vs distancia](../results/figuras/bike_esfuerzo_bici_tiempo_vs_distancia.png)

![Bike esfuerzo bici alt amortizacion](../results/figuras/bike_esfuerzo_bici_alt_amortizacion.png)

### bike · criterio `preferencia_vias_bici` (Longitud ponderada por tipo de vía (evita primarias/trunk))

| algoritmo         |   consultas | expandidos_media   | expandidos_mediana   | expandidos_pct_dijkstra   | relajadas_media   | relajadas_mediana   |   tiempo_ms_media |   tiempo_ms_std |   tiempo_ms_mediana |   aceleracion_vs_dijkstra | wilcoxon_p_tiempo   |   memoria_pico_kib | preproceso_s   |
|:------------------|------------:|:-------------------|:---------------------|:--------------------------|:------------------|:--------------------|------------------:|----------------:|--------------------:|--------------------------:|:--------------------|-------------------:|:---------------|
| dijkstra          |        2000 | 29136.4            | 28988.0              | 100.00                    | 64758.1           | 64079.0             |            34.532 |          22.169 |              33.536 |                     1     | —                   |             5613.3 | —              |
| astar_haversine   |        2000 | 12654.2            | 10723.5              | 43.43                     | 28209.8           | 23927.0             |            26.174 |          21.643 |              20.403 |                     1.319 | < 1e-16             |             3679.2 | —              |
| astar_h50         |        2000 | 20648.7            | 18844.0              | 70.87                     | 45946.2           | 41727.5             |            42.55  |          31.401 |              36.487 |                     0.812 | < 1e-16             |             7410.3 | —              |
| astar_alt         |        2000 | 3795.7             | 2283.5               | 13.03                     | 8513.0            | 5198.5              |            27.031 |          28.434 |              16.24  |                     1.278 | < 1e-16             |              983.9 | 1.015          |
| bidirectional     |        2000 | 17225.1            | 15954.5              | 59.12                     | 38385.1           | 35590.0             |            26.581 |          18.327 |              23.8   |                     1.299 | < 1e-16             |             2819.3 | —              |
| spfa              |          50 | 2326999.2          | 2256710.0            | 8470.11                   | 5148439.1         | 5027971.5           |          1923.59  |         872.406 |            1794.6   |                     0.018 | 1.78e-15            |             5695.6 | —              |
| bellman_ford      |          10 | 11290389.1         | 11676896.5           | 31711.01                  | 25089580.7        | 25969929.5          |          7124.36  |        1921.04  |            6921.42  |                     0.006 | 1.95e-03            |             5884.6 | —              |
| networkx_dijkstra |          80 | —                  | —                    | —                         | —                 | —                   |           119.313 |          77.542 |             119.293 |                     0.29  | 7.85e-15            |             3664.2 | —              |

Validación NetworkX: 80 consultas exactas · Tablas ALT: 29.20 MiB.

![Bike preferencia vias bici expandidos](../results/figuras/bike_preferencia_vias_bici_expandidos.png)

![Bike preferencia vias bici tiempo vs distancia](../results/figuras/bike_preferencia_vias_bici_tiempo_vs_distancia.png)

![Bike preferencia vias bici alt amortizacion](../results/figuras/bike_preferencia_vias_bici_alt_amortizacion.png)

### Casos reales (bike)

| red   | caso                                  | criterio              |    coste |   longitud_m |   tiempo_s |   desnivel_pos_m |
|:------|:--------------------------------------|:----------------------|---------:|-------------:|-----------:|-----------------:|
| bike  | ULPGC Tafira -> Maspalomas (faro)     | distancia             | 55661    |      55661   |   14327.8  |          1957.92 |
| bike  | ULPGC Tafira -> Maspalomas (faro)     | tiempo_bici           | 12002.5  |      57738.4 |   12002.5  |           665.84 |
| bike  | ULPGC Tafira -> Maspalomas (faro)     | esfuerzo_bici         | 64231.9  |      57706   |   12011.1  |           654.36 |
| bike  | ULPGC Tafira -> Maspalomas (faro)     | preferencia_vias_bici | 61934.2  |      56846.6 |   14735.8  |          2016    |
| bike  | Las Palmas (Santa Catalina) -> Teror  | distancia             | 18845    |      18845   |    6005.33 |           984.46 |
| bike  | Las Palmas (Santa Catalina) -> Teror  | tiempo_bici           |  5629.7  |      19323.7 |    5629.7  |           830.52 |
| bike  | Las Palmas (Santa Catalina) -> Teror  | esfuerzo_bici         | 27237.6  |      19386.3 |    5644.43 |           795.65 |
| bike  | Las Palmas (Santa Catalina) -> Teror  | preferencia_vias_bici | 21440.1  |      18939.3 |    5988.75 |           989.55 |
| bike  | Las Palmas (Santa Catalina) -> Agaete | distancia             | 32331.2  |      32331.2 |    6982.66 |           525.53 |
| bike  | Las Palmas (Santa Catalina) -> Agaete | tiempo_bici           |  6970.29 |      32345.3 |    6970.29 |           520.18 |
| bike  | Las Palmas (Santa Catalina) -> Agaete | esfuerzo_bici         | 37499.8  |      32365.8 |    6974.59 |           517.9  |
| bike  | Las Palmas (Santa Catalina) -> Agaete | preferencia_vias_bici | 48812.8  |      41507.1 |   10112.5  |          1168.58 |

**Mapas interactivos:** [bike_las_agaete.html](../results/mapas/bike_las_agaete.html) · [bike_las_teror.html](../results/mapas/bike_las_teror.html) · [bike_ulpgc_maspalomas.html](../results/mapas/bike_ulpgc_maspalomas.html)

### Optimización multicriterio Pareto (bike)

| red   | par                        | caso                                  |   soluciones_escalarizacion |   soluciones_martins |   no_soportadas |   etiquetas_expandidas |   tiempo_martins_s | truncado   | motivo_truncado   |
|:------|:---------------------------|:--------------------------------------|----------------------------:|---------------------:|----------------:|-----------------------:|-------------------:|:-----------|:------------------|
| bike  | distancia_vs_desnivel      | ULPGC Tafira -> Maspalomas (faro)     |                           9 |                  222 |             217 |                 200000 |              0.64  | True       | max_labels        |
| bike  | distancia_vs_desnivel      | Las Palmas (Santa Catalina) -> Teror  |                          10 |                  205 |             196 |                  49552 |              0.201 | False      | —                 |
| bike  | distancia_vs_desnivel      | Las Palmas (Santa Catalina) -> Agaete |                           5 |                   11 |               6 |                    582 |              0.106 | False      | —                 |
| bike  | tiempo_vs_preferencia_bici | ULPGC Tafira -> Maspalomas (faro)     |                          11 |                  267 |             263 |                 200000 |              0.633 | True       | max_labels        |
| bike  | tiempo_vs_preferencia_bici | Las Palmas (Santa Catalina) -> Teror  |                           7 |                   75 |              68 |                  17955 |              0.147 | False      | —                 |
| bike  | tiempo_vs_preferencia_bici | Las Palmas (Santa Catalina) -> Agaete |                          10 |                  471 |             468 |                 200000 |              0.605 | True       | max_labels        |

![Pareto bike distancia vs desnivel las agaete](../results/figuras/pareto_bike_distancia_vs_desnivel_las_agaete.png)

![Pareto bike distancia vs desnivel las teror](../results/figuras/pareto_bike_distancia_vs_desnivel_las_teror.png)

![Pareto bike distancia vs desnivel ulpgc maspalomas](../results/figuras/pareto_bike_distancia_vs_desnivel_ulpgc_maspalomas.png)

![Pareto bike tiempo vs preferencia bici las agaete](../results/figuras/pareto_bike_tiempo_vs_preferencia_bici_las_agaete.png)

![Pareto bike tiempo vs preferencia bici las teror](../results/figuras/pareto_bike_tiempo_vs_preferencia_bici_las_teror.png)

![Pareto bike tiempo vs preferencia bici ulpgc maspalomas](../results/figuras/pareto_bike_tiempo_vs_preferencia_bici_ulpgc_maspalomas.png)

---

## 10. Discusión

### 10.1. Equidad experimental: Dijkstra propio frente a NetworkX y búsqueda bidireccional

Un resultado fundamental de la auditoría y posterior refactorización es el impacto de implementar `dijkstra()` de forma independiente con tuplas `(d, u)` en lugar de envolver `astar()` con `h = lambda v: 0.0` y 3-tuplas. Esta corrección redujo el tiempo medio de Dijkstra en `drive/distancia` de ~21,3 ms a **10,04 ms** (más del doble de rápido) y situó nuestra implementación CSR entre **2,78× y 3,46× más rápida que `networkx.dijkstra_path_length`** en las tres redes (p. ej., 49,5 ms frente a 147,3 ms en `walk/distancia` y 34,8 ms frente a 96,7 ms en `bike/distancia`, con $p = 7{,}85 \times 10^{-15}$).

Bajo igualdad estricta de condiciones, **Dijkstra bidireccional** reduce los nodos expandidos al **55,6 %–68,6 %** y la memoria pico por consulta en un **30 %–50 %** respecto a Dijkstra unidireccional. Sin embargo, en `drive/distancia` el sobrecoste de gestionar dos colas y verificar cruces casi compensa la reducción de nodos (9,88 ms vs. 10,04 ms, `1,017×`, Wilcoxon $p = 7{,}43 \times 10^{-2}$, **no significativo** al nivel $\alpha = 0{,}05$). En cambio, en `drive/tiempo` (55,6 % de nodos, `1,268×`, $p < 10^{-16}$), `walk` (`1,15–1,19×`) y `bike` (`1,16–1,30×`), la ganancia bidireccional sí es claramente significativa porque la jerarquía viaria y el mayor tamaño del grafo reducen el volumen de las dos bolas de exploración.

Desde el punto de vista inferencial, la casi totalidad de los contrastes significativos sobre los $n = 2.000$ pares emparejados arrojan $p < 10^{-16}$ (con un máximo de $p = 1{,}52 \times 10^{-7}$ en `walk/tiempo_pie_tobler`), al igual que `spfa` ($n = 50$ pares emparejados, $p = 1{,}78 \times 10^{-15}$), `networkx_dijkstra` ($n = 80$, $p = 7{,}85 \times 10^{-15}$) y `bellman_ford` en `drive` ($n = 15$, $p = 6{,}10 \times 10^{-5}$). En consecuencia, aplicar una corrección por comparaciones múltiples de **Bonferroni** sobre los 48 tests de Wilcoxon de nuestros algoritmos ($\alpha_{\text{Bonf}} = 0{,}05/48 \approx 1{,}04 \times 10^{-3}$; o $8{,}93 \times 10^{-4}$ si se incluyen los 8 tests frente a NetworkX) mantiene **completamente inalteradas** todas estas conclusiones estadísticas (incluida la no significación de `bidirectional` en `drive/distancia`, $p = 7{,}43 \times 10^{-2}$). En `walk` y `bike`, el tamaño muestral emparejado de `bellman_ford` ($n = 10$) alcanza el suelo discreto exacto del test bilateral ($2/2^{10} = 1{,}95 \times 10^{-3}$, 10 de 10 consultas más lentas en $> 150\times$), que supera igualmente el ajuste secuencial de **Holm–Bonferroni** ($1{,}95 \times 10^{-3} < 0{,}05/7 = 7{,}14 \times 10^{-3}$), confirmando la robustez global de los resultados.

### 10.2. Ajuste de la heurística ($h_{\text{scale}}$) frente a sobrecoste en Python

La comparación entre `astar_haversine`, `astar_h50` y `dijkstra` ilustra la diferencia práctica entre **métricas independientes del intérprete** (nodos expandidos y aristas relajadas) y el **sobrecoste constante de CPython por nodo evaluado** en tiempo de reloj (ms):

- Cuando la cota $h_{\text{scale}}$ está ajustada al coste real (`walk/distancia` y `bike/distancia`), `astar_haversine` expande solo el **36,7 %** de los nodos de Dijkstra y consigue la mayor aceleración media sin preproceso (**1,60×** en `walk` y **1,57×** en `bike`, $p < 10^{-16}$). En `bike/preferencia_vias_bici` (43,4 % de nodos) sigue ganando claramente (**1,32×**).
- Cuando la cota es holgada por acotar toda la red con la velocidad máxima global —en `drive/tiempo` (autopistas de hasta 120 km/h frente a calles urbanas de 30–50 km/h) y en `bike/tiempo_bici` (bajada acotada a 40 km/h frente a 18 km/h en llano)—, `astar_haversine` sigue reduciendo los nodos expandidos (al **68,7 %** y **77,5 %**) y las aristas relajadas frente a Dijkstra, pero resulta **más lento en tiempo de reloj (ms)** (**0,785×** y **0,743×**, $p < 10^{-16}$) porque el sobrecoste constante de CPython en las llamadas trigonométricas (`sin`/`asin`/`sqrt`) y las 3-tuplas del montículo supera el ahorro de expansiones.
- La heurística de control `astar_h50` (50 % de la ortodrómica) confirma este diagnóstico: aunque reduce los nodos expandidos al **68,4 %–88,6 %**, es sistemáticamente más lenta que Dijkstra en los 8 criterios (**0,636×–0,857×**).

### 10.3. Rendimiento, memoria y amortización de ALT (8 landmarks)

`astar_alt` es el algoritmo **más robusto y consistente en poda de todo el estudio**: reduce los nodos expandidos al **12,1 %–14,6 %** de Dijkstra en los **8 criterios sin excepción**, independientemente de si el peso depende de velocidades máximas, pendiente de Tobler, esfuerzo ciclista o penalización viaria, ya que sus cotas triangulares capturan la geometría efectiva de la red (incluidos los rodeos obligados por barrancos y costa). Además, presenta la **menor memoria pico por consulta** (`221–1.079 KiB`, frente a `1.353–5.752 KiB` de Dijkstra), a cambio de mantener en RAM las tablas persistentes de landmarks (`11,25 MiB` en `drive`, `29,20 MiB` en `bike` y `35,11 MiB` en `walk`).

Un matiz interesante surge en `walk/distancia` y `bike/distancia`: aunque `astar_alt` expande casi 3 veces menos nodos que `astar_haversine` (13,5 % vs. 36,7 %) y es más rápido en **mediana** (20,5 vs. 22,6 ms en `walk`; 14,7 vs. 16,2 ms en `bike`), su **media** resulta ligeramente superior (32,2 vs. 30,9 ms en `walk`) debido a consultas muy largas donde evaluar el bucle de 8 landmarks en Python puro pesa más por nodo que Haversine. En los criterios no geométricos (`tiempo`, `tiempo_pie_tobler`, `tiempo_bici`, `esfuerzo_bici`), `astar_alt` domina ampliamente tanto en media como en mediana (**1,29×–1,55×** frente a Dijkstra).

Calculando el punto de equilibrio $Q^* = \lceil T_{\text{pre}} / (\bar{t}_{\text{Dijkstra}} - \bar{t}_{\text{ALT}}) \rceil$ a partir de los resultados reales, el preprocesado de ALT se amortiza en apenas **75–136 consultas**:

| Red / Criterio | Preproceso ALT (s) | $\bar{t}_{\text{Dijkstra}}$ (ms) | $\bar{t}_{\text{ALT}}$ (ms) | Equilibrio $Q^*$ (consultas) |
|---|---:|---:|---:|---:|
| `drive / distancia` | 0,320 | 10,044 | 7,669 | **135** |
| `drive / tiempo` | 0,292 | 10,351 | 8,017 | **126** |
| `walk / distancia` | 1,287 | 49,466 | 32,195 | **75** |
| `walk / tiempo_pie_tobler` | 1,266 | 47,475 | 31,548 | **80** |
| `bike / distancia` | 1,009 | 34,794 | 23,538 | **90** |
| `bike / tiempo_bici` | 0,994 | 35,818 | 23,072 | **79** |
| `bike / esfuerzo_bici` | 1,048 | 34,188 | 24,936 | **114** |
| `bike / preferencia_vias_bici` | 1,015 | 34,532 | 27,031 | **136** |

En cualquier servidor de rutas con miles de consultas diarias, ALT resulta rentable casi de inmediato.

### 10.4. Bellman-Ford clásico frente a SPFA

La variante con cola activa `spfa` acelera a `bellman_ford` entre **2,83× y 7,77×** (`63 ms` vs. `490 ms` en `drive/tiempo`; `1,47 s` vs. `7,45 s` en `bike/esfuerzo_bici`; `4,43 s` vs. `14,69 s` en `walk/tiempo_pie_tobler`). No obstante, en grafos viarios de gran diámetro sin pesos negativos, `spfa` sigue siendo **6×–100× más lento que Dijkstra** porque los nodos entran repetidamente en la cola FIFO (expansiones equivalentes al `1.043 %–12.730 %` de Dijkstra), mientras `bellman_ford` es **50×–330× más lento** (`0,49–14,69 s/consulta`). Ambos quedan reservados exclusivamente a problemas con aristas de peso negativo o validación académica.

### 10.5. Efecto real de la orografía y la preferencia de vías en Gran Canaria

Los casos de estudio demuestran cuantitativamente la relevancia práctica de modelar la topografía insular:

- **ULPGC Tafira → Maspalomas (a pie y en bici):** la ruta más corta en `walk` (`53,70 km`) atraviesa el interior montañoso acumulando **2.144,6 m de desnivel positivo** (`12 h 48 min`), mientras que `tiempo_pie_tobler` alarga solo **1,01 km** (`54,71 km`) pero reduce el desnivel a **758,7 m (−64,6 %)** y ahorra **1 h 37 min** (`11 h 11 min`). El mismo fenómeno se repite en `bike`: `tiempo_bici` y `esfuerzo_bici` alargan ~2,1 km frente a `distancia` (`57,7 km` vs. `55,7 km`), pero recortan el desnivel positivo de **1.957,9 m a 654,4–665,8 m (−66,6 %)** y reducen el tiempo en **39 min**.
- **Las Palmas (Santa Catalina) → Agaete (en bici):** `distancia`, `tiempo_bici` y `esfuerzo_bici` siguen el corredor costero (`~32,3 km`, `~520 m` de subida), mientras `preferencia_vias_bici` abandona la autovía/vía rápida GC-2 desviándose por carreteras interiores secundarias, aumentando la distancia a **41,51 km (+28,4 %)** y el desnivel a **1.168,6 m (+122,4 %)**. Esto evidencia que un criterio único de preferencia viaria sin pendiente puede generar rutas físicamente excesivas, justificando el enfoque biobjetivo.
- **Coche (`drive`):** optimizar `tiempo` frente a `distancia` ahorra 5,6 min en *Tafira → Maspalomas* (+1,16 km por GC-1), 2,0 min en *Santa Catalina → Teror* (+1,28 km) y 0,9 min en *Santa Catalina → Agaete* (+0,19 km), con desniveles positivos coherentes con la orografía real (`279–767 m`).

### 10.6. Optimización multicriterio Pareto: escalarización frente a Martins exacto

La comparación entre `pareto_scalarization` ($\alpha \in \{0{,}0, \dots, 1{,}0\}$) y `biobjective_dijkstra` (Martins/BOA\*) confirma una fuerte **no convexidad** del frente de Pareto en redes viarias reales:

- En los 5 casos en los que Martins completó la búsqueda exacta sin truncado (`0,11–0,63 s`), la escalarización lineal obtuvo solo **5–11 soluciones** mientras Martins halló entre **11 y 391 soluciones Pareto-óptimas** (p. ej., en *Santa Catalina → Teror*, **391** exactas vs. **11** escalarizadas en `walk` —380 no soportadas— y **205** exactas vs. **10** escalarizadas en `bike` —196 no soportadas—, ofreciendo alternativas intermedias que ahorran ~250 m de subida por ~1,8 km adicionales).
- En los 4 casos más largos o con mayor conflicto entre criterios (como *Tafira → Maspalomas* de ~56 km), Martins alcanzó el límite explícito de `200.000` etiquetas en apenas **0,61–0,73 s** (sin acercarse al *timeout* de 20 s), devolviendo entre **222 y 471 soluciones** (frente a 9–11 de la escalarización). Gracias al orden lexicográfico $(f_1, f_2)$ de Martins/BOA\* con cotas inversas exactas admisibles y consistentes, **todas las soluciones que alcanzan el destino antes del límite son Pareto-óptimas exactas**: forman un **prefijo exacto del frente** sesgado hacia valores bajos del primer objetivo $f_1$ (menor distancia o menor tiempo), omitiendo únicamente la cola de rutas más largas y llanas (o más lentas y preferentes).

### 10.7. Tráfico horario dependiente de la hora del día (FIFO)

Manteniendo la red viaria y los límites de velocidad reales de OpenStreetMap, el perfil horario de congestión (Ichoua–Gendreau–Potvin) se plantea explícitamente como un **escenario paramétrico sintético calibrado por tipo de vía** usado como análisis de sensibilidad (no telemetría real de tráfico). Bajo este modelo FIFO sobre `drive`, la congestión provoca **cambios reales de ruta óptima en los 3 casos de estudio (100 %)** entre la hora valle (03:00) y la hora punta (08:30), además de fuertes incrementos de tiempo:

- *ULPGC Tafira → Maspalomas*: de `37,33 min` a `71,20 min` (**+90,7 %**, similitud de Jaccard `0,611`).
- *Las Palmas (Santa Catalina) → Teror*: de `26,16 min` a `44,71 min` (**+70,9 %**, similitud de Jaccard **`0,116`** — cambio casi total de corredor al evitar los accesos congestionados a la GC-23/GC-3).
- *Las Palmas (Santa Catalina) → Agaete*: de `27,82 min` a `53,11 min` (**+90,9 %**, similitud de Jaccard `0,610`).

### 10.8. Limitaciones conocidas

1. **Lenguaje interpretado y separación de métricas:** los tiempos absolutos en CPython no son comparables a motores compilados en C++/Rust y su sobrecoste constante penaliza en tiempo de reloj (ms) a `astar_haversine` cuando la poda es moderada; por ello la discusión distingue entre métricas algorítmicas independientes de la implementación (nodos expandidos y aristas relajadas) y tiempos medidos en igualdad estricta de condiciones.
2. **Escenarios paramétricos frente a telemetría real:** mientras la topología viaria y los límites de velocidad son datos reales de OpenStreetMap, las velocidades ciclistas (`bici_kph`), las penalizaciones viarias (`PENALIZACION_BICI`) y el perfil horario de congestión (Ichoua–Gendreau–Potvin) son **escenarios paramétricos sintéticos calibrados por tipo de vía** usados como análisis de sensibilidad, no telemetría real de GPS ni espiras de tráfico de la DGT/Cabildo.
3. **Túneles, viaductos y ruido vertical en el DEM satelital:** Copernicus GLO-30 (30 m) es un modelo digital de superficie que mide la elevación del terreno y no la cota de la calzada, lo que introduce pendientes artificiales sobre túneles y viaductos de Gran Canaria (GC-1, GC-2, GC-3 o carretera de La Aldea, mitigadas parcialmente recortando $g(e) \in [-0{,}35, +0{,}35]$) y explica las cotas mínimas ligeramente negativas (`−1,13 m`) cerca de la costa por error vertical del modelo; además, el grafo OSMnx no modela giros prohibidos, semáforos ni cruces a nivel.
4. **Presupuesto en Martins (`max_labels = 200.000`):** en recorridos largos (>30–50 km) el frente exacto puede truncarse al alcanzar `200.000` etiquetas (registrado explícitamente en las tablas); por el orden lexicográfico $(f_1, f_2)$ de Martins/BOA\*, todas las soluciones alcanzadas antes del corte siguen siendo **Pareto-óptimas exactas** (prefijo exacto sesgado hacia valores bajos de $f_1$), omitiendo únicamente la cola de rutas más largas y llanas.

---

## 11. Conclusiones y trabajo futuro

El proyecto cumple todos los requisitos algorítmicos, experimentales y de visualización del enunciado D2 sobre la red viaria real de Gran Canaria. Se ha verificado con 640 comprobaciones exactas frente a NetworkX que las implementaciones propias sobre CSR son 100 % correctas y ~3× más rápidas que NetworkX. Empíricamente se concluye que: (i) la eficacia de A\* depende críticamente del ajuste de la cota $h_{\text{scale}}$; (ii) **ALT con 8 landmarks** ofrece la mejor combinación de poda (85–88 % menos nodos), baja RAM por consulta y amortización rápida (75–136 consultas) en todos los criterios; (iii) la integración de un MDT real de 30 m transforma radicalmente las rutas óptimas peatonales y ciclistas en una isla montañosa; y (iv) tanto el etiquetado biobjetivo de Martins como el enrutamiento horario FIFO aportan decisiones cualitativamente distintas a las soluciones escalares estáticas.

**Trabajo futuro:**
1. Implementar **Contraction Hierarchies** (Geisberger et al., 2008) para reducir los tiempos de consulta al orden de sub-milisegundos.
2. Integrar horarios reales **GTFS** de *Guaguas Municipales* y *Global* para enrutamiento multimodal a pie + transporte público (p. ej., RAPTOR o grafo tiempo-expandido).
3. Calibrar el perfil horario FIFO con datos históricos abiertos de intensidad media diaria (IMD) o telemetría real y portar el bucle crítico de CSR/heap a Cython o Rust.

---

## 12. Uso de la inteligencia artificial

- **Herramientas utilizadas:** asistentes conversacionales con soporte de desarrollo y auditoría de código (Claude de Anthropic en el borrador inicial del proyecto; Antigravity/Gemini en la auditoría técnica, refactorización, diseño de extensiones, pruebas unitarias y consolidación de la memoria con resultados reales).
- **Tareas en las que se utilizó:**
  - Auditoría crítica de la base de código inicial contra los requisitos del enunciado D2.
  - Refactorización del grafo CSR para preservar aristas paralelas, corrección de `dijkstra()` independiente, mejora de `bidirectional()`, `bellman_ford()`, `ALT` y creación de `spfa()`, `biobjective_dijkstra()` y `time_dependent_dijkstra()`.
  - Diseño del descargador reproducible del DEM Copernicus GLO-30 (`scripts/download_dem.py`), batería de 17 tests `pytest` y optimización de mapas Folium y gráficas Matplotlib.
  - Redacción asistida y estructuración de esta memoria **estrictamente a partir de las salidas reales** generadas en `results/`.
- **Errores y cuellos de botella reales detectados y corregidos durante el proceso:**
  1. **Colapso destructivo de aristas paralelas:** la implementación inicial descartaba aristas paralelas `(u, v)` quedándose solo con la más corta, lo que era subóptimo para `tiempo` y `preferencia_vias_bici` (se perdían 225 aristas en `drive` y 1.536 en `bike`); se rediseñó `RoadGraph` con soporte nativo para multigrafos y `edge_path`.
  2. **Sesgo experimental contra `dijkstra`:** inicialmente `dijkstra()` delegaba en `astar()` pagando llamadas a `lambda` y 3-tuplas en heap; al independizarlo, redujo su tiempo a la mitad y cambió la conclusión estadística sobre `bidirectional` en `drive/distancia`.
  3. **Ausencia de elevación en ejecuciones iniciales y `desnivel+ nan m`:** las pruebas previas carecían de DEM (dejando sin evaluar Tobler, `tiempo_bici` y `esfuerzo_bici` e imprimiendo `nan m` en mapas); se resolvió con Copernicus GLO-30 local y validación en 4 hitos geográficos + cruce del paralelo 28° N.
  4. **Atasco de `tracemalloc` en grafos grandes:** perfilar 5 llamadas de `bellman_ford` y 15 de `spfa` bajo `tracemalloc` bloqueó `walk/distancia` durante 39 minutos; se identificó la causa raíz y se acotó la muestra de memoria de `bellman_ford` (determinista $O(n)$) y `spfa`, añadiendo `--skip-existing` y `timeout_s` en Martins.
  5. **Docstring erróneo en `ALT`, ausencia de detección de ciclos negativos en `bellman_ford` y escape `\u00b7` en Folium:** detectados en auditoría y tests automatizados, y corregidos íntegramente.
- **Verificación y responsabilidad:** todos los resultados numéricos, tablas, gráficas y mapas proceden de ejecuciones reales sobre Gran Canaria verificadas mediante 17 tests unitarios/integración (`17 passed`) y 640 comprobaciones exactas contra NetworkX (`0` discrepancias). Los autores han revisado, ejecutado y comprenden la totalidad del código y del análisis presentado.

---

## 13. Referencias

1. Bellman, R. (1958). On a routing problem. *Quarterly of Applied Mathematics*, 16(1), 87–90.
2. Boeing, G. (2017). OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks. *Computers, Environment and Urban Systems*, 65, 126–139.
3. Copernicus Digital Elevation Model (GLO-30, 30 m). © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo el programa COPERNICUS por la Unión Europea y la Agencia Espacial Europea (ESA). Disponible en AWS Open Data Registry: https://registry.opendata.aws/copernicus-dem/
4. Dijkstra, E. W. (1959). A note on two problems in connexion with graphs. *Numerische Mathematik*, 1(1), 269–271.
5. Duan, F. (1994). About the SPFA fast algorithm. *Journal of Southwest Jiaotong University*, 29(2), 207–212.
6. Ford, L. R., Jr. (1956). *Network flow theory*. Paper P-923, RAND Corporation.
7. Geisberger, R., Sanders, P., Schultes, D., y Delling, D. (2008). Contraction hierarchies: Faster and simpler hierarchical routing in road networks. En *Experimental Algorithms (WEA 2008)*, Lecture Notes in Computer Science, vol. 5038, 319–333. Springer.
8. Goldberg, A. V., y Harrelson, C. (2005). Computing the shortest path: A\* search meets graph theory. En *Proceedings of the 16th Annual ACM-SIAM Symposium on Discrete Algorithms (SODA)*, 156–165. SIAM.
9. Hart, P. E., Nilsson, N. J., y Raphael, B. (1968). A formal basis for the heuristic determination of minimum cost paths. *IEEE Transactions on Systems Science and Cybernetics*, 4(2), 100–107.
10. Hernández Ulloa, C., Yeoh, W., Baier, J. A., Zhang, H., Suazo, L., y Koenig, S. (2020). A simple and fast bi-objective search algorithm. *Proceedings of the International Conference on Automated Planning and Scheduling (ICAPS)*, 30(1), 143–151.
11. Ichoua, S., Gendreau, M., y Potvin, J.-Y. (2003). Vehicle dispatching with time-dependent travel times. *European Journal of Operational Research*, 144(2), 379–396.
12. Martins, E. Q. V. (1984). On a multicriteria shortest path problem. *European Journal of Operational Research*, 16(2), 236–245.
13. Moore, E. F. (1959). The shortest path through a maze. En *Proceedings of an International Symposium on the Theory of Switching (Part II)*, Annals of the Computation Laboratory of Harvard University, vol. 30, 285–292. Harvard University Press.
14. OpenStreetMap contributors (2026). Datos cartográficos de Gran Canaria disponibles bajo licencia ODbL 1.0: https://www.openstreetmap.org/copyright
15. Pohl, I. (1971). Bi-directional search. En B. Meltzer y D. Michie (Eds.), *Machine Intelligence 6*, 127–140. Edinburgh University Press.
16. Tobler, W. R. (1993). *Three presentations on geographical analysis and modeling*. Technical Report 93-1, National Center for Geographic Information and Analysis (NCGIA), University of California, Santa Barbara.
