"""World, Entity, BossHPBar, Pooled VFX, and HudView (IHudObserver) renderers."""

from __future__ import annotations

import math
import random
from typing import Any

import pygame

from source.app.pool import BrickPiece, FireBallEffect, GenericPool, ScorePopUp
from source.app.views.sprites import SpriteLibrary
from source.core.entities.base import Direction, EnemyState
from source.core.entities.enemy import EnemyEntity
from source.core.entities.player import PlayerEntity
from source.core.level import LevelData, TileType
from source.core.ports import HudSnapshot, IHudObserver
from source.core.rules.session import GameSession


def _anim_time() -> float:
    return pygame.time.get_ticks() / 1000.0


def _draw_shadowed_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    color: tuple[int, int, int],
    pos: tuple[int, int],
    shadow_color: tuple[int, int, int] = (10, 10, 18),
) -> None:
    shadow = font.render(text, True, shadow_color)
    surface.blit(shadow, (pos[0] + 2, pos[1] + 2))
    fg = font.render(text, True, color)
    surface.blit(fg, pos)


class LevelView:
    """Renders parallax scenery, themed tiles, platforms, checkpoints, flagpole, axe, and lava."""

    THEMES = {
        "overworld": ((107, 140, 255), (168, 92, 42), (48, 176, 72)),
        "underground": ((12, 14, 24), (44, 72, 128), (36, 110, 160)),
        "athletic": ((107, 152, 255), (204, 126, 62), (72, 188, 96)),
        "castle": ((16, 12, 18), (88, 88, 98), (120, 120, 132)),
    }

    def __init__(self, sprites: SpriteLibrary | None = None) -> None:
        self.sprites = sprites

    def _render_backdrop(
        self,
        surface: pygame.Surface,
        level: LevelData,
        cam_x: float,
        cam_y: float,
    ) -> None:
        ts = level.tile_map.tile_size
        view_w, view_h = surface.get_size()
        t = _anim_time()

        if level.theme in ("overworld", "athletic"):
            # Soft atmospheric gradient band near horizon
            horizon_band = pygame.Surface((view_w, 96), pygame.SRCALPHA)
            horizon_band.fill((160, 195, 255, 38))
            surface.blit(horizon_band, (0, view_h - 160))

            if self.sprites is not None:
                cloud_s = self.sprites.get_scenery("cloud_small", scale=2)
                cloud_w = self.sprites.get_scenery("cloud_wide", scale=2)
                for idx in range(0, 12):
                    world_cx = idx * 340 + 60
                    screen_cx = int(world_cx - cam_x * 0.45)
                    cy = 68 + (idx % 3) * 34
                    spr = cloud_w if idx % 2 == 1 else cloud_s
                    if spr is not None and -160 < screen_cx < view_w + 160:
                        surface.blit(spr, (screen_cx, cy))

                # Ground-anchored hills & bushes (only stamped where ground exists)
                ground_y = 13 * ts
                hill_big = self.sprites.get_scenery("hill_big", scale=2)
                hill_small = self.sprites.get_scenery("hill_small", scale=2)
                bush_wide = self.sprites.get_scenery("bush_wide", scale=2)
                bush_small = self.sprites.get_scenery("bush_small", scale=2)

                for idx in range(0, 10):
                    tx_base = idx * 10 + 1
                    if tx_base < level.tile_map.width and (
                        level.tile_map.get_tile(tx_base, 13) == TileType.GROUND
                    ):
                        deco = hill_big if idx % 2 == 0 else hill_small
                        if deco is not None:
                            dx = int(tx_base * ts - cam_x)
                            dy = int(ground_y - deco.get_height() - cam_y)
                            if -200 < dx < view_w + 200:
                                surface.blit(deco, (dx, dy))

                    bx_tile = idx * 10 + 5
                    if (
                        bx_tile + 2 < level.tile_map.width
                        and level.tile_map.get_tile(bx_tile, 13) == TileType.GROUND
                        and level.tile_map.get_tile(bx_tile + 2, 13) == TileType.GROUND
                    ):
                        bush = bush_wide if idx % 2 == 0 else bush_small
                        if bush is not None:
                            dx = int(bx_tile * ts - cam_x)
                            dy = int(ground_y - bush.get_height() - cam_y)
                            if -160 < dx < view_w + 160:
                                surface.blit(bush, (dx, dy))

                # End-of-stage castle next to flagpole
                if level.flagpole_x is not None:
                    castle = self.sprites.get_scenery("castle", scale=2)
                    if castle is not None:
                        cx = int(level.flagpole_x + 3 * ts - cam_x)
                        cy = int(ground_y - castle.get_height() - cam_y)
                        if -220 < cx < view_w + 220:
                            surface.blit(castle, (cx, cy))
        elif level.theme == "underground":
            for idx in range(14):
                px = int(idx * 240 - (cam_x * 0.35) % 240)
                pygame.draw.rect(surface, (20, 26, 44), (px, 34, 28, view_h - 34))
                pygame.draw.rect(surface, (28, 38, 62), (px + 4, 34, 6, view_h - 34))
        elif level.theme == "castle":
            for idx in range(14):
                px = int(idx * 220 - (cam_x * 0.4) % 220)
                pygame.draw.rect(surface, (28, 22, 32), (px, 34, 34, view_h - 34))
                pygame.draw.rect(surface, (42, 34, 48), (px + 4, 34, 8, view_h - 34))
                # Subtle flickering castle torch
                glow_r = 10 + int(2 * math.sin(t * 7.0 + idx))
                torch_y = 140 + (idx % 2) * 28
                glow = pygame.Surface((glow_r * 2 + 4, glow_r * 2 + 4), pygame.SRCALPHA)
                pygame.draw.circle(
                    glow, (255, 110, 30, 50), (glow_r + 2, glow_r + 2), glow_r
                )
                surface.blit(glow, (px + 17 - glow_r - 2, torch_y - glow_r - 2))
                pygame.draw.rect(surface, (110, 75, 45), (px + 14, torch_y, 6, 14))
                pygame.draw.circle(surface, (255, 175, 45), (px + 17, torch_y - 2), 4)

    def _draw_fallback_tile(
        self,
        surface: pygame.Surface,
        tile: TileType,
        sx: int,
        sy: int,
        ts: int,
        ground_col: tuple[int, int, int],
        accent_col: tuple[int, int, int],
    ) -> None:
        rect = pygame.Rect(sx, sy, ts, ts)
        if tile == TileType.GROUND:
            pygame.draw.rect(surface, ground_col, rect)
            pygame.draw.rect(surface, accent_col, (sx, sy, ts, 6))
        elif tile == TileType.BRICK:
            pygame.draw.rect(surface, (186, 86, 46), rect)
            pygame.draw.rect(surface, (90, 40, 20), rect, 2)
        elif tile == TileType.QUESTION:
            pygame.draw.rect(surface, (242, 186, 40), rect)
            pygame.draw.rect(surface, (130, 82, 12), rect, 2)
        elif tile == TileType.USED_BLOCK:
            pygame.draw.rect(surface, (112, 92, 76), rect)
            pygame.draw.rect(surface, (56, 44, 36), rect, 2)
        elif tile == TileType.HARD_BLOCK:
            pygame.draw.rect(surface, (124, 124, 134), rect)
            pygame.draw.rect(surface, (60, 60, 68), rect, 2)
        elif tile in (
            TileType.PIPE_TOP_L,
            TileType.PIPE_TOP_R,
            TileType.PIPE_BODY_L,
            TileType.PIPE_BODY_R,
        ):
            pygame.draw.rect(surface, (36, 178, 66), rect)
            pygame.draw.rect(surface, (18, 92, 34), rect, 2)
        elif tile == TileType.FLAGPOLE:
            pygame.draw.rect(surface, (220, 225, 230), (sx + ts // 2 - 3, sy, 6, ts))
        elif tile == TileType.AXE:
            pygame.draw.rect(surface, (230, 200, 40), (sx + 6, sy + 4, ts - 12, ts - 8))
            pygame.draw.rect(surface, (240, 70, 50), (sx + 4, sy + 2, 12, 14))

    def render(
        self, surface: pygame.Surface, level: LevelData, cam_x: float, cam_y: float
    ) -> None:
        sky_col, ground_col, accent_col = self.THEMES.get(
            level.theme, self.THEMES["overworld"]
        )
        surface.fill(sky_col)
        self._render_backdrop(surface, level, cam_x, cam_y)

        tile_map = level.tile_map
        ts = tile_map.tile_size
        w, _ = surface.get_size()
        min_tx = max(0, int(cam_x // ts) - 1)
        max_tx = min(tile_map.width - 1, int((cam_x + w) // ts) + 2)
        t = _anim_time()
        q_frame = int(t * 6.0) % 4
        axe_frame = int(t * 8.0) % 3
        wave_shift = int(t * 16.0) % ts

        tile_key_map = {
            TileType.GROUND: "GROUND",
            TileType.BRICK: "BRICK",
            TileType.QUESTION: "QUESTION",
            TileType.USED_BLOCK: "USED_BLOCK",
            TileType.HARD_BLOCK: "HARD_BLOCK",
            TileType.PIPE_TOP_L: "PIPE_TOP_L",
            TileType.PIPE_TOP_R: "PIPE_TOP_R",
            TileType.PIPE_BODY_L: "PIPE_BODY_L",
            TileType.PIPE_BODY_R: "PIPE_BODY_R",
            TileType.AXE: "AXE",
        }

        for ty in range(tile_map.height):
            for tx in range(min_tx, max_tx + 1):
                tile = tile_map.get_tile(tx, ty)
                if tile == TileType.EMPTY:
                    continue
                sx = int(tx * ts - cam_x)
                sy = int(ty * ts - cam_y)

                if tile == TileType.LAVA:
                    pygame.draw.rect(surface, (226, 46, 14), (sx, sy, ts, ts))
                    if tile_map.get_tile(tx, ty - 1) != TileType.LAVA:
                        for px in range(0, ts, 4):
                            crest = int(
                                3 * math.sin((px + wave_shift) * (2 * math.pi / ts))
                            )
                            pygame.draw.rect(
                                surface, (255, 165, 38), (sx + px, sy, 4, 5 + crest)
                            )
                            pygame.draw.rect(
                                surface, (255, 240, 150), (sx + px, sy, 4, 2)
                            )
                    continue

                if tile == TileType.BRIDGE:
                    # Bowser castle slatted bridge with white guard posts
                    pygame.draw.rect(surface, (196, 86, 36), (sx, sy + 6, ts, 10))
                    pygame.draw.rect(surface, (242, 242, 248), (sx, sy, ts, 5))
                    for seg_x in range(0, ts, 8):
                        pygame.draw.rect(
                            surface, (110, 42, 16), (sx + seg_x, sy + 6, 2, 10)
                        )
                        pygame.draw.rect(
                            surface, (165, 165, 180), (sx + seg_x + 2, sy + 2, 4, 3)
                        )
                    continue

                if tile == TileType.FLAGPOLE:
                    is_top = (
                        ty == 0 or tile_map.get_tile(tx, ty - 1) != TileType.FLAGPOLE
                    )
                    spr = None
                    if self.sprites is not None:
                        fkey = "FLAGPOLE_TOP" if is_top else "FLAGPOLE_SHAFT"
                        spr = self.sprites.get_tile_surface(fkey, level.theme, 0, ts)
                    if spr is not None:
                        surface.blit(spr, (sx, sy))
                    else:
                        self._draw_fallback_tile(
                            surface, tile, sx, sy, ts, ground_col, accent_col
                        )
                        if is_top:
                            pygame.draw.circle(
                                surface, (60, 215, 70), (sx + ts // 2, sy + 6), 7
                            )

                    if is_top and self.sprites is not None:
                        pennant = self.sprites.get_tile_surface(
                            "FLAG_PENNANT", level.theme, 0, ts
                        )
                        if pennant is not None:
                            surface.blit(pennant, (sx - ts + 10, sy + ts // 2))
                    continue

                if tile == TileType.AXE:
                    # Subtle chain link below the axe connecting to bridge
                    pygame.draw.line(
                        surface,
                        (225, 225, 235),
                        (sx + 6, sy + ts - 2),
                        (sx - ts // 2, sy + ts + 10),
                        3,
                    )

                if self.sprites is not None and tile in tile_key_map:
                    frame = q_frame if tile == TileType.QUESTION else axe_frame
                    spr = self.sprites.get_tile_surface(
                        tile_key_map[tile], level.theme, frame, ts
                    )
                    if spr is not None:
                        surface.blit(spr, (sx, sy))
                        continue

                self._draw_fallback_tile(
                    surface, tile, sx, sy, ts, ground_col, accent_col
                )

        for plat in level.moving_platforms:
            px = int(plat.x - cam_x)
            py = int(plat.y - cam_y)
            pw = int(plat.width)
            ph = int(plat.height)
            if self.sprites is not None:
                surface.blit(self.sprites.get_moving_platform(pw, ph), (px, py))
            else:
                pygame.draw.rect(surface, (235, 195, 85), (px, py, pw, ph))
                pygame.draw.rect(surface, (120, 82, 25), (px, py, pw, ph), 2)

        for cp in level.checkpoints:
            cx = int(cp.x - cam_x)
            cy = int(cp.y - cam_y)
            flag_col = (56, 232, 108) if cp.reached else (228, 62, 58)
            trim_col = (210, 255, 220) if cp.reached else (255, 215, 200)
            pygame.draw.rect(surface, (45, 45, 58), (cx - 1, cy - 30, 6, 52))
            pygame.draw.rect(surface, (230, 234, 240), (cx, cy - 29, 4, 50))
            pygame.draw.circle(surface, (255, 215, 64), (cx + 2, cy - 30), 5)
            wave = int(2 * math.sin(t * 7.0)) if cp.reached else 0
            pygame.draw.polygon(
                surface,
                flag_col,
                [(cx + 4, cy - 28), (cx + 24, cy - 20 + wave), (cx + 4, cy - 12)],
            )
            pygame.draw.polygon(
                surface,
                trim_col,
                [(cx + 4, cy - 28), (cx + 24, cy - 20 + wave), (cx + 4, cy - 12)],
                1,
            )


class PlayerView:
    """Renders animated Mario sprites with Star palettes, facing flip, and hit-flash."""

    def __init__(self, sprites: SpriteLibrary) -> None:
        self.sprites = sprites

    def render(
        self, surface: pygame.Surface, player: PlayerEntity, cam_x: float, cam_y: float
    ) -> None:
        if player.invincible_timer > 0.0 and int(player.invincible_timer * 16) % 2 == 1:
            return

        t = _anim_time()
        action = "idle"
        frame = 0
        if player.is_dead:
            action = "dead"
        elif not player.on_ground:
            action = "jump"
        elif player.shoot_cooldown > 0.14:
            action = "shoot"
        elif abs(player.velocity.x) > 18.0:
            skidding = (
                player.velocity.x > 35.0 and player.facing == Direction.LEFT
            ) or (player.velocity.x < -35.0 and player.facing == Direction.RIGHT)
            if skidding:
                action = "skid"
            else:
                action = "walk"
                speed_factor = max(6.0, min(16.0, abs(player.velocity.x) / 18.0))
                frame = int(t * speed_factor) % 3

        is_small = player.form.value == "SMALL" or player.is_dead
        draw_w = 32 if is_small else 30
        draw_h = 32 if is_small else 48
        star_phase = int(t * 16.0) % 4 if player.is_star_invincible else -1

        sprite = self.sprites.get_player_frame(
            form=player.form.value,
            action=action,
            frame=frame,
            width=draw_w,
            height=draw_h,
            star_phase=star_phase,
        )
        if player.facing == Direction.LEFT:
            sprite = pygame.transform.flip(sprite, True, False)

        draw_x = int(player.aabb.center_x - draw_w / 2.0 - cam_x)
        draw_y = int(player.aabb.bottom - draw_h - cam_y)
        surface.blit(sprite, (draw_x, draw_y))


class EnemyView:
    """Renders animated enemies, squashed/shell states, ice-block overlays, and Bowser aura."""

    def __init__(self, sprites: SpriteLibrary) -> None:
        self.sprites = sprites

    def render(
        self,
        surface: pygame.Surface,
        enemy: EnemyEntity,
        cam_x: float,
        cam_y: float,
        theme: str = "overworld",
    ) -> None:
        if not enemy.active:
            return

        t = _anim_time()
        w = int(enemy.width)
        h = int(enemy.height)
        boss_info = enemy.boss_status()
        enraged = bool(boss_info is not None and boss_info[2])

        draw_w = max(w, 32) if boss_info is None else max(w, 56)
        draw_h = h if boss_info is None else max(h, 56)
        if enemy.enemy_type == "goomba" and enemy.state == EnemyState.DYING:
            draw_w = max(w, 32)
            draw_h = 16
        elif enemy.is_shell():
            draw_w = max(w, 30)
            draw_h = max(h, 28)
        elif enemy.enemy_type in (
            "koopa",
            "fly_koopa",
            "fire_koopa",
            "piranha",
            "hammer_bro",
        ):
            draw_w = max(w, 32)
            draw_h = max(h, 42)
        elif enemy.enemy_type == "goomba":
            draw_w = max(w, 30)
            draw_h = max(h, 30)

        frame_rate = 10.0 if enemy.state == EnemyState.SHELL_SLIDING else 6.0
        if enraged:
            frame_rate = 9.0
        frame = int(t * frame_rate) + (enemy.entity_id % 4)
        if enemy.state in (EnemyState.FROZEN, EnemyState.SHELL_IDLE):
            frame = 0

        # If winged FlyKoopa lost its wings on stomp, render as grounded Koopa
        render_type = enemy.enemy_type
        if render_type == "fly_koopa" and not getattr(enemy, "winged", True):
            render_type = "koopa"

        sprite = self.sprites.get_enemy_frame(
            enemy_type=render_type,
            state_name=enemy.state.value,
            frame=frame,
            theme=theme,
            width=draw_w,
            height=draw_h,
            enraged=enraged,
        )
        if enemy.facing == Direction.RIGHT:
            sprite = pygame.transform.flip(sprite, True, False)

        draw_x = int(enemy.aabb.center_x - draw_w / 2.0 - cam_x)
        draw_y = int(enemy.aabb.bottom - draw_h - cam_y)
        surface.blit(sprite, (draw_x, draw_y))

        if enemy.is_frozen_block():
            bx = int(enemy.position.x - cam_x) - 2
            by = int(enemy.position.y - cam_y) - 2
            bw = w + 4
            bh = h + 4
            ice_overlay = pygame.Surface((bw, bh), pygame.SRCALPHA)
            ice_overlay.fill((110, 225, 255, 135))
            pygame.draw.rect(ice_overlay, (235, 252, 255, 230), (0, 0, bw, bh), 2)
            pygame.draw.line(ice_overlay, (255, 255, 255, 200), (4, 6), (12, 2), 2)
            pygame.draw.line(
                ice_overlay,
                (255, 255, 255, 180),
                (bw - 12, bh - 4),
                (bw - 4, bh - 12),
                2,
            )
            surface.blit(ice_overlay, (bx, by))


class BossHpBar:
    """Renders Bowser HP bar when boss is active."""

    def render(self, surface: pygame.Surface, snapshot: HudSnapshot) -> None:
        if snapshot.boss_hp is None or snapshot.boss_max_hp is None:
            return
        bar_w = 260
        bar_h = 14
        x = (surface.get_width() - bar_w) // 2
        y = 60
        plate = pygame.Surface((bar_w + 20, 38), pygame.SRCALPHA)
        plate.fill((12, 10, 18, 210))
        surface.blit(plate, (x - 10, y - 20))
        pygame.draw.rect(
            surface,
            (180, 145, 80),
            (x - 10, y - 20, bar_w + 20, 38),
            1,
            border_radius=4,
        )

        font = pygame.font.SysFont("monospace", 13, bold=True)
        label = "KING BOWSER [ENRAGED!]" if snapshot.boss_enraged else "KING BOWSER"
        label_col = (255, 95, 80) if snapshot.boss_enraged else (255, 220, 120)
        _draw_shadowed_text(surface, font, label, label_col, (x, y - 17))

        pygame.draw.rect(
            surface, (20, 16, 24), (x - 2, y - 2, bar_w + 4, bar_h + 4), border_radius=3
        )
        pygame.draw.rect(
            surface,
            (215, 195, 140),
            (x - 1, y - 1, bar_w + 2, bar_h + 2),
            1,
            border_radius=3,
        )
        ratio = max(
            0.0, min(1.0, snapshot.boss_hp / float(max(1, snapshot.boss_max_hp)))
        )
        fill_col = (240, 44, 44) if snapshot.boss_enraged else (238, 138, 32)
        hi_col = (255, 130, 110) if snapshot.boss_enraged else (255, 200, 90)
        fill_w = int(bar_w * ratio)
        if fill_w > 0:
            pygame.draw.rect(surface, fill_col, (x, y, fill_w, bar_h), border_radius=2)
            pygame.draw.rect(surface, hi_col, (x, y, fill_w, 4), border_radius=2)


class HudView(IHudObserver):
    """Observer rendering top HUD bar, BossHpBar, and pooled visual particles."""

    _FORM_COLORS = {
        "SMALL": (220, 72, 62),
        "BIG": (236, 152, 48),
        "FIRE": (255, 92, 36),
        "ICE": (88, 212, 255),
    }

    def __init__(
        self,
        score_pool: GenericPool[ScorePopUp],
        brick_pool: GenericPool[BrickPiece],
        spark_pool: GenericPool[FireBallEffect],
        sprites: SpriteLibrary | None = None,
    ) -> None:
        self.score_pool = score_pool
        self.brick_pool = brick_pool
        self.spark_pool = spark_pool
        self.sprites = sprites
        self.latest_snapshot: HudSnapshot | None = None
        self.boss_bar = BossHpBar()
        self._attached_session: GameSession | None = None
        self._font: pygame.font.Font | None = None
        self._small_font: pygame.font.Font | None = None

    def attach(self, session: GameSession) -> None:
        if self._attached_session is not None and self._attached_session is not session:
            self._attached_session.unsubscribe(self)
        self._attached_session = session
        session.subscribe(self)

    def detach(self) -> None:
        if self._attached_session is not None:
            self._attached_session.unsubscribe(self)
            self._attached_session = None

    def on_hud_updated(self, snapshot: HudSnapshot) -> None:
        self.latest_snapshot = snapshot

    def on_event(self, event_type: str, payload: dict[str, Any]) -> None:
        if event_type in ("score_popup", "ice_shell_chain"):
            pop = self.score_pool.acquire()
            pop.x = float(payload.get("x", 0.0))
            pop.y = float(payload.get("y", 0.0))
            pop.text = str(payload.get("score", ""))
            pop.lifetime = 0.85
        elif event_type == "brick_broken":
            bx = float(payload.get("x", 0.0))
            by = float(payload.get("y", 0.0))
            for vx, vy in ((-110, -240), (110, -240), (-75, -160), (75, -160)):
                piece = self.brick_pool.acquire()
                piece.x = bx + 12.0
                piece.y = by + 12.0
                piece.vx = float(vx)
                piece.vy = float(vy)
                piece.lifetime = 0.75
        elif event_type in ("enemy_frozen", "boss_damaged"):
            spark = self.spark_pool.acquire()
            spark.x = float(payload.get("x", 0.0))
            spark.y = float(payload.get("y", 0.0))
            spark.color = (
                (120, 225, 255) if event_type == "enemy_frozen" else (255, 110, 40)
            )
            spark.lifetime = 0.35

    def update_particles(self, dt: float) -> None:
        for pop in self.score_pool.active_items():
            pop.y += pop.vy * dt
            pop.lifetime -= dt
            if pop.lifetime <= 0.0:
                self.score_pool.release(pop)

        for piece in self.brick_pool.active_items():
            piece.x += piece.vx * dt
            piece.y += piece.vy * dt
            piece.vy += 800.0 * dt
            piece.lifetime -= dt
            if piece.lifetime <= 0.0:
                self.brick_pool.release(piece)

        for spark in self.spark_pool.active_items():
            spark.radius += 28.0 * dt
            spark.lifetime -= dt
            if spark.lifetime <= 0.0:
                self.spark_pool.release(spark)

    def reset_pools(self) -> None:
        self.score_pool.release_all()
        self.brick_pool.release_all()
        self.spark_pool.release_all()

    def render(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if self._font is None:
            self._font = pygame.font.SysFont("monospace", 17, bold=True)
        if self._small_font is None:
            self._small_font = pygame.font.SysFont("monospace", 14, bold=True)

        for piece in self.brick_pool.active_items():
            px = int(piece.x - cam_x)
            py = int(piece.y - cam_y)
            pygame.draw.rect(surface, (198, 88, 38), (px, py, 10, 10))
            pygame.draw.rect(surface, (245, 190, 155), (px + 1, py + 1, 8, 3))
            pygame.draw.rect(surface, (40, 18, 8), (px, py, 10, 10), 1)
        for spark in self.spark_pool.active_items():
            rad = max(3, int(spark.radius))
            cx = int(spark.x - cam_x)
            cy = int(spark.y - cam_y)
            pygame.draw.circle(surface, spark.color, (cx, cy), rad, 2)
            pygame.draw.circle(surface, (255, 255, 255), (cx, cy), max(1, rad // 2), 1)
        for pop in self.score_pool.active_items():
            _draw_shadowed_text(
                surface,
                self._small_font,
                pop.text,
                (255, 245, 130),
                (int(pop.x - cam_x), int(pop.y - cam_y)),
            )

        if self.latest_snapshot is None:
            return
        snap = self.latest_snapshot
        bar = pygame.Surface((surface.get_width(), 34), pygame.SRCALPHA)
        bar.fill((10, 12, 22, 185))
        surface.blit(bar, (0, 0))
        pygame.draw.line(
            surface, (255, 255, 255, 35), (0, 34), (surface.get_width(), 34), 1
        )

        t = _anim_time()
        _draw_shadowed_text(
            surface, self._font, f"MARIO {snap.score:06d}", (248, 248, 252), (16, 7)
        )

        coin_x = 196
        if self.sprites is not None:
            coin_spr = self.sprites.get_item_frame("hud_coin", int(t * 7.0) % 4, 18, 18)
            surface.blit(coin_spr, (coin_x, 8))
            _draw_shadowed_text(
                surface,
                self._font,
                f"x{snap.coins:02d}",
                (255, 228, 92),
                (coin_x + 22, 7),
            )
        else:
            _draw_shadowed_text(
                surface,
                self._font,
                f"COINS x{snap.coins:02d}",
                (255, 228, 92),
                (coin_x, 7),
            )

        stage_num = (
            snap.level_id.replace("level_", "")
            .replace("_final_boss", "")
            .replace("_boss", "")
        )
        world_short = f"1-{stage_num}" if stage_num.isdigit() else snap.level_id.upper()
        _draw_shadowed_text(
            surface, self._font, f"W {world_short}", (185, 225, 255), (296, 7)
        )
        _draw_shadowed_text(
            surface, self._font, f"LIVES {snap.lives:02d}", (248, 248, 252), (400, 7)
        )

        time_val = int(math.ceil(snap.time_left))
        time_col = (255, 95, 80) if time_val <= 60 else (248, 248, 252)
        _draw_shadowed_text(
            surface, self._font, f"TIME {time_val:03d}", time_col, (526, 7)
        )

        form_col = self._FORM_COLORS.get(snap.player_form, (240, 240, 240))
        form_label = snap.player_form
        pygame.draw.rect(surface, (28, 32, 48), (668, 5, 116, 24), border_radius=3)
        pygame.draw.rect(surface, form_col, (668, 5, 116, 24), 2, border_radius=3)
        _draw_shadowed_text(surface, self._small_font, form_label, form_col, (682, 9))

        is_guest = snap.player_name.upper() == "GUEST"
        badge_txt = (
            "GUEST MODE (UNRANKED)" if is_guest else f"PLAYER: {snap.player_name}"
        )
        badge_col = (182, 194, 214) if is_guest else (112, 245, 165)
        badge_surf = self._small_font.render(badge_txt, True, badge_col)
        badge_bg = pygame.Surface((badge_surf.get_width() + 14, 20), pygame.SRCALPHA)
        badge_bg.fill((10, 12, 22, 165))
        surface.blit(badge_bg, (14, 38))
        _draw_shadowed_text(surface, self._small_font, badge_txt, badge_col, (21, 40))

        self.boss_bar.render(surface, snap)


def render_world(
    surface: pygame.Surface,
    session: GameSession,
    level_view: LevelView,
    player_view: PlayerView,
    enemy_view: EnemyView,
    hud_view: HudView,
    sprites: SpriteLibrary,
) -> None:
    """Render entire gameplay world with camera shake, items, projectiles, firesticks, and HUD."""
    cam_x = session.camera.x
    cam_y = session.camera.y
    if session.camera.shake_timer > 0.0:
        amp = int(session.camera.shake_intensity)
        cam_x += random.randint(-amp, amp)
        cam_y += random.randint(-amp, amp)

    t = _anim_time()
    item_frame = int(t * 8.0) % 4
    proj_frame = int(t * 14.0) % 4

    level_view.render(surface, session.level, cam_x, cam_y)

    for item in session.items:
        if item.active:
            bob = (
                int(2 * math.sin(t * 6.0 + item.entity_id))
                if item.item_type == "coin"
                else 0
            )
            spr = sprites.get_item_frame(
                item.item_type, item_frame, int(item.width), int(item.height)
            )
            surface.blit(
                spr, (int(item.position.x - cam_x), int(item.position.y - cam_y) + bob)
            )

    for stick in session.fire_sticks:
        px_pivot = int(stick.pivot_x - cam_x)
        py_pivot = int(stick.pivot_y - cam_y)
        pygame.draw.rect(surface, (70, 70, 82), (px_pivot - 7, py_pivot - 7, 14, 14))
        for idx, ball in enumerate(stick.get_ball_aabbs()):
            fb_spr = sprites.get_projectile_frame(
                "fireball", (proj_frame + idx) % 4, 14, 14
            )
            surface.blit(
                fb_spr,
                (int(ball.center_x - cam_x) - 7, int(ball.center_y - cam_y) - 7),
            )

    for enemy in session.enemies:
        enemy_view.render(surface, enemy, cam_x, cam_y, theme=session.level.theme)

    for proj in session.projectiles:
        if not proj.active:
            continue
        px = int(proj.position.x - cam_x)
        py = int(proj.position.y - cam_y)
        pw = int(proj.width)
        ph = int(proj.height)
        if proj.is_ice_block:
            pygame.draw.rect(surface, (115, 224, 255), (px, py, pw, ph))
            pygame.draw.rect(surface, (238, 252, 255), (px, py, pw, ph), 2)
            pygame.draw.line(
                surface, (255, 255, 255), (px + 4, py + 4), (px + pw - 6, py + 4), 2
            )
        elif proj.is_shell:
            spr = sprites.get_enemy_frame(
                "koopa",
                "SHELL_SLIDING",
                proj_frame,
                session.level.theme,
                max(pw, 30),
                max(ph, 26),
            )
            surface.blit(spr, (px, py))
        elif proj.is_player_owned:
            kind = "fireball" if "Fire" in proj.__class__.__name__ else "iceball"
            spr = sprites.get_projectile_frame(kind, proj_frame, 16, 16)
            surface.blit(
                spr,
                (
                    int(proj.aabb.center_x - 8 - cam_x),
                    int(proj.aabb.center_y - 8 - cam_y),
                ),
            )
        elif "Hammer" in proj.__class__.__name__:
            spr = sprites.get_projectile_frame("hammer", proj_frame, 20, 18)
            if proj.facing == Direction.RIGHT:
                spr = pygame.transform.flip(spr, True, False)
            surface.blit(
                spr,
                (
                    int(proj.aabb.center_x - 10 - cam_x),
                    int(proj.aabb.center_y - 9 - cam_y),
                ),
            )
        else:
            spr = sprites.get_projectile_frame("enemy_fireball", proj_frame, 34, 14)
            if proj.facing == Direction.RIGHT:
                spr = pygame.transform.flip(spr, True, False)
            surface.blit(
                spr,
                (
                    int(proj.aabb.center_x - 17 - cam_x),
                    int(proj.aabb.center_y - 7 - cam_y),
                ),
            )

    player_view.render(surface, session.player, cam_x, cam_y)
    hud_view.render(surface, cam_x, cam_y)
