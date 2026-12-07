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

Figuras: `figuras/drive_distancia_expandidos.png`, `figuras/drive_distancia_tiempo_vs_distancia.png`, `figuras/drive_distancia_alt_amortizacion.png`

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

Figuras: `figuras/drive_tiempo_expandidos.png`, `figuras/drive_tiempo_tiempo_vs_distancia.png`, `figuras/drive_tiempo_alt_amortizacion.png`

### Casos reales (drive)

| red   | caso                                  | criterio   |    coste |   longitud_m |   tiempo_s |   desnivel_pos_m |
|:------|:--------------------------------------|:-----------|---------:|-------------:|-----------:|-----------------:|
| drive | ULPGC Tafira -> Maspalomas (faro)     | distancia  | 55411.9  |      55411.9 |    2573.49 |           292.38 |
| drive | ULPGC Tafira -> Maspalomas (faro)     | tiempo     |  2239.85 |      56571   |    2239.85 |           279.26 |
| drive | Las Palmas (Santa Catalina) -> Teror  | distancia  | 20146.4  |      20146.4 |    1692.01 |           761.68 |
| drive | Las Palmas (Santa Catalina) -> Teror  | tiempo     |  1569.66 |      21429.4 |    1569.66 |           766.81 |
| drive | Las Palmas (Santa Catalina) -> Agaete | distancia  | 32576.2  |      32576.2 |    1724.46 |           528.07 |
| drive | Las Palmas (Santa Catalina) -> Agaete | tiempo     |  1669.32 |      32767.9 |    1669.32 |           530.35 |

Mapas interactivos en `mapas/drive_*.html`

### Extensión temporal: tráfico dependiente de la hora del día (`drive`, FIFO)

| caso                                  |   longitud_valle_km |   tiempo_valle_min |   longitud_punta_km |   tiempo_punta_min |   incremento_pct |   similitud_jaccard | cambia_ruta   |
|:--------------------------------------|--------------------:|-------------------:|--------------------:|-------------------:|-----------------:|--------------------:|:--------------|
| ULPGC Tafira -> Maspalomas (faro)     |               56.57 |              37.33 |               56.61 |              71.2  |             90.7 |               0.611 | True          |
| Las Palmas (Santa Catalina) -> Teror  |               21.43 |              26.16 |               21.44 |              44.71 |             70.9 |               0.116 | True          |
| Las Palmas (Santa Catalina) -> Agaete |               32.77 |              27.82 |               32.6  |              53.11 |             90.9 |               0.61  | True          |

Figura: `figuras/drive_trafico_horario.png` · Mapas: `mapas/drive_trafico_*.html`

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

Figuras: `figuras/walk_distancia_expandidos.png`, `figuras/walk_distancia_tiempo_vs_distancia.png`, `figuras/walk_distancia_alt_amortizacion.png`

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

Figuras: `figuras/walk_tiempo_pie_tobler_expandidos.png`, `figuras/walk_tiempo_pie_tobler_tiempo_vs_distancia.png`, `figuras/walk_tiempo_pie_tobler_alt_amortizacion.png`

### Casos reales (walk)

| red   | caso                                  | criterio          |   coste |   longitud_m |   tiempo_s |   desnivel_pos_m |
|:------|:--------------------------------------|:------------------|--------:|-------------:|-----------:|-----------------:|
| walk  | ULPGC Tafira -> Maspalomas (faro)     | distancia         | 53699.4 |      53699.4 |    46093.9 |          2144.64 |
| walk  | ULPGC Tafira -> Maspalomas (faro)     | tiempo_pie_tobler | 40249.1 |      54708.4 |    40249.1 |           758.7  |
| walk  | Las Palmas (Santa Catalina) -> Teror  | distancia         | 18050.9 |      18050.9 |    15746.6 |           907.91 |
| walk  | Las Palmas (Santa Catalina) -> Teror  | tiempo_pie_tobler | 15703.1 |      18080.7 |    15703.1 |           896.61 |
| walk  | Las Palmas (Santa Catalina) -> Agaete | distancia         | 32250.1 |      32250.1 |    23640.8 |           522.1  |
| walk  | Las Palmas (Santa Catalina) -> Agaete | tiempo_pie_tobler | 23599.8 |      32385.6 |    23599.8 |           498.77 |

