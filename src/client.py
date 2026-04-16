import base64
import json
import time
from pathlib import Path

import requests


class LocalImageClient:
    def __init__(
        self,
        base_url: str,
        max_retries: int = 3,
        timeout_seconds: int = 180,
        steps: int = 30,
        cfg_scale: float = 6.5,
        denoising_strength: float = 0.6,
        sampler_name: str = "DPM++ 2M Karras",
        width: int = 1024,
        height: int = 1024,
        checkpoint: str = "",
        use_local_llm_analysis: bool = False,
        ollama_base_url: str = "http://127.0.0.1:11434",
        ollama_model: str = "llama3.1:8b",
        ollama_timeout_seconds: int = 40,
    ):
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.timeout_seconds = timeout_seconds
        self.steps = steps
        self.cfg_scale = cfg_scale
        self.denoising_strength = denoising_strength
        self.sampler_name = sampler_name
        self.width = width
        self.height = height
        self.checkpoint = checkpoint.strip()
        self.use_local_llm_analysis = use_local_llm_analysis
        self.ollama_base_url = ollama_base_url.rstrip("/")
        self.ollama_model = ollama_model
        self.ollama_timeout_seconds = ollama_timeout_seconds

    def get_status(self) -> dict:
        try:
            response = requests.get(f"{self.base_url}/sdapi/v1/sd-models", timeout=10)
            if response.status_code != 200:
                return {
                    "ok": False,
                    "error": f"Automatic1111 no responde correctamente ({response.status_code}).",
                }
            models = response.json() if isinstance(response.json(), list) else []
            return {"ok": True, "models": [m.get("title", "") for m in models[:8]]}
        except Exception as exc:
            return {"ok": False, "error": f"No pude conectar con Automatic1111: {exc}"}

    def suggest_styles(self, extra_prompt: str) -> dict:
        if self.use_local_llm_analysis:
            llm_result = self._suggest_styles_with_local_llm(extra_prompt)
            if llm_result.get("ok"):
                return llm_result

        clean_extra = extra_prompt.strip().lower()
        catalog = [
            "low taper fade con textura superior",
            "crop frances suave con volumen frontal",
            "side part clasico con degradado bajo",
            "wolf cut moderno con capas medias",
            "bob largo con capas livianas",
            "shag medio con movimiento natural",
        ]
        if any(token in clean_extra for token in ["formal", "oficina", "profesional"]):
            catalog = [
                "side part clasico con nuca limpia",
                "bob pulido a la clavicula",
                "corte medio peinado hacia atras",
                "long layers prolijas con puntas definidas",
            ]
        elif any(token in clean_extra for token in ["atrevido", "fashion", "editorial"]):
            catalog = [
                "mullet suave contemporaneo",
                "pixie texturizado con flequillo",
                "wolf cut pronunciado",
                "undercut discreto con volumen alto",
            ]

        return {
            "ok": True,
            "analysis": {
                "face_shape": "Analisis local visual (sin LLM)",
                "tone": "Recomendaciones guiadas por prompt del usuario",
                "styles": catalog,
                "care_tips": [
                    "Usar protector termico antes de secado.",
                    "Recortar puntas cada 4-6 semanas para mantener forma.",
                    "Aplicar productos de acabado ligeros para conservar textura.",
                ],
            },
        }

    def _suggest_styles_with_local_llm(self, extra_prompt: str) -> dict:
        prompt = (
            "Sos un estilista profesional. Responde solo JSON valido con esta estructura exacta: "
            '{"face_shape":"...","tone":"...","styles":["...","...","...","..."],"care_tips":["...","...","..."]}. '
            "No agregues markdown ni texto fuera del JSON. "
            "El usuario pide: "
            f"{extra_prompt or 'cambio de look natural y moderno'}"
        )

        payload = {
            "model": self.ollama_model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.4},
            "format": "json",
        }

        try:
            response = requests.post(
                f"{self.ollama_base_url}/api/generate",
                headers={"Content-Type": "application/json"},
                json=payload,
                timeout=self.ollama_timeout_seconds,
            )
            if response.status_code != 200:
                return {"ok": False, "error": f"Ollama devolvio {response.status_code}"}

            body = response.json() if response.content else {}
            raw_text = str(body.get("response", "")).strip()
            if not raw_text:
                return {"ok": False, "error": "Ollama no devolvio contenido"}

            parsed = json.loads(raw_text)

            styles = [str(s).strip() for s in parsed.get("styles", []) if str(s).strip()][:6]
            care_tips = [str(s).strip() for s in parsed.get("care_tips", []) if str(s).strip()][:5]

            if not styles:
                return {"ok": False, "error": "Ollama no devolvio estilos validos"}

            return {
                "ok": True,
                "analysis": {
                    "face_shape": str(parsed.get("face_shape", "No detectado")),
                    "tone": str(parsed.get("tone", "No detectado")),
                    "styles": styles,
                    "care_tips": care_tips or [
                        "Usar protector termico antes de secado.",
                        "Hidratar puntas semanalmente.",
                        "Retocar forma cada 4-6 semanas.",
                    ],
                },
            }
        except Exception as exc:
            return {"ok": False, "error": f"No pude consultar Ollama: {exc}"}

    def generate_haircut_variant(self, image_path: Path, prompt: str, negative_prompt: str) -> dict:
        image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")

        payload = {
            "init_images": [image_b64],
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "steps": self.steps,
            "cfg_scale": self.cfg_scale,
            "denoising_strength": self.denoising_strength,
            "sampler_name": self.sampler_name,
            "width": self.width,
            "height": self.height,
            "batch_size": 1,
            "n_iter": 1,
            "resize_mode": 0,
        }
        if self.checkpoint:
            payload["override_settings"] = {"sd_model_checkpoint": self.checkpoint}

        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(
                    f"{self.base_url}/sdapi/v1/img2img",
                    headers={"Content-Type": "application/json"},
                    json=payload,
                    timeout=self.timeout_seconds,
                )
                if response.status_code == 200:
                    body = response.json()
                    images = body.get("images") or []
                    if not images:
                        return {
                            "ok": False,
                            "error": "Automatic1111 no devolvio imagenes.",
                            "status_code": 500,
                        }
                    return {
                        "ok": True,
                        "image_bytes": base64.b64decode(images[0]),
                    }

                if response.status_code in {429, 500, 502, 503, 504} and attempt < self.max_retries:
                    time.sleep(1.0 + attempt)
                    continue

                return {
                    "ok": False,
                    "error": response.text[:700],
                    "status_code": response.status_code,
                }
            except Exception as exc:
                if attempt < self.max_retries:
                    time.sleep(1.0 + attempt)
                    continue
                return {
                    "ok": False,
                    "error": f"Error llamando Automatic1111: {exc}",
                    "status_code": -1,
                }
