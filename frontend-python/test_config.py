import json

from api_client import track_payload
from config import load_config


def test_load_config_from_json(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "BACKEND_URL": "https://backend.example/",
                "YOUTUBE_SERVICE_URL": "https://youtube.example/",
            }
        ),
        encoding="utf-8",
    )

    config = load_config(path)

    assert config.backend_url == "https://backend.example"
    assert config.youtube_service_url == "https://youtube.example"


def test_track_payload_supports_youtube_and_backend_shapes():
    payload = track_payload(
        {
            "id": "abcdefghijk",
            "title": "Song",
            "channel": "Artist",
            "thumbnail": "https://example/image.jpg",
            "duration": "3:12",
        }
    )

    assert payload["videoId"] == "abcdefghijk"
    assert payload["title"] == "Song"