Mapas interactivos en `mapas/walk_*.html`

### Optimización multicriterio Pareto (walk)

| red   | par                   | caso                                  |   soluciones_escalarizacion |   soluciones_martins |   no_soportadas |   etiquetas_expandidas |   tiempo_martins_s | truncado   | motivo_truncado   |
|:------|:----------------------|:--------------------------------------|----------------------------:|---------------------:|----------------:|-----------------------:|-------------------:|:-----------|:------------------|
| walk  | distancia_vs_desnivel | ULPGC Tafira -> Maspalomas (faro)     |                          11 |                  350 |             345 |                 200000 |              0.725 | True       | max_labels        |
| walk  | distancia_vs_desnivel | Las Palmas (Santa Catalina) -> Teror  |                          11 |                  391 |             380 |                 187339 |              0.629 | False      | —                 |
| walk  | distancia_vs_desnivel | Las Palmas (Santa Catalina) -> Agaete |                          10 |                  115 |             105 |                  11982 |              0.152 | False      | —                 |

Figuras: `figuras/pareto_walk_*.png`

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

Figuras: `figuras/bike_distancia_expandidos.png`, `figuras/bike_distancia_tiempo_vs_distancia.png`, `figuras/bike_distancia_alt_amortizacion.png`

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

Figuras: `figuras/bike_tiempo_bici_expandidos.png`, `figuras/bike_tiempo_bici_tiempo_vs_distancia.png`, `figuras/bike_tiempo_bici_alt_amortizacion.png`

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

Figuras: `figuras/bike_esfuerzo_bici_expandidos.png`, `figuras/bike_esfuerzo_bici_tiempo_vs_distancia.png`, `figuras/bike_esfuerzo_bici_alt_amortizacion.png`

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

Figuras: `figuras/bike_preferencia_vias_bici_expandidos.png`, `figuras/bike_preferencia_vias_bici_tiempo_vs_distancia.png`, `figuras/bike_preferencia_vias_bici_alt_amortizacion.png`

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

Mapas interactivos en `mapas/bike_*.html`

### Optimización multicriterio Pareto (bike)

| red   | par                        | caso                                  |   soluciones_escalarizacion |   soluciones_martins |   no_soportadas |   etiquetas_expandidas |   tiempo_martins_s | truncado   | motivo_truncado   |
|:------|:---------------------------|:--------------------------------------|----------------------------:|---------------------:|----------------:|-----------------------:|-------------------:|:-----------|:------------------|
| bike  | distancia_vs_desnivel      | ULPGC Tafira -> Maspalomas (faro)     |                           9 |                  222 |             217 |                 200000 |              0.64  | True       | max_labels        |
| bike  | distancia_vs_desnivel      | Las Palmas (Santa Catalina) -> Teror  |                          10 |                  205 |             196 |                  49552 |              0.201 | False      | —                 |
| bike  | distancia_vs_desnivel      | Las Palmas (Santa Catalina) -> Agaete |                           5 |                   11 |               6 |                    582 |              0.106 | False      | —                 |
| bike  | tiempo_vs_preferencia_bici | ULPGC Tafira -> Maspalomas (faro)     |                          11 |                  267 |             263 |                 200000 |              0.633 | True       | max_labels        |
| bike  | tiempo_vs_preferencia_bici | Las Palmas (Santa Catalina) -> Teror  |                           7 |                   75 |              68 |                  17955 |              0.147 | False      | —                 |
| bike  | tiempo_vs_preferencia_bici | Las Palmas (Santa Catalina) -> Agaete |                          10 |                  471 |             468 |                 200000 |              0.605 | True       | max_labels        |

Figuras: `figuras/pareto_bike_*.png`
