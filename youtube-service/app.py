"""Standalone YouTube metadata and audio stream microservice."""

from __future__ import annotations

import os
import re
from typing import Any

import yt_dlp
from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")

YDL_BASE_OPTIONS = {
    "quiet": True,
    "no_warnings": True,
    "no_check_certificates": True,
    "noplaylist": True,
}


def format_duration(seconds: int | float | None) -> str:
    if not seconds:
        return ""
    minutes, remaining_seconds = divmod(int(seconds), 60)
    return f"{minutes}:{remaining_seconds:02d}"


def format_count(count: int | None) -> str:
    if not count:
        return ""
    for divisor, suffix in (
        (1_000_000_000, "B"),
        (1_000_000, "M"),
        (1_000, "K"),
    ):
        if count >= divisor:
            return f"{count / divisor:.1f}{suffix}"
    return str(count)


def video_payload(item: dict[str, Any]) -> dict[str, Any]:
    video_id = item.get("id") or item.get("url", "")
    thumbnails = item.get("thumbnails") or []
    thumbnail = item.get("thumbnail") or (
        thumbnails[-1].get("url", "") if thumbnails else ""
    )
    if not thumbnail and video_id:
        thumbnail = f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"

    duration = item.get("duration") or 0
    return {
        "id": video_id,
        "title": item.get("title") or "Unknown",
        "duration": format_duration(duration),
        "duration_sec": duration,
        "thumbnail": thumbnail,
        "channel": item.get("channel") or item.get("uploader") or "",
        "views": format_count(item.get("view_count")),
    }


def extract_entries(info: dict[str, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in info.get("entries") or []:
        if not item:
            continue
        video_id = item.get("id") or item.get("url", "")
        if not VIDEO_ID_PATTERN.fullmatch(video_id) or video_id in seen:
            continue
        seen.add(video_id)
        results.append(video_payload(item))
    return results


def extract_info(url: str, options: dict[str, Any]) -> dict[str, Any]:
    with yt_dlp.YoutubeDL(options) as ydl:
        return ydl.extract_info(url, download=False)


def require_video_id(video_id: str) -> tuple[dict[str, str], int] | None:
    if not VIDEO_ID_PATTERN.fullmatch(video_id):
        return {"error": "Invalid YouTube video ID."}, 400
    return None


def create_app() -> Flask:
    app = Flask(__name__)
    origins_value = os.getenv("CORS_ORIGINS", "*")
    origins = (
        "*"
        if origins_value.strip() == "*"
        else [origin.strip() for origin in origins_value.split(",") if origin.strip()]
    )
    CORS(app, resources={r"/api/*": {"origins": origins}})

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "youtube-service"})

    @app.get("/api/search")
    def search():
        query = request.args.get("q", "").strip()
        if not query:
            return jsonify({"error": "Query parameter 'q' is required."}), 400

        limit = min(max(request.args.get("limit", default=20, type=int), 1), 50)
        options = {
            **YDL_BASE_OPTIONS,
            "extract_flat": True,
            "default_search": f"ytsearch{limit}",
        }
        info = extract_info(f"ytsearch{limit}:{query}", options)
        return jsonify({"query": query, "results": extract_entries(info)})

    @app.get("/api/mix/<video_id>")
    def mix(video_id: str):
        validation_error = require_video_id(video_id)
        if validation_error:
            return jsonify(validation_error[0]), validation_error[1]

        options = {
            **YDL_BASE_OPTIONS,
            "noplaylist": False,
            "extract_flat": "in_playlist",
            "playlistend": 30,
        }
        for playlist_id in (f"RDMM{video_id}", f"RD{video_id}"):
            url = (
                f"https://www.youtube.com/watch?v={video_id}&list={playlist_id}"
            )
            info = extract_info(url, options)
            entries = extract_entries(info)
            if entries:
                return jsonify(
                    {
                        "title": info.get("title") or "YouTube Mix",
                        "playlist_id": info.get("id") or playlist_id,
                        "results": entries,
                    }
                )
        return jsonify({"error": "Could not load a YouTube Mix."}), 502

    @app.get("/api/info/<video_id>")
    def info(video_id: str):
        validation_error = require_video_id(video_id)
        if validation_error:
            return jsonify(validation_error[0]), validation_error[1]

        data = extract_info(
            f"https://www.youtube.com/watch?v={video_id}",
            YDL_BASE_OPTIONS,
        )
        return jsonify(video_payload(data))

    @app.get("/api/stream/<video_id>")
    def stream(video_id: str):
        validation_error = require_video_id(video_id)
        if validation_error:
            return jsonify(validation_error[0]), validation_error[1]

        options = {
            **YDL_BASE_OPTIONS,
            "format": "bestaudio[ext=m4a]/bestaudio/best",
        }
        info = extract_info(
            f"https://www.youtube.com/watch?v={video_id}",
            options,
        )
        formats = [
            item
            for item in info.get("formats") or []
            if item.get("url")
            and item.get("acodec") not in (None, "none")
            and item.get("vcodec") == "none"
        ]
        formats.sort(
            key=lambda item: (
                item.get("ext") == "m4a",
                item.get("abr") or 0,
            ),
            reverse=True,
        )
        selected = formats[0] if formats else info
        stream_url = selected.get("url")
        if not stream_url:
            return jsonify({"error": "Could not extract an audio stream URL."}), 502

        return jsonify(
            {
                "url": stream_url,
                "video_id": video_id,
                "title": info.get("title") or "",
                "mime_type": selected.get("mime_type") or "",
                "expires_in": 21600,
            }
        )

    @app.errorhandler(yt_dlp.utils.DownloadError)
    def handle_download_error(error: yt_dlp.utils.DownloadError):
        app.logger.warning("yt-dlp request failed: %s", error)
        return jsonify({"error": "YouTube could not process this request."}), 502

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        if isinstance(error, HTTPException):
            return jsonify({"error": error.description}), error.code
        app.logger.exception("Unexpected YouTube service error")
        return jsonify({"error": "Internal service error."}), 500

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "5002")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
    )
