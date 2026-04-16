import json
import mimetypes
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from PIL import Image

from client import LocalImageClient
from config import Config


PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = PROJECT_ROOT / "web"
RESULTS_DIR = PROJECT_ROOT / "results"
UPLOADS_DIR = RESULTS_DIR / "uploads"
GENERATED_DIR = RESULTS_DIR / "generated"


def ensure_png(input_path: Path, output_path: Path) -> None:
    with Image.open(input_path) as img:
        rgb = img.convert("RGB")
        rgb.save(output_path, format="PNG")


def list_gallery() -> list[dict]:
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for file in sorted(GENERATED_DIR.glob("*.png"), key=lambda f: f.stat().st_mtime, reverse=True):
        parts = file.stem.split("__")
        variant_label = parts[-1] if len(parts) > 1 else "v1"
        items.append(
            {
                "name": file.name,
                "url": f"/generated/{file.name}",
                "variant": variant_label,
                "created": int(file.stat().st_mtime),
            }
        )
    return items[:24]


class App:
    config = Config()
    client = LocalImageClient(
        base_url=config.sd_api_base_url,
        max_retries=config.max_retries,
        steps=config.sd_steps,
        cfg_scale=config.sd_cfg_scale,
        denoising_strength=config.sd_denoising_strength,
        sampler_name=config.sd_sampler,
        width=config.sd_width,
        height=config.sd_height,
        checkpoint=config.sd_checkpoint,
        use_local_llm_analysis=config.use_local_llm_analysis,
        ollama_base_url=config.ollama_base_url,
        ollama_model=config.ollama_model,
        ollama_timeout_seconds=config.ollama_timeout_seconds,
    )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            sd_status = App.client.get_status()
            self._send_json(
                200,
                {
                    "ok": True,
                    "provider": "automatic1111-local",
                    "sdApi": App.config.sd_api_base_url,
                    "sdOnline": sd_status.get("ok", False),
                    "models": sd_status.get("models", []),
                    "statusMessage": sd_status.get("error", "OK"),
                },
            )
            return

        if path == "/api/gallery":
            self._send_json(200, {"ok": True, "items": list_gallery()})
            return

        if path.startswith("/generated/"):
            self._serve_file(GENERATED_DIR / path.replace("/generated/", "", 1))
            return

        if path == "/":
            path = "/index.html"

        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/makeover":
            self._send_json(404, {"error": "Not found"})
            return

        form = self._read_multipart()
        if not form.get("ok"):
            self._send_json(400, {"error": form.get("error", "Payload invalido")})
            return

        filename = form.get("filename", "")
        file_bytes = form.get("file_bytes", b"")
        if not filename or not file_bytes:
            self._send_json(400, {"error": "Falta imagen"})
            return

        variants = form.get("variants", "1")
        try:
            variants_count = max(1, min(4, int(variants)))
        except ValueError:
            variants_count = 1

        user_prompt = str(form.get("prompt", "")).strip()

        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        GENERATED_DIR.mkdir(parents=True, exist_ok=True)

        uploaded_any_path = UPLOADS_DIR / f"{uuid4()}_{Path(filename).name}"
        uploaded_any_path.write_bytes(file_bytes)
        uploaded_png_path = UPLOADS_DIR / f"{uuid4()}.png"

        try:
            ensure_png(uploaded_any_path, uploaded_png_path)
        except Exception as exc:
            self._send_json(400, {"error": f"No pude procesar la imagen subida: {exc}"})
            return

        analysis_res = App.client.suggest_styles(user_prompt)
        if not analysis_res.get("ok"):
            self._send_json(502, {"error": analysis_res.get("error", "Fallo analisis local")})
            return

        analysis = analysis_res.get("analysis", {})
        styles = analysis.get("styles") or []
        styles = [str(s).strip() for s in styles if str(s).strip()][:6]
        if not styles:
            styles = ["fade bajo con textura", "bob largo con capas suaves", "corte medio con volumen"]

        results = []
        for i in range(variants_count):
            style_hint = styles[i % len(styles)]
            gen_prompt = (
                "photorealistic portrait, same person, keep identity, same face, same eyes, same skin tone, "
                "natural haircut makeover, realistic salon look, detailed hair strands, balanced lighting, "
                f"hair style: {style_hint}, user preference: {user_prompt or 'no extra preference'}"
            )
            negative_prompt = (
                "deformed face, extra fingers, extra limbs, bad anatomy, blurry, low quality, watermark, text, "
                "logo, cartoon, anime, plastic skin"
            )

            gen = App.client.generate_haircut_variant(
                image_path=uploaded_png_path,
                prompt=gen_prompt,
                negative_prompt=negative_prompt,
            )
            if not gen.get("ok"):
                self._send_json(502, {"error": f"Fallo generando variante {i+1}: {gen.get('error', 'Error')}"})
                return

            file_name = f"{uuid4()}__v{i+1}.png"
            out_path = GENERATED_DIR / file_name
            out_path.write_bytes(gen["image_bytes"])

            results.append(
                {
                    "variant": i + 1,
                    "style": style_hint,
                    "url": f"/generated/{file_name}",
                    "downloadName": file_name,
                }
            )

        self._send_json(
            200,
            {
                "ok": True,
                "analysis": {
                    "face_shape": analysis.get("face_shape", "No detectado"),
                    "tone": analysis.get("tone", "No detectado"),
                    "styles": styles,
                    "care_tips": analysis.get("care_tips") or [],
                },
                "variants": results,
            },
        )

    def _read_multipart(self) -> dict:
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type.lower():
            return {"ok": False, "error": "Content-Type invalido"}

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return {"ok": False, "error": "Content-Length invalido"}

        raw_body = self.rfile.read(length)
        message = BytesParser(policy=default).parsebytes(
            f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + raw_body
        )
        if not message.is_multipart():
            return {"ok": False, "error": "Payload multipart invalido"}

        payload = {"ok": True}
        for part in message.iter_parts():
            if part.get_content_disposition() != "form-data":
                continue
            name = part.get_param("name", header="content-disposition")
            if not name:
                continue

            if name == "image":
                payload["filename"] = part.get_filename() or "upload.png"
                payload["file_bytes"] = part.get_payload(decode=True) or b""
            elif name in {"prompt", "variants"}:
                payload[name] = (part.get_payload(decode=True) or b"").decode("utf-8", errors="ignore")

        return payload

    def _serve_static(self, path: str) -> None:
        relative = path.lstrip("/")
        file_path = (WEB_ROOT / relative).resolve()
        if WEB_ROOT not in file_path.parents and file_path != WEB_ROOT:
            self._send_json(403, {"error": "Forbidden"})
            return
        self._serve_file(file_path)

    def _serve_file(self, file_path: Path) -> None:
        if not file_path.exists() or not file_path.is_file():
            self._send_json(404, {"error": "Archivo no encontrado"})
            return
        content_type, _ = mimetypes.guess_type(str(file_path))
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        return


def run_server() -> None:
    config = Config()
    server = ThreadingHTTPServer(("127.0.0.1", config.port), Handler)
    print(f"Hair Style Studio en http://127.0.0.1:{config.port}")
    server.serve_forever()
