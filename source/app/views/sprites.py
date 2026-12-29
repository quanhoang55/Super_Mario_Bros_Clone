"""Sprite sheet loader, theme slicer, palette derivations, and procedural fallbacks."""

from __future__ import annotations

import logging
import math
from collections import deque
from pathlib import Path

import pygame

DEFAULT_GRAPHICS_DIR = Path(__file__).resolve().parents[3] / "resources" / "graphics"
_LOGGER = logging.getLogger(__name__)

VIETNAM_FLAG_RED = (218, 37, 29)  # #DA251D
VIETNAM_FLAG_YELLOW = (255, 255, 0)  # #FFFF00


def build_procedural_vietnam_flag(width: int = 34, height: int = 22) -> pygame.Surface:
    """Render a crisp procedural Vietnam flag (#DA251D + centered #FFFF00 5-pointed star)."""
    w = max(1, width)
    h = max(1, height)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    surf.fill(VIETNAM_FLAG_RED)
    cx = w / 2.0
    cy = h / 2.0
    outer_r = min(w, h) * 0.34
    inner_r = outer_r * 0.381966
    points: list[tuple[float, float]] = []
    for idx in range(10):
        angle = -math.pi / 2.0 + idx * (math.pi / 5.0)
        radius = outer_r if idx % 2 == 0 else inner_r
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    pygame.draw.polygon(surf, VIETNAM_FLAG_YELLOW, points)
    return surf

_MARIO_ROW_Y: dict[str, int] = {
    "SMALL": 0,
    "BIG": 0,
    "FIRE": 48,
    "ICE": 48,
}
_MARIO_STAR_ROWS = (144, 192, 240, 288)
_MARIO_COL_X: dict[str, int] = {
    "walk0": 80,
    "walk1": 96,
    "walk2": 112,
    "skid": 128,
    "jump": 144,
    "crouch": 160,
    "dead": 160,
    "idle": 176,
    "shoot": 192,
}

_THEME_TILE_ROW: dict[str, int] = {
    "overworld": 0,
    "athletic": 0,
    "underground": 32,
    "castle": 64,
}
_THEME_ITEM_X: dict[str, int] = {
    "overworld": 0,
    "athletic": 0,
    "underground": 144,
    "castle": 288,
}
_THEME_GOOMBA_Y: dict[str, int] = {
    "overworld": 0,
    "athletic": 0,
    "underground": 30,
    "castle": 60,
}


def _safe_convert_alpha(surface: pygame.Surface) -> pygame.Surface:
    if pygame.display.get_surface() is not None:
        return surface.convert_alpha()
    return surface.convert() if surface.get_bitsize() < 32 else surface


def _swap_palette(
    surface: pygame.Surface,
    mapping: list[tuple[tuple[int, int, int], tuple[int, int, int]]],
) -> pygame.Surface:
    """Replace RGB colors on an alpha surface cleanly without mutating the source."""
    out = surface.copy()
    w, h = out.get_size()
    for py in range(h):
        for px in range(w):
            r, g, b, a = out.get_at((px, py))
            if a == 0:
                continue
            for src_rgb, dst_rgb in mapping:
                if (
                    abs(r - src_rgb[0]) <= 18
                    and abs(g - src_rgb[1]) <= 18
                    and abs(b - src_rgb[2]) <= 18
                ):
                    out.set_at((px, py), (dst_rgb[0], dst_rgb[1], dst_rgb[2], a))
                    break
    return out


def _flood_clear_bg(surface: pygame.Surface, bg_rgb: tuple[int, int, int]) -> pygame.Surface:
    """Clear outer background pixels connected to edges while keeping interior fill."""
    out = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    out.blit(surface, (0, 0))
    w, h = out.get_size()
    visited: set[tuple[int, int]] = set()
    queue: deque[tuple[int, int]] = deque()
    for x in range(w):
        queue.append((x, 0))
        queue.append((x, h - 1))
    for y in range(h):
        queue.append((0, y))
        queue.append((w - 1, y))

    while queue:
        cx, cy = queue.popleft()
        if (cx, cy) in visited or not (0 <= cx < w and 0 <= cy < h):
            continue
        visited.add((cx, cy))
        r, g, b, a = out.get_at((cx, cy))
        if a == 0 or (r, g, b) == bg_rgb:
            out.set_at((cx, cy), (0, 0, 0, 0))
            queue.extend(((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)))
    return out


