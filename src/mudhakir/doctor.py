import os
import shutil
import subprocess
import sys

import httpx

from mudhakir.config import Settings


def diagnostics(cfg: Settings) -> list[tuple[str, bool, str]]:
    tess = shutil.which("tesseract")
    langs = []
    if tess:
        try:
            langs = subprocess.run(
                [tess, "--list-langs"], capture_output=True, text=True, timeout=5
            ).stdout.splitlines()
        except (OSError, subprocess.TimeoutExpired):
            pass
    server = False
    models: set[str] = set()
    url = cfg.endpoint if cfg.provider == "ollama" and not cfg.remote else "http://localhost:11434"
    try:
        with httpx.Client(timeout=3, trust_env=False, follow_redirects=False) as client:
            data = client.get(url + "/api/tags").raise_for_status().json()
            models = {str(m["name"]) for m in data["models"]}
            server = True
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        pass
    model = cfg.model if cfg.provider == "ollama" else "qwen2.5:3b"
    return [
        (
            "Groq (optional)",
            bool(os.environ.get("GROQ_API_KEY", "").strip()),
            "اختياري / Set GROQ_API_KEY",
        ),
        ("Python ≥ 3.11", sys.version_info >= (3, 11), "حدّث بايثون / Upgrade Python"),
        ("Tesseract", bool(tess), "ثبّت / Install tesseract-ocr"),
        ("ara", "ara" in langs, "ثبّت / Install tesseract-ocr-ara"),
        ("Ollama", server, "شغّل / Run ollama serve"),
        (
            model,
            model in models or model + ":latest" in models,
            "نزّل النموذج / Run ollama pull " + model,
        ),
    ]
