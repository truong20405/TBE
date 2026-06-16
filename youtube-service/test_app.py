from unittest.mock import patch

from app import create_app


def test_health():
    client = create_app().test_client()

    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json()["service"] == "youtube-service"


def test_search_requires_query():
    client = create_app().test_client()

    response = client.get("/api/search")

    assert response.status_code == 400


def test_search_returns_normalized_results():
    client = create_app().test_client()
    fake_result = {
        "entries": [
            {
                "id": "abcdefghijk",
                "title": "Test song",
                "duration": 125,
                "channel": "Test channel",
                "view_count": 1200,
            }
        ]
    }

    with patch("app.extract_info", return_value=fake_result):
        response = client.get("/api/search?q=test")

    assert response.status_code == 200
    song = response.get_json()["results"][0]
    assert song["duration"] == "2:05"
    assert song["views"] == "1.2K"


def test_rejects_invalid_video_id():
    client = create_app().test_client()

    response = client.get("/api/stream/not-valid")

    assert response.status_code == 400
