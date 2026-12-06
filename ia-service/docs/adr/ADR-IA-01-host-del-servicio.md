# ADR-IA-01 · Host del servicio de IA: CPU para la visión; el LLM se decide con su propia medición

| Campo | Valor |
|---|---|
| **Estado** | Propuesto (pendiente de aprobación del equipo y de medir el LLM en el host real) |
| **Historia** | HU-87 (SCRUM-740) · T-226 (SCRUM-764) |
| **Autora** | Estefanía López Rivas |
| **Fecha** | 2026-12-05 |

## 1. Contexto

El servicio de IA sirve dos modelos con necesidades distintas:

| Modelo | Uso | Tamaño | Llamadas por petición |
|---|---|---|---|
| `siglip2-caloriek-n5k` (SigLIP2 base 224 + cabeza CalorieK) | `POST /v1/vision/estimar` | 93.7 M parámetros, `best.pt` de 375 MB | 1 inferencia |
| Qwen3-4B-Instruct-2507 | `POST /v1/texto/estimar` y `POST /v1/asistente/responder` | 4 B parámetros (≈2.5 GB en Q4_K_M) | texto: 1 + hasta 2 por ingrediente · asistente: 2 |

Restricciones:

- El backend corta la visión a los **10 s** (timeout del adaptador, HU-74); su presupuesto total es de 13 s.
- Escenario de carga del MVP: **10 usuarios simultáneos** (criterio de HU-87).
- El servicio corre en una **red privada** junto al backend; no hace falta exponerlo.

## 2. Medición (T-229)

Prueba con `scripts/prueba_carga.py` el 2026-12-05. El modelo tiene **la misma arquitectura y tamaño que `best.pt`**
(el checkpoint pesa 375 MB, igual que el real) pero con pesos aleatorios: la latencia depende de la arquitectura, no
de los valores de los pesos. Máquina: **2 vCPU x86-64, 7 GB de RAM, sin GPU**, torch 2.15 en CPU, un worker de uvicorn.

| Prueba | Usuarios | Peticiones | p50 | p95 | p99 | Errores | Rendimiento |
|---|---|---|---|---|---|---|---|
| `/v1/vision/estimar` (foto 800×600) | 1 | 82 en 20 s | 240 ms | 304 ms | — | 0 % | 4.1 / s |
| `/v1/vision/estimar` (foto 800×600) | 10 | 254 en 60 s | 2.39 s | **3.02 s** | 3.33 s | 0 % | 4.1 / s |
| `/v1/actividad/calcular` | 10 | 9 292 en 20 s | — | 52 ms | — | 0 % | ≈ 465 / s |

Lectura: la inferencia de visión es de ≈ 0.24 s en CPU y se atiende en serie; con 10 personas a la vez cada una espera
su turno (p95 de 3 s), muy por debajo del corte de 10 s. Los reportes completos están en `reports/carga_*.json`.

**No medido aquí:** Qwen3-4B (no hay forma de descargarlo en el entorno de la medición). Con un LLM de 4 B en CPU la
generación suele ser de pocos tokens por segundo, y una descripción con 3 ingredientes hace hasta 7 llamadas.
Es la parte que puede necesitar GPU.

## 3. Decisión

1. **Visión en CPU** (imagen `panda-ia:cpu`), 1 worker, con al menos **2 vCPU y 2 GB de RAM** dedicados. Con 4 vCPU
   se puede pasar a 2 workers (cada uno carga su copia del modelo, ≈ 1.5 GB).
2. **LLM en un proceso aparte (Ollama)** con `IA_LLM=openai`. Así el servicio de IA no carga 8 GB en memoria y el LLM
   puede moverse a una máquina con GPU sin tocar el código.
3. Antes de abrir el texto y el asistente a usuarios, **medir el LLM en el host real** con
   `python scripts/prueba_carga.py --ruta texto --usuarios 10` y `scripts/evaluar_texto.py`:
   - si la p95 de `/v1/texto/estimar` ≤ 30 s (timeout del cliente del backend) → se queda en CPU;
   - si no → GPU para Ollama (la imagen `panda-ia:gpu` no hace falta: solo el contenedor de Ollama necesita GPU).

## 4. Alternativas descartadas

| Alternativa | Por qué no |
|---|---|
| GPU para todo desde el inicio | La visión no la necesita (p95 de 3 s en 2 vCPU con 10 usuarios) y una GPU es el costo más alto de la infraestructura |
| Qwen dentro del mismo proceso (`IA_LLM=transformers`) | Suma ≈ 8 GB de RAM al servicio y alarga el arranque; un fallo del LLM tumbaría también la visión |
| API externa de LLM | Enviaría descripciones de comidas a un tercero; contradice el aviso de procesamiento por terceros vigente |

## 5. Consecuencias

- Monitoreo: alerta si la p95 de visión pasa de 10 s (`IAVisionLenta`) y si los 5xx superan el 5 % en 5 min.
- Si el uso crece, el cuello de botella es la visión en serie: escalar con más vCPU y workers, o con réplicas.
- Pendiente: completar la tabla de la sección 2 con la medición de Qwen en el host elegido y cambiar el estado a
  *Aceptado*.
