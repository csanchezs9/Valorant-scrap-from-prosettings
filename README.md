# Valorant eDPI Insights

Scraper + dashboard web para analizar métricas de eDPI de jugadores pro de Valorant.

## Estructura

- `scraper.py`: extrae datos y calcula métricas.
- `data/valorant_insights.json`: dataset generado para el frontend.
- `web/index.html`: dashboard principal.
- `web/js/app.js`: lógica de render y gráficos.
- `web/css/styles.css`: estilos del dashboard.

## Requisitos

- Python 3.10+

## Instalación

```bash
pip install -r requirements.txt
```

## Generar datos

```bash
python scraper.py
```

## Levantar frontend

Desde la raíz del repo:

```bash
python -m http.server 8000
```

Luego abrir:

- `http://localhost:8000/web/`

## Nota

El dashboard está centrado en eDPI y usa métricas agregadas (`P10/P25/P50/P75/P90`, distribución, ranking por índice y recomendaciones de sensibilidad).
