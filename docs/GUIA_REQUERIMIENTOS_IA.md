# Cómo ejecutar el modelo de IA de Panda

Dec 9, 2026 · @estefania

## Requisitos previos

El servicio corre en Windows con Python 3.12 y descarga solo el modelo `best.pt` (375 MB) desde el release `modelo-v1`; no va en Git.

| Qué | Dónde |
| --- | --- |
| Proyecto | `C:\Users\Estefania\Desktop\Panda` (rama `develop`) |
| Entorno virtual de la IA | `C:\Users\Estefania\Desktop\entrega\.venv` |
| Carpeta del modelo | `C:\modelos\cache\best.pt` (se crea sola) |
| Configuración | `ia-service\.env` (no se sube a Git) |
| Ollama (solo para texto y asistente) | Instalado, con el modelo `qwen3:4b-instruct-2507-q4_K_M` |

Contenido de `ia-service\.env`:

```
IA_API_KEYS=<tu clave>
IA_MODELO=siglip
IA_MODELO_URL=https://github.com/Ludwig-Ivan/Panda/releases/download/modelo-v1/best.pt
IA_MODELO_SHA256=95cff0515105e5774a0a8ff63a3a686373469dd9ae9ecf624e088e1f07c1c7c6
IA_MODELO_DIR=C:/modelos/cache
IA_MODELO_ARCHIVO=best.pt
IA_FILTRO_COMIDA=siglip
IA_LLM=openai
IA_LLM_URL=http://localhost:11434/v1
IA_LLM_MODELO=qwen3:4b-instruct-2507-q4_K_M
IA_LLM_TIMEOUT_S=180
IA_USDA_API_KEY=<tu clave de USDA>
```

## Pasos para ejecutar el servicio

Abre una terminal CMD y escribe cada orden por separado, presionando Enter después de cada una.

1. Actualiza el proyecto:

   ```
   cd C:\Users\Estefania\Desktop\Panda
   git checkout develop
   git pull
   ```
2. Activa el entorno virtual de la IA:

   ```
   C:\Users\Estefania\Desktop\entrega\.venv\Scripts\activate
   ```
3. Entra a la carpeta del servicio (si ejecutas desde otra carpeta sale `No module named 'app'`):

   ```
   cd ia-service
   ```
4. Solo la primera vez, o si falta un módulo, instala las dependencias:

   ```
   pip install -r requirements\base.txt
   ```
5. Si usarás texto o asistente, comprueba que Ollama tiene el modelo:

   ```
   ollama list
   ```

   Si no aparece `qwen3:4b-instruct-2507-q4_K_M`, descárgalo con `ollama pull qwen3:4b-instruct-2507-q4_K_M`.
6. Arranca el servicio:

   ```
   uvicorn app.main:create_app --factory --port 8100
   ```

   La primera vez descarga `best.pt` y el filtro SigLIP2; tarda varios minutos. Está listo cuando el log dice que cargó la visión y el filtro.
7. Abre en el navegador:
   - Página de prueba: http://localhost:8100/demo
   - Documentación de la API: http://localhost:8100/docs
   - Estado: http://localhost:8100/ready (debe decir `"status":"ok"`)
8. En `/demo`, escribe tu clave (`IA_API_KEYS`), sube una foto de comida o escribe una descripción y presiona estimar.

Para detener el servicio presiona **Ctrl + C** en la terminal.

## Solución de problemas

| Síntoma | Causa | Qué hacer |
| --- | --- | --- |
| `No module named 'app'` | Estás fuera de `ia-service` | `cd ia-service` y vuelve a arrancar |
| `No module named 'prometheus_client'` u otro módulo | Faltan dependencias | `pip install -r requirements\base.txt` |
| `uvicorn` no se reconoce | El entorno virtual no está activo | Repite el paso 2 |
| La demo dice «clave inválida» | La clave no coincide con `IA_API_KEYS` | Copia la clave exacta de tu `.env` |
| Error de SHA o el modelo no carga | `best.pt` incompleto o distinto | Borra `C:\modelos\cache\best.pt` y arranca de nuevo para que se descargue |
| El texto tarda y falla por tiempo | Ollama es lento en CPU | Deja `IA_LLM_TIMEOUT_S=180` y revisa que Ollama esté abierto |
| El texto responde `FOOD_NOT_FOUND` | Sin BAM ni clave de USDA | Pon `IA_USDA_API_KEY` en el `.env` o copia `BAM.xlsx` a `ia-service\datos-privados\` |
| Una foto responde `NO_FOOD_DETECTED` | El filtro decidió que no es comida | Es correcto; prueba con otra foto de un platillo |
| No encuentra el `.env` tras cambiar de rama | Lo borraste o quedó en otra carpeta | Restaura el respaldo `Desktop\env-respaldo.txt` en `ia-service\.env` |
