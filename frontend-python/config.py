from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    backend_url: str
    youtube_service_url: str
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_url: str = "http://localhost:8550/oauth_callback"


def load_config(path: Path | None = None) -> AppConfig:
    config_path = path or Path(__file__).with_name("config.json")
    file_values: dict[str, str] = {}
    if config_path.exists():
        file_values = json.loads(config_path.read_text(encoding="utf-8"))

    def value(name: str, default: str = "") -> str:
        return os.getenv(name, file_values.get(name, default)).strip()

    backend_url = value("BACKEND_URL", "http://localhost:5000").rstrip("/")
    youtube_url = value(
        "YOUTUBE_SERVICE_URL",
        "http://localhost:5002",
    ).rstrip("/")
    if not backend_url or not youtube_url:
        raise ValueError("BACKEND_URL and YOUTUBE_SERVICE_URL are required.")

    return AppConfig(
        backend_url=backend_url,
        youtube_service_url=youtube_url,
        google_client_id=value("GOOGLE_CLIENT_ID"),
        google_client_secret=value("GOOGLE_CLIENT_SECRET"),
        google_redirect_url=value(
            "GOOGLE_REDIRECT_URL",
            "http://localhost:8550/oauth_callback",
        ),
    )
