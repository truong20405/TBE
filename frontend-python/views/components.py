from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Any

import flet as ft

BG = "#070A12"
SURFACE = "#101522"
SURFACE_ALT = "#171D2D"
BORDER = "#293249"
TEXT = "#F4F7FF"
MUTED = "#9099AD"
ACCENT = "#35F2C1"
PURPLE = "#8C7BFF"
DANGER = "#FF5F79"


def panel(content: ft.Control, *, padding: int = 20) -> ft.Container:
    return ft.Container(
        content=content,
        padding=padding,
        bgcolor=SURFACE,
        border=ft.Border.all(1, BORDER),
        border_radius=18,
    )


def nav_button(
    label: str,
    icon: ft.IconData,
    active: bool,
    on_click: Callable[..., Any],
) -> ft.Button:
    return ft.Button(
        content=label,
        icon=icon,
        on_click=on_click,
        bgcolor=ACCENT if active else SURFACE_ALT,
        color=BG if active else TEXT,
        elevation=0,
    )


def metric_card(
    label: str,
    value: Any,
    icon: ft.IconData,
    color: str = ACCENT,
) -> ft.Container:
    return ft.Container(
        col={"xs": 12, "sm": 6, "lg": 3},
        content=ft.Column(
            [
                ft.Icon(icon, color=color, size=24),
                ft.Text(str(value), size=28, weight=ft.FontWeight.BOLD, color=TEXT),
                ft.Text(label, color=MUTED),
            ],
            spacing=6,
        ),
        padding=18,
        bgcolor=SURFACE,
        border=ft.Border.all(1, BORDER),
        border_radius=16,
    )


def empty_state(message: str, icon: ft.IconData = ft.Icons.MUSIC_OFF) -> ft.Control:
    return panel(
        ft.Column(
            [
                ft.Icon(icon, color=MUTED, size=42),
                ft.Text(message, color=MUTED, text_align=ft.TextAlign.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
    )


def track_tile(
    track: dict[str, Any],
    is_favorite: bool,
    on_play: Callable[..., Any],
    on_favorite: Callable[..., Any],
) -> ft.Container:
    thumbnail = track.get("thumbnail") or (
        f"https://img.youtube.com/vi/{track_id(track)}/hqdefault.jpg"
    )
    return ft.Container(
        content=ft.Row(
            [
                ft.Image(
                    src=thumbnail,
                    width=76,
                    height=76,
                    fit=ft.BoxFit.COVER,
                    border_radius=12,
                ),
                ft.Column(
                    [
                        ft.Text(
                            str(track.get("title") or "Unknown"),
                            color=TEXT,
                            weight=ft.FontWeight.BOLD,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            str(track.get("channel") or "Unknown artist"),
                            color=MUTED,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(str(track.get("duration") or ""), color=ACCENT),
                    ],
                    spacing=3,
                    expand=True,
                ),
                ft.IconButton(
                    icon=ft.Icons.FAVORITE
                    if is_favorite
                    else ft.Icons.FAVORITE_BORDER,
                    icon_color=DANGER if is_favorite else MUTED,
                    tooltip="Remove favorite" if is_favorite else "Add favorite",
                    on_click=partial(on_favorite, track),
                ),
                ft.IconButton(
                    icon=ft.Icons.PLAY_ARROW,
                    icon_color=BG,
                    bgcolor=ACCENT,
                    tooltip="Play",
                    on_click=partial(on_play, track),
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=12,
        bgcolor=SURFACE_ALT,
        border=ft.Border.all(1, BORDER),
        border_radius=16,
    )


def track_id(track: dict[str, Any]) -> str:
    return str(track.get("videoId") or track.get("id") or "")
