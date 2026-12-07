# datos-privados/

Archivos que el servicio de IA necesita pero que **no se versionan** (licencia o tamaño).
`docker-compose.yml` monta esta carpeta en `/datos` (solo lectura).

| Archivo | Para qué | De dónde sale |
|---|---|---|
| `BAM.xlsx` | Tabla de composición de alimentos para `/v1/texto/estimar` | Carpeta compartida del equipo (pídela a Estefanía) |

Sin `BAM.xlsx` y sin `IA_USDA_API_KEY` la estimación por texto responde `422 FOOD_NOT_FOUND`.