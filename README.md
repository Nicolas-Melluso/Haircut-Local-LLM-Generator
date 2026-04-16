# hair-style-studio

Aplicacion web para sugerir cortes de cabello y generar de 1 a 4 variantes visuales de forma local con GPU, sin depender de APIs pagas.

![alt text](image.png)

## Arquitectura (todo local)

- Frontend + backend ligero: este proyecto (`hair-style-studio`) en `http://127.0.0.1:8030`.
- Generacion de imagen: Automatic1111 API en `http://127.0.0.1:7860`.
- Sugerencia de estilos (opcional): LLM local via Ollama en `http://127.0.0.1:11434`.

Si Ollama no esta disponible, el backend usa fallback local para sugerencias de estilos.

## Que hace

- Sube una imagen de rostro humano.
- Genera sugerencias de estilo con LLM local opcional (Ollama) o fallback local sin LLM.
- Genera entre 1 y 4 variantes del look con Automatic1111 (img2img).
- Muestra galeria reciente y permite descargar cada resultado.

## Requisitos de hardware y procesamiento

### Minimo funcional

- GPU NVIDIA con al menos 8 GB de VRAM (recomendado 12+ GB para 1024x1024).
- RAM: 16 GB.
- CPU: 6 nucleos.
- Disco libre: 25+ GB (Automatic1111 + modelos + caches).

### Recomendado (fluido)

- GPU NVIDIA 16-24+ GB VRAM (ej: RTX 4090 / 5090).
- RAM: 32 GB.
- CPU: 8+ nucleos.
- Disco libre: 60+ GB.

### Tiempos aproximados por variante

- 1024x1024, SDXL Turbo, 8 pasos, 1 variante: 10-45s segun GPU.
- 4 variantes: 4x el tiempo aproximado.
- Primera corrida del dia puede ser mas lenta por carga de modelo.

## Requisitos de software

- Python 3.10+
- Git
- Automatic1111 WebUI en modo API
- (Opcional) Ollama para analisis con LLM local

## 1- Levantar Ollama (opcional, analisis LLM local)

Windows:

```bash
winget install --id Ollama.Ollama -e --accept-package-agreements --accept-source-agreements
```

Si `ollama` no queda en PATH, usar ruta absoluta:

```bash
"C:/Users/<TU_USUARIO>/AppData/Local/Programs/Ollama/ollama.exe" list
```

Iniciar servicio (si no esta ya levantado):

```bash
ollama serve
```

Descargar modelo recomendado para este proyecto:

```bash
ollama pull llama3.1:8b
```

Verificar:

```bash
curl http://127.0.0.1:11434/api/tags
```

## 2- Levantar Automatic1111 (generacion de imagen)

Linux/macOS:

```bash
./webui.sh --api
```

Windows:

```bash
webui-user.bat --api
```

Para GPUs nuevas (por ejemplo RTX 5090) puede ser necesario:

```bash
webui-user.bat --api --skip-torch-cuda-test --no-half
```

Verificar:

```bash
curl http://127.0.0.1:7860/sdapi/v1/sd-models
```

## 3- Configurar y ejecutar hair-style-studio

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
python src/main.py
```

Abrir: `http://127.0.0.1:8030`

## Configuracion recomendada (.env)

Estas variables estan pensadas para SDXL Turbo + LLM local:

```bash
SD_API_BASE_URL=http://127.0.0.1:7860
SD_CHECKPOINT=sd_xl_turbo_1.0_fp16.safetensors
SD_SAMPLER=Euler a
SD_STEPS=8
SD_CFG_SCALE=1.5
SD_DENOISING_STRENGTH=0.5
SD_WIDTH=1024
SD_HEIGHT=1024

USE_LOCAL_LLM_ANALYSIS=true
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.1:8b
OLLAMA_TIMEOUT_SECONDS=40

MAX_RETRIES=3
PORT=8030
```

## Chequeo rapido de salud

1. Hair Style Studio:

```bash
curl http://127.0.0.1:8030/api/health
```

2. Automatic1111:

```bash
curl http://127.0.0.1:7860/sdapi/v1/sd-models
```

3. Ollama:

```bash
curl http://127.0.0.1:11434/api/tags
```

## Variables de entorno

- `SD_API_BASE_URL`: URL de Automatic1111 (default `http://127.0.0.1:7860`)
- `SD_CHECKPOINT`: checkpoint exacto a usar. Por defecto este proyecto usa `sd_xl_turbo_1.0_fp16.safetensors`
- `SD_SAMPLER`: sampler. Para SDXL Turbo conviene `Euler a`
- `SD_STEPS`: pasos de inferencia. Para SDXL Turbo conviene un valor bajo, por ejemplo `8`
- `SD_CFG_SCALE`: guidance scale. Para SDXL Turbo conviene un valor bajo, por ejemplo `1.5`
- `SD_DENOISING_STRENGTH`: fuerza de img2img (0.01-1.0)
- `SD_WIDTH` / `SD_HEIGHT`: resolucion de salida
- `USE_LOCAL_LLM_ANALYSIS`: `true/false` para usar analisis con Ollama
- `OLLAMA_BASE_URL`: URL de Ollama local (default `http://127.0.0.1:11434`)
- `OLLAMA_MODEL`: modelo local para sugerencias (ej: `llama3.1:8b`)
- `OLLAMA_TIMEOUT_SECONDS`: timeout para llamadas al LLM local
- `MAX_RETRIES`: reintentos HTTP al motor local
- `PORT`: puerto de esta app

## Troubleshooting

### Error CUDA: `no kernel image is available for execution on the device`

Suele aparecer con GPUs nuevas y versiones antiguas de torch.

Solucion (en el venv de Automatic1111):

```bash
venv/Scripts/pip.exe install --pre --upgrade torch torchvision torchaudio --index-url https://download.pytorch.org/whl/nightly/cu128
```

Reiniciar Automatic1111 luego de actualizar.

### Error NaNs en Unet

Iniciar Automatic1111 con:

```bash
--no-half
```

### Ollama instalado pero comando no encontrado

Usar ruta absoluta:

```bash
"C:/Users/<TU_USUARIO>/AppData/Local/Programs/Ollama/ollama.exe"
```

### `USE_LOCAL_LLM_ANALYSIS=true` pero Ollama no responde

La app no se cae: usa fallback local sin LLM para sugerencias.

## Notas operativas

- El backend chequea si Automatic1111 esta online en `/api/health`.
- Si la API local no responde, veras el mensaje en estado y analisis.
- Las imagenes se guardan en `results/generated` y uploads temporales en `results/uploads`.
- Si usas 4 variantes en 1024x1024, el uso de VRAM y tiempo sube de forma casi lineal.
