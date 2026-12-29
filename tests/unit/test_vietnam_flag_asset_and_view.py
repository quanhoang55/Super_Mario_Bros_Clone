"""Unit tests for the Vietnam flag sprite asset, procedural fallback, and FlagpoleView."""

from __future__ import annotations

from pathlib import Path

import pygame

from source.app.views.sprites import (
    VIETNAM_FLAG_RED,
    VIETNAM_FLAG_YELLOW,
    SpriteLibrary,
    build_procedural_vietnam_flag,
)
from source.app.views.world_views import FlagpoleView, LevelView
from source.infra.level_loader import JsonLevelLoader

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FLAG_ASSET_PATH = PROJECT_ROOT / "resources" / "graphics" / "vietnam_flag.png"


def _contains_color(surface: pygame.Surface, target: tuple[int, int, int]) -> bool:
    w, h = surface.get_size()
    for y in range(h):
        for x in range(w):
            r, g, b, a = surface.get_at((x, y))
            if a > 0 and (r, g, b) == target:
                return True
    return False


def test_vietnam_flag_asset_exists_and_has_flag_colors() -> None:
    assert FLAG_ASSET_PATH.exists(), f"Missing {FLAG_ASSET_PATH}"
    assert FLAG_ASSET_PATH.stat().st_size > 0
    pygame.init()
    try:
        surf = pygame.image.load(str(FLAG_ASSET_PATH))
        w, h = surf.get_size()
        assert w > 0 and h > 0
        assert _contains_color(surf, VIETNAM_FLAG_RED)
        assert _contains_color(surf, VIETNAM_FLAG_YELLOW)
    finally:
        pygame.quit()


def test_procedural_vietnam_flag_fallback_uses_exact_colors(tmp_path: Path) -> None:
    pygame.init()
    try:
        # SpriteLibrary pointed at empty dir must trigger procedural fallback
        sprites = SpriteLibrary(graphics_dir=tmp_path)
        flag = sprites.get_vietnam_flag(34, 22)
        assert flag.get_size() == (34, 22)
        assert _contains_color(flag, VIETNAM_FLAG_RED)
        assert _contains_color(flag, VIETNAM_FLAG_YELLOW)

        direct = build_procedural_vietnam_flag(34, 22)
        assert direct.get_size() == (34, 22)
        assert _contains_color(direct, VIETNAM_FLAG_RED)
        assert _contains_color(direct, VIETNAM_FLAG_YELLOW)

        # FLAG_PENNANT tile lookup delegates to Vietnam flag across all themes
        for theme in ("overworld", "underground", "athletic", "castle"):
            pennant = sprites.get_tile_surface("FLAG_PENNANT", theme, 0, 32)
            assert pennant is not None
            assert _contains_color(pennant, VIETNAM_FLAG_RED)
            assert _contains_color(pennant, VIETNAM_FLAG_YELLOW)
    finally:
        pygame.quit()


def test_flagpole_view_renders_vietnam_flag_for_every_flagpole_level() -> None:
    loader = JsonLevelLoader()
    pygame.init()
    try:
        sprites = SpriteLibrary()
        level_view = LevelView(sprites)
        fp_view = FlagpoleView(sprites)
        assert fp_view.get_flag_surface(32).get_size()[0] > 0

        levels_with_flagpoles = [
            loader.load_level(summary.level_id)
            for summary in loader.list_levels()
            if loader.load_level(summary.level_id).flagpole_x is not None
        ]
        assert len(levels_with_flagpoles) >= 1

        for level in levels_with_flagpoles:
            canvas = pygame.Surface((800, 480))
            cam_x = max(0.0, (level.flagpole_x or 0.0) - 400.0)
            level_view.render(canvas, level, cam_x, 0.0)
            assert _contains_color(canvas, VIETNAM_FLAG_RED)
            assert _contains_color(canvas, VIETNAM_FLAG_YELLOW)
    finally:
        pygame.quit()
