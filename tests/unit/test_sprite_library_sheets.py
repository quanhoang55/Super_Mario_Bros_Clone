"""Unit tests verifying SpriteLibrary sprite-sheet slicing, palettes, and UI rendering."""

from __future__ import annotations

from pathlib import Path

import pygame

from source.app.bootstrap import create_app
from source.app.views.sprites import SpriteLibrary


def test_sprite_library_slices_all_real_sheets(tmp_path: Path) -> None:
    pygame.init()
    try:
        pygame.display.set_mode((1, 1))
        lib = SpriteLibrary()

        # Mario forms & actions & Starman frames
        for form in ("SMALL", "BIG", "FIRE", "ICE"):
            for action in ("idle", "walk", "jump", "skid", "shoot", "dead"):
                spr = lib.get_player_frame(form, action, 1, 30, 48)
                assert spr.get_size() == (30, 48)
                assert spr.get_bounding_rect().width > 0

        star_spr = lib.get_player_frame("BIG", "walk", 0, 30, 48, star_phase=2)
        assert star_spr.get_bounding_rect().width > 0

        # Enemies & Boss & Shells
        for etype in (
            "goomba",
            "koopa",
            "fly_koopa",
            "fire_koopa",
            "piranha",
            "hammer_bro",
            "bowser",
        ):
            spr = lib.get_enemy_frame(etype, "PATROL", 1, "overworld", 32, 32)
            assert spr.get_size() == (32, 32)
            assert spr.get_bounding_rect().width > 0

        assert (
            lib.get_enemy_frame("goomba", "DYING", 0, "castle", 32, 16)
            .get_bounding_rect()
            .width
            > 0
        )
        assert (
            lib.get_enemy_frame("koopa", "SHELL_SLIDING", 1, "overworld", 30, 26)
            .get_bounding_rect()
            .width
            > 0
        )
        assert (
            lib.get_enemy_frame("bowser", "PATROL", 2, "castle", 56, 56, enraged=True)
            .get_bounding_rect()
            .width
            > 0
        )

        # Items & Projectiles
        for item in (
            "mushroom",
            "life_mushroom",
            "fire_flower",
            "ice_flower",
            "star",
            "coin",
            "hud_coin",
        ):
            ispr = lib.get_item_frame(item, 1, 28, 28)
            assert ispr.get_size() == (28, 28)
            assert ispr.get_bounding_rect().width > 0

        for proj in ("fireball", "iceball", "hammer", "enemy_fireball"):
            pspr = lib.get_projectile_frame(proj, 1, 16, 16)
            assert pspr.get_size() == (16, 16)
            assert pspr.get_bounding_rect().width > 0

        # Tiles & Title screen & Scenery
        for theme in ("overworld", "underground", "athletic", "castle"):
            for tkey in (
                "GROUND",
                "BRICK",
                "HARD_BLOCK",
                "USED_BLOCK",
                "QUESTION",
                "AXE",
            ):
                tspr = lib.get_tile_surface(tkey, theme, 1, 32)
                assert tspr is not None and tspr.get_size() == (32, 32)

        assert lib.get_title_logo(340) is not None
        assert lib.get_cursor_icon(18) is not None
        assert lib.get_scenery("castle", scale=2) is not None

        # Graceful fallback when graphics_dir lacks PNG sheets
        empty_lib = SpriteLibrary(graphics_dir=tmp_path)
        fb = empty_lib.get_player_frame("ICE", "idle", 0, 26, 48)
        assert fb.get_size() == (26, 48)
    finally:
        pygame.quit()


def test_title_screen_and_all_levels_render_cleanly() -> None:
    app = create_app(start_playing=False)
    try:
        # Render Title Menu frames
        for _ in range(5):
            app.step(1.0 / 60.0)

        # Switch through each level theme and render a frame
        for lid in (
            "level_1",
            "level_2",
            "level_3",
            "level_4",
            "level_5_boss",
            "level_6",
            "level_7",
            "level_8_final_boss",
        ):
            app.ctx.session.start_level(lid, "campaign")
            app.ctx.session.tick(1.0 / 60.0)
            app.step(1.0 / 60.0)
    finally:
        pygame.quit()
