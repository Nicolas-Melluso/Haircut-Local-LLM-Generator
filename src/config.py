import os
from dotenv import load_dotenv


class Config:
    def __init__(self) -> None:
        load_dotenv()
        self.sd_api_base_url = os.getenv("SD_API_BASE_URL", "http://127.0.0.1:7860").strip()
        self.sd_checkpoint = os.getenv("SD_CHECKPOINT", "").strip()
        self.sd_sampler = os.getenv("SD_SAMPLER", "DPM++ 2M Karras").strip() or "DPM++ 2M Karras"
        self.sd_steps = int(os.getenv("SD_STEPS", "30"))
        self.sd_cfg_scale = float(os.getenv("SD_CFG_SCALE", "6.5"))
        self.sd_denoising_strength = float(os.getenv("SD_DENOISING_STRENGTH", "0.6"))
        self.sd_width = int(os.getenv("SD_WIDTH", "1024"))
        self.sd_height = int(os.getenv("SD_HEIGHT", "1024"))
        self.use_local_llm_analysis = os.getenv("USE_LOCAL_LLM_ANALYSIS", "false").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        self.ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip()
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.1:8b").strip() or "llama3.1:8b"
        self.ollama_timeout_seconds = int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "40"))
        self.port = int(os.getenv("PORT", "8030"))
        self.max_retries = int(os.getenv("MAX_RETRIES", "3"))
        self._validate()

    def _validate(self) -> None:
        if not self.sd_api_base_url:
            raise SystemExit("Falta SD_API_BASE_URL en .env")

        if self.sd_steps < 1 or self.sd_steps > 80:
            raise SystemExit("SD_STEPS debe estar entre 1 y 80")

        if self.sd_cfg_scale < 1.0 or self.sd_cfg_scale > 20.0:
            raise SystemExit("SD_CFG_SCALE debe estar entre 1.0 y 20.0")

        if self.sd_denoising_strength <= 0.0 or self.sd_denoising_strength > 1.0:
            raise SystemExit("SD_DENOISING_STRENGTH debe estar entre 0.01 y 1.0")

        if self.sd_width < 256 or self.sd_height < 256:
            raise SystemExit("SD_WIDTH y SD_HEIGHT deben ser >= 256")

        if self.use_local_llm_analysis and not self.ollama_base_url:
            raise SystemExit("USE_LOCAL_LLM_ANALYSIS=true pero falta OLLAMA_BASE_URL")

        if self.ollama_timeout_seconds < 5 or self.ollama_timeout_seconds > 300:
            raise SystemExit("OLLAMA_TIMEOUT_SECONDS debe estar entre 5 y 300")