class SpriteLibrary:
    """Loads sprite sheets from resources/graphics and caches crisp pixel-art slices."""

    def __init__(self, graphics_dir: Path | None = None) -> None:
        self.graphics_dir = graphics_dir or DEFAULT_GRAPHICS_DIR
        self._cache: dict[str, pygame.Surface] = {}
        self._sheets: dict[str, pygame.Surface | None] = {}
        self._tile_bg_rgb: tuple[int, int, int] = (156, 74, 0)
        self._ice_palette_map: list[tuple[tuple[int, int, int], tuple[int, int, int]]] = [
            ((181, 49, 33), (36, 128, 224)),
            ((247, 214, 164), (205, 246, 255)),
            ((230, 156, 33), (245, 198, 138)),
            ((16, 148, 0), (88, 210, 248)),
            ((107, 107, 0), (140, 228, 255)),
        ]
        self._enrage_map: list[tuple[tuple[int, int, int], tuple[int, int, int]]] = [
            ((16, 148, 0), (210, 42, 32)),
            ((0, 136, 0), (196, 36, 28)),
            ((140, 214, 0), (255, 118, 52)),
        ]

    def _get_sheet(
        self,
        filename: str,
        colorkey: tuple[int, int, int] | None = None,
    ) -> pygame.Surface | None:
        key = f"{filename}:{colorkey}"
        if key in self._sheets:
            return self._sheets[key]
        path = self.graphics_dir / filename
        if not path.exists():
            self._sheets[key] = None
            return None
        try:
            loaded = pygame.image.load(str(path))
            if colorkey is not None:
                surf = pygame.Surface(loaded.get_size(), pygame.SRCALPHA)
                loaded_ck = loaded.convert() if pygame.display.get_surface() else loaded.copy()
                loaded_ck.set_colorkey(colorkey)
                surf.blit(loaded_ck, (0, 0))
            else:
                surf = _safe_convert_alpha(loaded)
            self._sheets[key] = surf
            return surf
        except (pygame.error, OSError) as exc:
            _LOGGER.warning("Unable to load sprite sheet %s: %s", path, exc)
            self._sheets[key] = None
            return None

    def _slice(
        self,
        sheet: pygame.Surface,
        rect: tuple[int, int, int, int],
        out_w: int,
        out_h: int,
    ) -> pygame.Surface:
        x, y, w, h = rect
        sub = pygame.Surface((w, h), pygame.SRCALPHA)
        sub.blit(sheet, (0, 0), pygame.Rect(x, y, w, h))
        if (w, h) != (out_w, out_h):
            return pygame.transform.scale(sub, (max(1, out_w), max(1, out_h)))
        return sub

    def get(self, key: str, width: int, height: int) -> pygame.Surface:
        """Backward-compatible single sprite lookup supporting legacy keys and overrides."""
        cache_key = f"compat:{key}:{width}x{height}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        if key.startswith("mario_"):
            form = key.removeprefix("mario_")
            surf = self.get_player_frame(form, "idle", 0, width, height)
            self._cache[cache_key] = surf
            return surf

        if key in ("goomba", "koopa", "fly_koopa", "fire_koopa", "piranha", "hammer_bro"):
            surf = self.get_enemy_frame(key, "PATROL", 0, "overworld", width, height)
            self._cache[cache_key] = surf
            return surf
        if key == "shell":
            surf = self.get_enemy_frame("koopa", "SHELL_IDLE", 0, "overworld", width, height)
            self._cache[cache_key] = surf
            return surf
        if key in ("bowser", "bowser_enraged"):
            surf = self.get_enemy_frame(
                "bowser",
                "PATROL",
                0,
                "castle",
                width,
                height,
                enraged=(key == "bowser_enraged"),
            )
            self._cache[cache_key] = surf
            return surf

        if key in ("mushroom", "life_mushroom", "fire_flower", "ice_flower", "star", "coin"):
            surf = self.get_item_frame(key, 0, width, height)
            self._cache[cache_key] = surf
            return surf

        png_path = self.graphics_dir / f"{key}.png"
        if png_path.exists():
            try:
                loaded = _safe_convert_alpha(pygame.image.load(str(png_path)))
                scaled = pygame.transform.scale(loaded, (max(1, width), max(1, height)))
                self._cache[cache_key] = scaled
                return scaled
            except (pygame.error, OSError) as exc:
                _LOGGER.warning("Falling back to procedural sprite for %s: %s", png_path, exc)

        surf = self._generate_procedural(key, width, height)
        self._cache[cache_key] = surf
        return surf

    def get_player_frame(
        self,
        form: str,
        action: str,
        frame: int,
        width: int,
        height: int,
        star_phase: int = -1,
    ) -> pygame.Surface:
        cache_key = f"mario:{form}:{action}:{frame}:{star_phase}:{width}x{height}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        sheet = self._get_sheet("mario_bros.png")
        if sheet is None:
            surf = self._generate_procedural(f"mario_{form}", width, height)
            self._cache[cache_key] = surf
            return surf

        is_small = form == "SMALL" or action == "dead"
        if star_phase >= 0:
            row_y = _MARIO_STAR_ROWS[star_phase % len(_MARIO_STAR_ROWS)]
        else:
            row_y = _MARIO_ROW_Y.get(form, 0)

        col_key = action
        if action == "walk":
            col_key = f"walk{frame % 3}"
        cx = _MARIO_COL_X.get(col_key, _MARIO_COL_X["idle"])

        if is_small:
            rect = (cx, row_y + 32, 16, 16)
        elif action == "crouch":
            rect = (cx, row_y + 10, 16, 22)
        else:
            rect = (cx, row_y, 16, 32)

        raw = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        raw.blit(sheet, (0, 0), pygame.Rect(*rect))
        if form == "ICE" and star_phase < 0:
            raw = _swap_palette(raw, self._ice_palette_map[:3])

        scaled = pygame.transform.scale(raw, (max(1, width), max(1, height)))
        self._cache[cache_key] = scaled
        return scaled

    def get_enemy_frame(
        self,
        enemy_type: str,
        state_name: str,
        frame: int,
        theme: str,
        width: int,
        height: int,
        enraged: bool = False,
    ) -> pygame.Surface:
        cache_key = f"enemy:{enemy_type}:{state_name}:{frame}:{theme}:{enraged}:{width}x{height}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        sheet = self._get_sheet("smb_enemies_sheet.png")
        if sheet is None:
            key = "bowser_enraged" if enraged else enemy_type
            if state_name in ("SHELL_IDLE", "SHELL_SLIDING"):
                key = "shell"
            surf = self._generate_procedural(key, width, height)
            self._cache[cache_key] = surf
            return surf

        f2 = frame % 2
        rect: tuple[int, int, int, int] | None = None
        if enemy_type == "goomba":
            gy = _THEME_GOOMBA_Y.get(theme, 0)
            rect = (60, gy + 8, 16, 8) if state_name == "DYING" else (30 * f2, gy + 4, 16, 16)
        elif state_name in ("SHELL_IDLE", "SHELL_SLIDING"):
            shell_x = 330 if state_name == "SHELL_IDLE" else (330 if f2 == 0 else 360)
            shell_y = 4 if enemy_type != "fire_koopa" else 34
            rect = (shell_x, shell_y, 16, 15)
        elif enemy_type == "koopa":
            rect = (90 + 30 * f2, 0, 16, 24)
        elif enemy_type == "fly_koopa":
            rect = (150 + 30 * f2, 0, 16, 24)
        elif enemy_type == "fire_koopa":
            rect = (90 + 30 * f2, 30, 16, 24)
        elif enemy_type == "piranha":
            rect = (390 + 30 * f2, 30, 16, 24)
        elif enemy_type == "hammer_bro":
            hx = 90 + (frame % 4) * 30
            rect = (hx, 90, 16, 24)
        elif enemy_type == "bowser":
            bx = 2 + (frame % 4) * 40
            rect = (bx, 211, 32, 32)

        if rect is None:
            surf = self._generate_procedural(enemy_type, width, height)
            self._cache[cache_key] = surf
            return surf

        raw = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        raw.blit(sheet, (0, 0), pygame.Rect(*rect))
        if enemy_type == "bowser" and enraged:
            raw = _swap_palette(raw, self._enrage_map)
        scaled = pygame.transform.scale(raw, (max(1, width), max(1, height)))
        self._cache[cache_key] = scaled
        return scaled

    def get_item_frame(self, item_type: str, frame: int, width: int, height: int) -> pygame.Surface:
        cache_key = f"item:{item_type}:{frame}:{width}x{height}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        sheet = self._get_sheet("item_objects.png")
        if sheet is None:
            surf = self._generate_procedural(item_type, width, height)
            self._cache[cache_key] = surf
            return surf

        f4 = frame % 4
        if item_type == "mushroom":
            rect = (0, 0, 16, 16)
        elif item_type == "life_mushroom":
            rect = (16, 0, 16, 16)
        elif item_type in ("fire_flower", "ice_flower"):
            rect = (f4 * 16, 32, 16, 16)
        elif item_type == "star":
            rect = (f4 * 16, 48, 16, 16)
        elif item_type == "coin":
            rect = (f4 * 16, 96, 16, 16)
        elif item_type == "hud_coin":
            rect = (f4 * 16, 112, 16, 16)
        else:
            surf = self._generate_procedural(item_type, width, height)
            self._cache[cache_key] = surf
            return surf

        raw = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        raw.blit(sheet, (0, 0), pygame.Rect(*rect))
        if item_type == "ice_flower":
            raw = _swap_palette(raw, self._ice_palette_map)
        scaled = pygame.transform.scale(raw, (max(1, width), max(1, height)))
        self._cache[cache_key] = scaled
        return scaled

    def get_projectile_frame(
        self, kind: str, frame: int, width: int, height: int
    ) -> pygame.Surface:
        cache_key = f"proj:{kind}:{frame}:{width}x{height}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        f4 = frame % 4
        if kind in ("fireball", "iceball"):
            sheet = self._get_sheet("item_objects.png")
            if sheet is not None:
                raw = pygame.Surface((8, 8), pygame.SRCALPHA)
                raw.blit(sheet, (0, 0), pygame.Rect(116, 148, 8, 8))
                if f4:
                    raw = pygame.transform.rotate(raw, f4 * 90)
                if kind == "iceball":
                    raw = _swap_palette(raw, self._ice_palette_map)
                scaled = pygame.transform.scale(raw, (max(1, width), max(1, height)))
                self._cache[cache_key] = scaled
                return scaled
        elif kind == "hammer":
            sheet = self._get_sheet("smb_enemies_sheet.png")
            if sheet is not None:
                rects = (
                    (271, 99, 16, 14),
                    (287, 99, 16, 14),
                    (271, 113, 16, 14),
                    (271, 127, 16, 14),
                )
                scaled = self._slice(sheet, rects[f4], width, height)
                self._cache[cache_key] = scaled
                return scaled
        elif kind == "enemy_fireball":
            sheet = self._get_sheet("smb_enemies_sheet.png")
            if sheet is not None:
                rect = (110 + (frame % 2) * 30, 253, 24, 8)
                scaled = self._slice(sheet, rect, width, height)
                self._cache[cache_key] = scaled
                return scaled

        surf = self._generate_procedural(kind, width, height)
        self._cache[cache_key] = surf
        return surf

    def get_tile_surface(
        self, tile_key: str, theme: str, frame: int, size: int
    ) -> pygame.Surface | None:
        cache_key = f"tile:{tile_key}:{theme}:{frame}:{size}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        r0 = _THEME_TILE_ROW.get(theme, 0)
        if tile_key == "QUESTION":
            io_sheet = self._get_sheet("item_objects.png")
            if io_sheet is None:
                return None
            ox = _THEME_ITEM_X.get(theme, 0)
            seq = (0, 1, 2, 1)
            col = seq[frame % len(seq)]
            surf = self._slice(io_sheet, (ox + col * 16, 80, 16, 16), size, size)
            self._cache[cache_key] = surf
            return surf

        if tile_key == "FLAG_PENNANT":
            flag_w = max(1, int(round(size * 1.0625)))
            flag_h = max(1, int(round(size * 0.6875)))
            surf = self.get_vietnam_flag(flag_w, flag_h)
            self._cache[cache_key] = surf
            return surf

        ts = self._get_sheet("tile_set.png")
        if ts is None:
            return None

        rect_map: dict[str, tuple[int, int, int, int]] = {
            "GROUND": (0, r0, 16, 16),
            "BRICK": (16, r0, 16, 16),
            "HARD_BLOCK": (0, r0 + 16, 16, 16),
            "USED_BLOCK": (432, r0, 16, 16),
        }
        if tile_key in rect_map:
            surf = self._slice(ts, rect_map[tile_key], size, size)
            self._cache[cache_key] = surf
            return surf

        pipe_y = 192 if theme == "castle" else 128
        pipe_map: dict[str, tuple[int, int, int, int]] = {
            "PIPE_TOP_L": (0, pipe_y, 16, 16),
            "PIPE_TOP_R": (16, pipe_y, 16, 16),
            "PIPE_BODY_L": (0, pipe_y + 16, 16, 16),
            "PIPE_BODY_R": (16, pipe_y + 16, 16, 16),
        }
        if tile_key in pipe_map:
            surf = self._slice(ts, pipe_map[tile_key], size, size)
            self._cache[cache_key] = surf
            return surf

        if tile_key == "AXE":
            col_x = 432 + (frame % 3) * 16
            raw = self._slice(ts, (col_x, 16, 16, 16), 16, 16)
            clean = _flood_clear_bg(raw, self._tile_bg_rgb)
            surf = pygame.transform.scale(clean, (size, size))
            self._cache[cache_key] = surf
            return surf

        if tile_key == "FLAGPOLE_TOP":
            raw = self._slice(ts, (256, 128, 16, 16), 16, 16)
            clean = _flood_clear_bg(raw, self._tile_bg_rgb)
            surf = pygame.transform.scale(clean, (size, size))
            self._cache[cache_key] = surf
            return surf

        if tile_key == "FLAGPOLE_SHAFT":
            raw = self._slice(ts, (256, 144, 16, 16), 16, 16)
            clean = _flood_clear_bg(raw, self._tile_bg_rgb)
            surf = pygame.transform.scale(clean, (size, size))
            self._cache[cache_key] = surf
            return surf

        return None

    def get_moving_platform(self, width: int, height: int) -> pygame.Surface:
        cache_key = f"mplat:{width}x{height}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        sheet = self._get_sheet("item_objects.png")
        surf = pygame.Surface((max(1, width), max(1, height)), pygame.SRCALPHA)
        if sheet is not None:
            seg = self._slice(sheet, (80, 16, 16, 8), 32, height)
            for x in range(0, width, 32):
                surf.blit(seg, (x, 0))
        else:
            pygame.draw.rect(surf, (235, 195, 85), (0, 0, width, height))
            pygame.draw.rect(surf, (120, 82, 25), (0, 0, width, height), 2)
        self._cache[cache_key] = surf
        return surf

    def get_vietnam_flag(self, width: int = 34, height: int = 22) -> pygame.Surface:
        """Load resources/graphics/vietnam_flag.png with nearest-neighbor scaling or fallback."""
        w = max(1, width)
        h = max(1, height)
        cache_key = f"vietnam_flag:{w}x{h}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        flag_path = self.graphics_dir / "vietnam_flag.png"
        if flag_path.exists():
            try:
                loaded = _safe_convert_alpha(pygame.image.load(str(flag_path)))
                if loaded.get_size() != (w, h):
                    surf = pygame.transform.scale(loaded, (w, h))
                else:
                    surf = loaded
                self._cache[cache_key] = surf
                return surf
            except (pygame.error, OSError) as exc:
                _LOGGER.warning(
                    "Falling back to procedural Vietnam flag for %s: %s", flag_path, exc
                )

        surf = build_procedural_vietnam_flag(w, h)
        self._cache[cache_key] = surf
        return surf

    def get_scenery(self, key: str, scale: int = 2) -> pygame.Surface | None:
        cache_key = f"scenery:{key}:{scale}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        bg = self._get_sheet("level_1_bg.png", colorkey=(107, 140, 255))
        if bg is None:
            return None
        scenery_rects = {
            "cloud_small": (139, 42, 32, 24),
            "cloud_wide": (440, 40, 64, 24),
            "hill_big": (0, 165, 80, 35),
            "hill_small": (256, 181, 48, 19),
            "bush_wide": (185, 184, 62, 16),
            "bush_small": (377, 184, 30, 16),
            "castle": (3232, 120, 80, 80),
        }
        rect = scenery_rects.get(key)
        if rect is None:
            return None
        surf = self._slice(bg, rect, rect[2] * scale, rect[3] * scale)
        self._cache[cache_key] = surf
        return surf

    def get_title_logo(self, target_width: int = 440) -> pygame.Surface | None:
        cache_key = f"title_logo:{target_width}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        sheet = self._get_sheet("title_screen.png", colorkey=(255, 0, 220))
        if sheet is None:
            return None
        target_height = int(round(target_width * (88 / 176)))
        surf = self._slice(sheet, (1, 60, 176, 88), target_width, target_height)
        self._cache[cache_key] = surf
        return surf

    def get_cursor_icon(self, size: int = 20) -> pygame.Surface | None:
        cache_key = f"cursor:{size}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        sheet = self._get_sheet("title_screen.png", colorkey=(255, 0, 220))
        if sheet is not None:
            surf = self._slice(sheet, (3, 155, 8, 8), size, size)
            self._cache[cache_key] = surf
            return surf
        return self.get_item_frame("mushroom", 0, size, size)

    def _generate_procedural(self, key: str, w: int, h: int) -> pygame.Surface:
        surf = pygame.Surface((max(1, w), max(1, h)), pygame.SRCALPHA)

        if key.startswith("mario_"):
            cap_color = (224, 36, 36)
            overalls = (32, 72, 200)
            if "FIRE" in key:
                cap_color = (245, 245, 245)
                overalls = (220, 48, 32)
            elif "ICE" in key:
                cap_color = (120, 225, 255)
                overalls = (30, 120, 210)
            skin = (255, 204, 153)
            pygame.draw.rect(surf, cap_color, (2, 0, w - 4, int(h * 0.25)))
            pygame.draw.rect(surf, cap_color, (0, int(h * 0.16), w, int(h * 0.12)))
            pygame.draw.rect(surf, skin, (4, int(h * 0.25), w - 8, int(h * 0.24)))
            pygame.draw.rect(surf, (40, 25, 10), (w - 9, int(h * 0.29), 3, 4))
            pygame.draw.rect(surf, overalls, (2, int(h * 0.48), w - 4, int(h * 0.36)))
            pygame.draw.rect(surf, (110, 60, 20), (2, int(h * 0.84), w // 2 - 3, h - int(h * 0.84)))
            pygame.draw.rect(
                surf, (110, 60, 20), (w // 2 + 1, int(h * 0.84), w // 2 - 3, h - int(h * 0.84))
            )
            return surf

        if key == "goomba":
            pygame.draw.ellipse(surf, (158, 86, 36), (1, 2, w - 2, int(h * 0.68)))
            pygame.draw.rect(surf, (235, 200, 160), (6, int(h * 0.55), w - 12, int(h * 0.3)))
            pygame.draw.rect(surf, (20, 20, 20), (6, 8, 5, 6))
            pygame.draw.rect(surf, (20, 20, 20), (w - 11, 8, 5, 6))
            pygame.draw.rect(surf, (70, 35, 15), (2, h - 6, 9, 6))
            pygame.draw.rect(surf, (70, 35, 15), (w - 11, h - 6, 9, 6))
            return surf

        if key in ("koopa", "fly_koopa", "fire_koopa"):
            shell_col = (34, 177, 76) if key != "fire_koopa" else (210, 50, 40)
            pygame.draw.rect(surf, (245, 210, 90), (4, 2, 10, 12))
            pygame.draw.ellipse(surf, shell_col, (2, 10, w - 4, h - 14))
            pygame.draw.rect(surf, (240, 220, 160), (4, h - 6, 7, 6))
            pygame.draw.rect(surf, (240, 220, 160), (w - 11, h - 6, 7, 6))
            if key == "fly_koopa":
                pygame.draw.polygon(surf, (250, 250, 255), [(6, 12), (0, 2), (12, 8)])
            return surf

        if key == "shell":
            pygame.draw.ellipse(surf, (34, 177, 76), (1, 2, w - 2, h - 4))
            pygame.draw.ellipse(surf, (240, 220, 140), (5, 6, w - 10, h - 12))
            return surf

        if key == "piranha":
            pygame.draw.rect(surf, (28, 160, 60), (w // 2 - 4, h // 2, 8, h // 2))
            pygame.draw.ellipse(surf, (220, 38, 38), (2, 0, w - 4, h // 2 + 6))
            pygame.draw.circle(surf, (255, 255, 255), (9, 8), 3)
            pygame.draw.circle(surf, (255, 255, 255), (w - 9, 10), 3)
            return surf

        if key == "hammer_bro":
            pygame.draw.rect(surf, (40, 130, 55), (3, 2, w - 6, 12))
            pygame.draw.rect(surf, (245, 215, 130), (5, 12, w - 10, 10))
            pygame.draw.rect(surf, (40, 150, 65), (2, 18, w - 4, h - 22))
            return surf

        if key in ("bowser", "bowser_enraged"):
            body_col = (210, 50, 40) if key == "bowser_enraged" else (42, 135, 58)
            shell_col = (145, 30, 25) if key == "bowser_enraged" else (55, 105, 45)
            pygame.draw.ellipse(surf, shell_col, (6, 8, w - 10, h - 14))
            pygame.draw.rect(surf, body_col, (2, 10, w - 14, h - 18))
            pygame.draw.rect(surf, (240, 210, 110), (4, h - 12, w - 18, 10))
            pygame.draw.polygon(surf, (245, 240, 200), [(6, 10), (2, 0), (12, 8)])
            pygame.draw.polygon(surf, (245, 240, 200), [(w - 14, 14), (w - 4, 10), (w - 10, 22)])
            pygame.draw.rect(surf, (255, 50, 30), (6, 16, 6, 5))
            return surf

        if key in ("mushroom", "life_mushroom"):
            cap = (225, 40, 40) if key == "mushroom" else (40, 195, 70)
            pygame.draw.ellipse(surf, cap, (1, 1, w - 2, int(h * 0.62)))
            pygame.draw.circle(surf, (250, 250, 250), (w // 3, int(h * 0.3)), 4)
            pygame.draw.circle(surf, (250, 250, 250), (2 * w // 3, int(h * 0.3)), 4)
            pygame.draw.rect(surf, (245, 220, 180), (6, int(h * 0.56), w - 12, int(h * 0.4)))
            return surf

        if key in ("fire_flower", "ice_flower"):
            petal = (255, 110, 20) if key == "fire_flower" else (110, 220, 255)
            pygame.draw.rect(surf, (40, 170, 60), (w // 2 - 3, h // 2, 6, h // 2))
            pygame.draw.ellipse(surf, petal, (2, 2, w - 4, h // 2 + 2))
            pygame.draw.ellipse(surf, (255, 245, 180), (7, 6, w - 14, h // 2 - 6))
            return surf

        if key == "star":
            pygame.draw.polygon(
                surf,
                (255, 225, 40),
                [(w // 2, 0), (w - 2, h // 2), (w - 6, h), (6, h), (2, h // 2)],
            )
            return surf

        if key == "coin":
            pygame.draw.ellipse(surf, (250, 208, 30), (3, 1, w - 6, h - 2))
            pygame.draw.rect(surf, (255, 245, 150), (w // 2 - 2, 5, 4, h - 10))
            return surf

        if key in ("fireball", "iceball", "enemy_fireball"):
            col = (120, 230, 255) if key == "iceball" else (255, 100, 30)
            pygame.draw.ellipse(surf, col, (0, 0, w, h))
            return surf

        pygame.draw.rect(surf, (200, 200, 220), (0, 0, w, h), border_radius=3)
        return surf
