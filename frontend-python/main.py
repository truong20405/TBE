from __future__ import annotations

import asyncio
import json
import logging
import os
from functools import partial
from typing import Any

import flet as ft
import flet_audio as fta
from flet.auth.providers import GoogleOAuthProvider

from api_client import ApiClient, ApiError
from config import AppConfig, load_config
from views.components import (
    ACCENT,
    BG,
    BORDER,
    DANGER,
    MUTED,
    PURPLE,
    SURFACE,
    SURFACE_ALT,
    TEXT,
    empty_state,
    metric_card,
    nav_button,
    panel,
    track_id,
    track_tile,
)

TOKEN_KEY = "tbe_neon_music.jwt"
USER_KEY = "tbe_neon_music.user"

logger = logging.getLogger("tbe-music")


class MusicApp:
    def __init__(self, page: ft.Page, config: AppConfig):
        self.page = page
        self.config = config
        self.api = ApiClient(config)
        self.user: dict[str, Any] | None = None
        self.auth_mode = "login"
        self.music_section = "search"
        self.search_results: list[dict[str, Any]] = []
        self.favorites: list[dict[str, Any]] = []
        self.recent: list[dict[str, Any]] = []
        self.history: list[dict[str, Any]] = []
        self.admin_users: list[dict[str, Any]] = []
        self.admin_stats: dict[str, Any] = {}
        self.current_track: dict[str, Any] | None = None
        self.is_playing = False
        self.preferences = ft.SharedPreferences()
        self.url_launcher = ft.UrlLauncher()
        self.audio = fta.Audio(volume=0.85)

    async def start(self) -> None:
        self.page.title = "TBE Neon Music"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.theme = ft.Theme(color_scheme_seed=ACCENT)
        self.page.bgcolor = BG
        self.page.padding = 0
        self.page.spacing = 0
        self.page.services.append(self.preferences)
        self.page.services.append(self.url_launcher)
        self.page.services.append(self.audio)

        self.render_login()

        token = await self.get_saved_token()
        if isinstance(token, str) and token:
            self.api.token = token
            try:
                self.user = await self.api.me()
            except ApiError:
                await self.clear_session()

        if self.user and self.user.get("role") == "Admin":
            await self.show_admin()
        elif self.user:
            await self.show_music()

    async def get_saved_token(self) -> str | None:
        try:
            token = await asyncio.wait_for(
                self.preferences.get(TOKEN_KEY),
                timeout=2,
            )
        except (TimeoutError, RuntimeError):
            return None
        return token if isinstance(token, str) else None

    def toast(self, message: str, *, error: bool = False) -> None:
        self.page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=TEXT),
                bgcolor=DANGER if error else SURFACE_ALT,
                show_close_icon=True,
            )
        )

    async def save_session(self, auth: dict[str, Any]) -> None:
        self.api.token = auth["token"]
        self.user = auth["user"]
        await self.preferences.set(TOKEN_KEY, self.api.token)
        await self.preferences.set(
            USER_KEY,
            json.dumps(self.user),
        )

    async def clear_session(self) -> None:
        self.api.token = ""
        self.user = None
        await self.preferences.remove(TOKEN_KEY)
        await self.preferences.remove(USER_KEY)

    def render_login(self) -> None:
        is_register = self.auth_mode == "register"
        name_field = ft.TextField(
            label="Display name",
            prefix_icon=ft.Icons.PERSON,
            visible=is_register,
            border_color=BORDER,
            focused_border_color=ACCENT,
        )
        email_field = ft.TextField(
            label="Email",
            prefix_icon=ft.Icons.EMAIL,
            keyboard_type=ft.KeyboardType.EMAIL,
            autofocus=True,
            border_color=BORDER,
            focused_border_color=ACCENT,
        )
        password_field = ft.TextField(
            label="Password",
            prefix_icon=ft.Icons.LOCK,
            password=True,
            can_reveal_password=True,
            border_color=BORDER,
            focused_border_color=ACCENT,
            on_submit=lambda event: self.page.run_task(
                self.submit_auth,
                name_field,
                email_field,
                password_field,
            ),
        )

        async def submit(_: Any = None) -> None:
            await self.submit_auth(name_field, email_field, password_field)

        card = ft.Container(
            width=460,
            padding=34,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=24,
            shadow=ft.BoxShadow(
                blur_radius=40,
                color="#3300FFC8",
                offset=ft.Offset(0, 12),
            ),
            content=ft.Column(
                [
                    ft.Container(
                        width=64,
                        height=64,
                        border_radius=18,
                        bgcolor=ACCENT,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Icon(
                            ft.Icons.GRAPHIC_EQ,
                            color=BG,
                            size=36,
                        ),
                    ),
                    ft.Text(
                        "TBE Neon Music",
                        size=30,
                        weight=ft.FontWeight.BOLD,
                        color=TEXT,
                    ),
                    ft.Text(
                        "One account. Three services. Endless mixes.",
                        color=MUTED,
                    ),
                    ft.Divider(color=BORDER),
                    name_field,
                    email_field,
                    password_field,
                    ft.Button(
                        content="Create account" if is_register else "Sign in",
                        icon=ft.Icons.PERSON_ADD
                        if is_register
                        else ft.Icons.LOGIN,
                        bgcolor=ACCENT,
                        color=BG,
                        height=48,
                        on_click=submit,
                    ),
                    ft.Button(
                        content="Continue with Google",
                        icon=ft.Icons.ACCOUNT_CIRCLE,
                        bgcolor=SURFACE_ALT,
                        color=TEXT,
                        height=46,
                        on_click=self.google_login,
                    ),
                    ft.Row(
                        [
                            ft.Text(
                                "Already registered?"
                                if is_register
                                else "New to TBE?",
                                color=MUTED,
                            ),
                            ft.TextButton(
                                content="Sign in"
                                if is_register
                                else "Create account",
                                on_click=self.toggle_auth_mode,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                ],
                spacing=16,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

        self.page.clean()
        self.page.add(
            ft.Container(
                expand=True,
                padding=24,
                alignment=ft.Alignment.CENTER,
                gradient=ft.LinearGradient(
                    begin=ft.Alignment.TOP_LEFT,
                    end=ft.Alignment.BOTTOM_RIGHT,
                    colors=[BG, "#10112A", BG],
                ),
                content=card,
            )
        )

    def toggle_auth_mode(self, _: Any = None) -> None:
        self.auth_mode = "register" if self.auth_mode == "login" else "login"
        self.render_login()

    async def submit_auth(
        self,
        name_field: ft.TextField,
        email_field: ft.TextField,
        password_field: ft.TextField,
    ) -> None:
        email = email_field.value.strip()
        password = password_field.value
        if not email or not password:
            self.toast("Email and password are required.", error=True)
            return
        if self.auth_mode == "register" and not name_field.value.strip():
            self.toast("Display name is required.", error=True)
            return

        try:
            if self.auth_mode == "register":
                auth = await self.api.register(
                    name_field.value.strip(),
                    email,
                    password,
                )
            else:
                auth = await self.api.login(email, password)
            await self.save_session(auth)
            if self.user and self.user.get("role") == "Admin":
                await self.show_admin()
            else:
                await self.show_music()
        except ApiError as error:
            self.toast(str(error), error=True)

    async def google_login(self, _: Any = None) -> None:
        if not all(
            (
                self.config.google_client_id,
                self.config.google_client_secret,
                self.config.google_redirect_url,
            )
        ):
            self.toast(
                "Configure Google OAuth on Server 3 before using this button.",
                error=True,
            )
            return

        provider = GoogleOAuthProvider(
            client_id=self.config.google_client_id,
            client_secret=self.config.google_client_secret,
            redirect_url=self.config.google_redirect_url,
        )

        async def open_authorization_url(url: str) -> None:
            await self.url_launcher.launch_url(
                url,
                web_only_window_name="_self",
            )

        try:
            authorization = await self.page.login(
                provider,
                scope=["openid", "email", "profile"],
                on_open_authorization_url=open_authorization_url,
                redirect_to_page=True,
            )
            oauth_token = await authorization.get_token()
            auth = await self.api.google_login(oauth_token.access_token)
            await self.save_session(auth)
            if self.user and self.user.get("role") == "Admin":
                await self.show_admin()
            else:
                await self.show_music()
        except Exception as error:
            self.toast(f"Google sign-in failed: {error}", error=True)

    async def logout(self, _: Any = None) -> None:
        await self.clear_session()
        self.current_track = None
        self.is_playing = False
        await self.audio.release()
        self.render_login()

    async def refresh_library(self) -> None:
        results = await asyncio.gather(
            self.api.favorites(),
            self.api.recent(),
            self.api.search_history(),
            return_exceptions=True,
        )
        targets = ("favorites", "recent", "history")
        for target, result in zip(targets, results, strict=True):
            if isinstance(result, Exception):
                self.toast(str(result), error=True)
            else:
                setattr(self, target, result)

    async def show_music(self, _: Any = None) -> None:
        await self.refresh_library()
        self.render_music()

    def render_music(self) -> None:
        favorite_ids = {track_id(track) for track in self.favorites}
        content_controls: list[ft.Control]
        title = "Discover"
        subtitle = "Search YouTube and play an audio-only stream."

        if self.music_section == "favorites":
            title = "Favorites"
            subtitle = f"{len(self.favorites)} saved tracks"
            tracks = self.favorites
            content_controls = self.build_track_list(tracks, favorite_ids)
        elif self.music_section == "recent":
            title = "Recently played"
            subtitle = "The latest five tracks are retained on the server."
            content_controls = self.build_track_list(self.recent, favorite_ids)
        elif self.music_section == "history":
            title = "Search history"
            subtitle = "Your latest search terms"
            content_controls = self.build_history()
        else:
            tracks = self.search_results or self.recent
            if self.search_results:
                title = "Search results"
                subtitle = f"{len(self.search_results)} tracks found"
            content_controls = self.build_track_list(tracks, favorite_ids)

        search_field = ft.TextField(
            hint_text="Search songs, artists, albums...",
            prefix_icon=ft.Icons.SEARCH,
            border_color=BORDER,
            focused_border_color=ACCENT,
            filled=True,
            fill_color=SURFACE,
            expand=True,
            on_submit=self.search_music,
        )
        sidebar = ft.Container(
            col={"xs": 12, "md": 3, "lg": 2},
            padding=18,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=18,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.GRAPHIC_EQ, color=ACCENT),
                            ft.Text(
                                "TBE Music",
                                color=TEXT,
                                weight=ft.FontWeight.BOLD,
                                size=18,
                            ),
                        ]
                    ),
                    ft.Divider(color=BORDER),
                    nav_button(
                        "Discover",
                        ft.Icons.EXPLORE,
                        self.music_section == "search",
                        partial(self.change_music_section, "search"),
                    ),
                    nav_button(
                        "Favorites",
                        ft.Icons.FAVORITE,
                        self.music_section == "favorites",
                        partial(self.change_music_section, "favorites"),
                    ),
                    nav_button(
                        "Recent",
                        ft.Icons.HISTORY,
                        self.music_section == "recent",
                        partial(self.change_music_section, "recent"),
                    ),
                    nav_button(
                        "Search history",
                        ft.Icons.MANAGE_SEARCH,
                        self.music_section == "history",
                        partial(self.change_music_section, "history"),
                    ),
                    ft.Divider(color=BORDER),
                    ft.Button(
                        content="Admin dashboard",
                        icon=ft.Icons.ADMIN_PANEL_SETTINGS,
                        visible=bool(
                            self.user and self.user.get("role") == "Admin"
                        ),
                        bgcolor=PURPLE,
                        color=TEXT,
                        on_click=self.show_admin,
                    ),
                    ft.Button(
                        content="Sign out",
                        icon=ft.Icons.LOGOUT,
                        bgcolor=SURFACE_ALT,
                        color=MUTED,
                        on_click=self.logout,
                    ),
                ],
                spacing=12,
            ),
        )
        main_content = ft.Container(
            col={"xs": 12, "md": 9, "lg": 10},
            padding=ft.Padding.only(left=8),
            content=ft.Column(
                [
                    ft.Row(
                        [
                            search_field,
                            ft.IconButton(
                                icon=ft.Icons.SEARCH,
                                bgcolor=ACCENT,
                                icon_color=BG,
                                on_click=partial(
                                    self.search_music,
                                    search_field,
                                ),
                            ),
                        ]
                    ),
                    ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(
                                        title,
                                        size=28,
                                        color=TEXT,
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                    ft.Text(subtitle, color=MUTED),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                            ft.Text(
                                self.user.get("displayName", "")
                                if self.user
                                else "",
                                color=ACCENT,
                            ),
                        ]
                    ),
                    ft.Column(
                        content_controls,
                        spacing=10,
                        scroll=ft.ScrollMode.AUTO,
                        expand=True,
                    ),
                ],
                expand=True,
                spacing=18,
            ),
        )

        root = ft.Column(
            [
                ft.Container(
                    expand=True,
                    padding=18,
                    content=ft.ResponsiveRow(
                        [sidebar, main_content],
                        spacing=14,
                        run_spacing=14,
                        expand=True,
                    ),
                ),
                self.build_player(),
            ],
            spacing=0,
            expand=True,
        )
        self.page.clean()
        self.page.add(root)

    def build_track_list(
        self,
        tracks: list[dict[str, Any]],
        favorite_ids: set[str],
    ) -> list[ft.Control]:
        if not tracks:
            return [empty_state("No tracks here yet.")]
        return [
            track_tile(
                track,
                track_id(track) in favorite_ids,
                self.play_track,
                self.toggle_favorite,
            )
            for track in tracks
        ]

    def build_history(self) -> list[ft.Control]:
        controls: list[ft.Control] = [
            ft.Row(
                [
                    ft.Text("Saved on PostgreSQL", color=MUTED, expand=True),
                    ft.TextButton(
                        content="Clear history",
                        icon=ft.Icons.DELETE_SWEEP,
                        on_click=self.clear_history,
                    ),
                ]
            )
        ]
        if not self.history:
            controls.append(empty_state("No searches yet.", ft.Icons.SEARCH_OFF))
            return controls
        controls.extend(
            ft.Container(
                padding=14,
                bgcolor=SURFACE_ALT,
                border=ft.Border.all(1, BORDER),
                border_radius=14,
                on_click=partial(
                    self.search_from_history,
                    str(item.get("query") or ""),
                ),
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.HISTORY, color=ACCENT),
                        ft.Text(
                            str(item.get("query") or ""),
                            color=TEXT,
                            expand=True,
                        ),
                        ft.Text(
                            str(item.get("searchedAt") or "")[:16].replace(
                                "T",
                                " ",
                            ),
                            color=MUTED,
                            size=12,
                        ),
                    ]
                ),
            )
            for item in self.history
        )
        return controls

    def build_player(self) -> ft.Container:
        if self.current_track:
            thumbnail = self.current_track.get("thumbnail") or (
                "https://img.youtube.com/vi/"
                f"{track_id(self.current_track)}/hqdefault.jpg"
            )
            identity: ft.Control = ft.Image(
                src=thumbnail,
                width=52,
                height=52,
                fit=ft.BoxFit.COVER,
                border_radius=10,
            )
            title = str(self.current_track.get("title") or "Unknown")
            channel = str(self.current_track.get("channel") or "")
        else:
            identity = ft.Container(
                width=52,
                height=52,
                border_radius=10,
                bgcolor=SURFACE_ALT,
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(ft.Icons.MUSIC_NOTE, color=MUTED),
            )
            title = "Nothing playing"
            channel = "Choose a track to begin"

        return ft.Container(
            height=86,
            padding=ft.Padding.symmetric(horizontal=20, vertical=12),
            bgcolor="#0B0F1A",
            border=ft.Border.only(top=ft.BorderSide(1, BORDER)),
            content=ft.Row(
                [
                    identity,
                    ft.Column(
                        [
                            ft.Text(
                                title,
                                color=TEXT,
                                weight=ft.FontWeight.BOLD,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            ft.Text(channel, color=MUTED, max_lines=1),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.PAUSE
                        if self.is_playing
                        else ft.Icons.PLAY_ARROW,
                        icon_color=BG,
                        bgcolor=ACCENT,
                        disabled=self.current_track is None,
                        on_click=self.toggle_player,
                    ),
                    ft.Icon(ft.Icons.VOLUME_UP, color=MUTED),
                    ft.Slider(
                        value=0.85,
                        min=0,
                        max=1,
                        divisions=20,
                        width=120,
                        active_color=ACCENT,
                        on_change=self.change_volume,
                    ),
                ]
            ),
        )

    async def change_music_section(
        self,
        section: str,
        _: Any = None,
    ) -> None:
        self.music_section = section
        if section in {"favorites", "recent", "history"}:
            await self.refresh_library()
        self.render_music()

    async def search_music(
        self,
        source: Any = None,
        _: Any = None,
    ) -> None:
        if isinstance(source, ft.TextField):
            query = source.value.strip()
        elif getattr(source, "control", None) and isinstance(
            source.control,
            ft.TextField,
        ):
            query = source.control.value.strip()
        else:
            query = ""
        if not query:
            self.toast("Enter a search term.", error=True)
            return

        try:
            self.search_results = await self.api.search(query)
            self.music_section = "search"
            try:
                await self.api.add_search_history(query)
                self.history = await self.api.search_history()
            except ApiError:
                pass
            self.render_music()
        except ApiError as error:
            self.toast(str(error), error=True)

    async def search_from_history(
        self,
        query: str,
        _: Any = None,
    ) -> None:
        try:
            self.search_results = await self.api.search(query)
            self.music_section = "search"
            self.render_music()
        except ApiError as error:
            self.toast(str(error), error=True)

    async def clear_history(self, _: Any = None) -> None:
        try:
            await self.api.clear_search_history()
            self.history = []
            self.render_music()
        except ApiError as error:
            self.toast(str(error), error=True)

    async def play_track(
        self,
        track: dict[str, Any],
        _: Any = None,
    ) -> None:
        try:
            stream = await self.api.stream(track_id(track))
            self.audio.src = stream["url"]
            self.page.update(self.audio)
            await self.audio.play()
            self.current_track = track
            self.is_playing = True
            try:
                await self.api.add_recent(track)
                self.recent = await self.api.recent()
            except ApiError as error:
                self.toast(f"Playing, but recent history failed: {error}", error=True)
            self.render_music()
        except ApiError as error:
            self.toast(str(error), error=True)

    async def toggle_player(self, _: Any = None) -> None:
        if not self.current_track:
            return
        if self.is_playing:
            await self.audio.pause()
        else:
            await self.audio.resume()
        self.is_playing = not self.is_playing
        self.render_music()

    def change_volume(self, event: Any) -> None:
        self.audio.volume = float(event.control.value)
        self.page.update(self.audio)

    async def toggle_favorite(
        self,
        track: dict[str, Any],
        _: Any = None,
    ) -> None:
        video_id = track_id(track)
        favorite_ids = {track_id(item) for item in self.favorites}
        try:
            if video_id in favorite_ids:
                await self.api.remove_favorite(video_id)
            else:
                await self.api.add_favorite(track)
            self.favorites = await self.api.favorites()
            self.render_music()
        except ApiError as error:
            self.toast(str(error), error=True)

    async def show_admin(self, _: Any = None) -> None:
        try:
            self.admin_users, self.admin_stats = await asyncio.gather(
                self.api.admin_users(),
                self.api.admin_stats(),
            )
            self.render_admin()
        except ApiError as error:
            self.toast(str(error), error=True)
            if error.status_code in (401, 403):
                await self.show_music()

    def render_admin(self) -> None:
        stats = self.admin_stats
        metric_row = ft.ResponsiveRow(
            [
                metric_card(
                    "Total users",
                    stats.get("totalUsers", 0),
                    ft.Icons.GROUP,
                ),
                metric_card(
                    "Admins",
                    stats.get("adminUsers", 0),
                    ft.Icons.ADMIN_PANEL_SETTINGS,
                    PURPLE,
                ),
                metric_card(
                    "Favorites",
                    stats.get("totalFavorites", 0),
                    ft.Icons.FAVORITE,
                    DANGER,
                ),
                metric_card(
                    "Searches",
                    stats.get("totalSearches", 0),
                    ft.Icons.SEARCH,
                    "#FFCA5C",
                ),
            ],
            spacing=12,
            run_spacing=12,
        )
        chart = self.build_signup_chart(stats.get("newUsersByDay", []))
        user_rows = [self.build_user_row(user) for user in self.admin_users]

        self.page.clean()
        self.page.add(
            ft.Column(
                [
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=24, vertical=18),
                        bgcolor=SURFACE,
                        border=ft.Border.only(bottom=ft.BorderSide(1, BORDER)),
                        content=ft.Row(
                            [
                                ft.Column(
                                    [
                                        ft.Text(
                                            "Admin dashboard",
                                            size=28,
                                            weight=ft.FontWeight.BOLD,
                                            color=TEXT,
                                        ),
                                        ft.Text(
                                            "Users, roles and system activity",
                                            color=MUTED,
                                        ),
                                    ],
                                    spacing=2,
                                    expand=True,
                                ),
                                ft.Button(
                                    content="Open music player",
                                    icon=ft.Icons.HEADPHONES,
                                    bgcolor=ACCENT,
                                    color=BG,
                                    on_click=self.show_music,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.LOGOUT,
                                    icon_color=MUTED,
                                    tooltip="Sign out",
                                    on_click=self.logout,
                                ),
                            ]
                        ),
                    ),
                    ft.Container(
                        padding=24,
                        expand=True,
                        content=ft.Column(
                            [
                                metric_row,
                                panel(
                                    ft.Column(
                                        [
                                            ft.Text(
                                                "New users, last 7 days",
                                                color=TEXT,
                                                weight=ft.FontWeight.BOLD,
                                                size=18,
                                            ),
                                            chart,
                                        ]
                                    )
                                ),
                                ft.Row(
                                    [
                                        ft.Text(
                                            "User management",
                                            color=TEXT,
                                            weight=ft.FontWeight.BOLD,
                                            size=20,
                                            expand=True,
                                        ),
                                        ft.IconButton(
                                            icon=ft.Icons.REFRESH,
                                            icon_color=ACCENT,
                                            on_click=self.show_admin,
                                        ),
                                    ]
                                ),
                                ft.Column(user_rows, spacing=10),
                            ],
                            spacing=18,
                            scroll=ft.ScrollMode.AUTO,
                            expand=True,
                        ),
                    ),
                ],
                expand=True,
                spacing=0,
            )
        )

    def build_signup_chart(
        self,
        points: list[dict[str, Any]],
    ) -> ft.Control:
        if not points:
            return empty_state("No new users in the last seven days.")
        maximum = max(int(point.get("count", 0)) for point in points) or 1
        bars: list[ft.Control] = []
        for point in points:
            count = int(point.get("count", 0))
            height = max(10, int(120 * count / maximum))
            bars.append(
                ft.Column(
                    [
                        ft.Text(str(count), color=TEXT, size=12),
                        ft.Container(
                            width=42,
                            height=height,
                            bgcolor=ACCENT,
                            border_radius=ft.BorderRadius.only(
                                top_left=8,
                                top_right=8,
                            ),
                        ),
                        ft.Text(
                            str(point.get("date", ""))[5:10],
                            color=MUTED,
                            size=11,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.END,
                )
            )
        return ft.Row(
            bars,
            height=180,
            alignment=ft.MainAxisAlignment.SPACE_AROUND,
            vertical_alignment=ft.CrossAxisAlignment.END,
            scroll=ft.ScrollMode.AUTO,
        )

    def build_user_row(self, user: dict[str, Any]) -> ft.Control:
        is_self = bool(self.user and user.get("id") == self.user.get("id"))
        role = str(user.get("role") or "User")
        return ft.Container(
            padding=14,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=14,
            content=ft.Row(
                [
                    ft.CircleAvatar(
                        content=ft.Text(
                            str(user.get("displayName") or "?")[:1].upper(),
                            color=BG,
                            weight=ft.FontWeight.BOLD,
                        ),
                        bgcolor=ACCENT if role == "User" else PURPLE,
                    ),
                    ft.Column(
                        [
                            ft.Text(
                                str(user.get("displayName") or ""),
                                color=TEXT,
                                weight=ft.FontWeight.BOLD,
                            ),
                            ft.Text(
                                str(user.get("email") or ""),
                                color=MUTED,
                                size=12,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.Dropdown(
                        value=role,
                        options=[
                            ft.DropdownOption(key="User", text="User"),
                            ft.DropdownOption(key="Admin", text="Admin"),
                        ],
                        width=130,
                        disabled=is_self,
                        border_color=BORDER,
                        focused_border_color=ACCENT,
                        on_select=partial(
                            self.change_user_role,
                            str(user.get("id")),
                        ),
                    ),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_color=DANGER,
                        disabled=is_self,
                        tooltip="Delete user",
                        on_click=partial(self.confirm_delete_user, user),
                    ),
                ]
            ),
        )

    async def change_user_role(self, user_id: str, event: Any) -> None:
        try:
            await self.api.change_role(user_id, event.control.value)
            await self.show_admin()
            self.toast("Role updated.")
        except ApiError as error:
            self.toast(str(error), error=True)

    def confirm_delete_user(
        self,
        user: dict[str, Any],
        _: Any = None,
    ) -> None:
        dialog = ft.AlertDialog(
            modal=True,
            title="Delete user?",
            content=ft.Text(
                f"This permanently deletes {user.get('email')} and all library data."
            ),
            actions=[
                ft.TextButton(
                    content="Cancel",
                    on_click=lambda event: self.page.pop_dialog(),
                ),
                ft.Button(
                    content="Delete",
                    bgcolor=DANGER,
                    color=TEXT,
                    on_click=partial(
                        self.delete_user,
                        str(user.get("id")),
                    ),
                ),
            ],
        )
        self.page.show_dialog(dialog)

    async def delete_user(self, user_id: str, _: Any = None) -> None:
        self.page.pop_dialog()
        try:
            await self.api.delete_user(user_id)
            await self.show_admin()
            self.toast("User deleted.")
        except ApiError as error:
            self.toast(str(error), error=True)


async def main(page: ft.Page) -> None:
    try:
        app = MusicApp(page, load_config())
        await app.start()
    except Exception:
        logger.exception("Frontend startup failed")
        raise


if __name__ == "__main__":
    app_view = (
        ft.AppView.WEB_BROWSER
        if os.getenv("FLET_VIEW", "").lower() == "web"
        else ft.AppView.FLET_APP
    )
    ft.run(
        main,
        host=os.getenv("FLET_HOST", "0.0.0.0"),
        port=int(os.getenv("FLET_PORT", "8550")),
        view=app_view,
        web_renderer=ft.WebRenderer.CANVAS_KIT,
        no_cdn=True,
    )
