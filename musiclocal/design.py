"""Палитра и размеры, загружаемые из общих токенов оформления."""

import json
from pathlib import Path

_TOKENS = json.loads(Path(__file__).with_name("design_tokens.json").read_text(encoding="utf-8"))
_COLORS = _TOKENS["colors"]
_DIMENSIONS = _TOKENS["dimensions"]
LUNAR = _TOKENS["lunar_flow"]

EXPERIENCE = LUNAR["experience"]

SIDEBAR_WIDTH = _DIMENSIONS["sidebar_width"]
BOTTOM_PLAYER_HEIGHT = _DIMENSIONS["bottom_player_height"]
ALBUM_CARD_WIDTH = _DIMENSIONS["album_card_width"]
ALBUM_CARD_HEIGHT = _DIMENSIONS["album_card_height"]
ALBUM_COVER_SIZE = _DIMENSIONS["album_cover_size"]
TRACK_ROW_HEIGHT = _DIMENSIONS["track_row_height"]

BG = _COLORS["bg"]
BG_DEEP = _COLORS["bg_deep"]
SURFACE = _COLORS["surface"]
SURFACE_HOVER = _COLORS["surface_hover"]
SURFACE_ACTIVE = _COLORS["surface_active"]
SURFACE_SOFT = _COLORS["surface_soft"]
BORDER = _COLORS["border"]
TEXT = _COLORS["text"]
MUTED = _COLORS["muted"]
DIM = _COLORS["dim"]
ACCENT = _COLORS["accent"]
ACCENT_HOVER = _COLORS["accent_hover"]
ACCENT_PRESSED = _COLORS["accent_pressed"]
SUCCESS = _COLORS["success"]
DANGER = _COLORS["danger"]
