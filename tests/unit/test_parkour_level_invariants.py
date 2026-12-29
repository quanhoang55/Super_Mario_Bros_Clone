"""Unit tests enforcing groundless aerial parkour invariants for vietnam_level."""

from __future__ import annotations

import math

import source.core.entities.enemy  # noqa: F401
import source.core.entities.items  # noqa: F401
from source.core.entities.registry import list_registered_enemies, list_registered_items
from source.core.level import TileType
from source.infra.level_loader import JsonLevelLoader


def _compute_kinematics() -> tuple[float, float]:
    loader = JsonLevelLoader()
    bal = loader.load_balance()
    g = bal.gravity
    v0 = bal.player_jump_velocity
    v_run = bal.player_run_speed
    v_thresh = 110.0
    h_max = (v0**2 - v_thresh**2) / (2.0 * g) + (v_thresh**2) / (2.0 * g * 0.80)
    t_up = (v0 - v_thresh) / g + v_thresh / (g * 0.80)
    t_down = v_thresh / (g * 0.80) + math.sqrt(2.0 * max(0.0, h_max - 5.0) / (g * 1.28))
    return h_max, v_run * (t_up + t_down)


def test_vietnam_level_has_zero_ground_and_open_abyss_bottom() -> None:
    loader = JsonLevelLoader()
    level = loader.load_level("vietnam_level")
    tm = level.tile_map

    ground_tiles = sum(
        1
        for ty in range(tm.height)
        for tx in range(tm.width)
        if tm.get_tile(tx, ty) == TileType.GROUND
    )
    assert ground_tiles == 0
    assert all(tm.get_tile(tx, tm.height - 1) == TileType.EMPTY for tx in range(tm.width))
    assert all(tm.get_tile(tx, tm.height - 2) == TileType.EMPTY for tx in range(tm.width))
    assert tm.pixel_width >= 800 * 3.2
    assert level.flagpole_x is not None


def test_vietnam_level_entities_are_registered_and_gaps_are_reachable() -> None:
    loader = JsonLevelLoader()
    level = loader.load_level("vietnam_level")
    ts = level.tile_map.tile_size
    h_max, max_jump_dist = _compute_kinematics()

    reg_enemies = set(list_registered_enemies())
    reg_items = set(list_registered_items())
    for spawn in level.enemy_spawns:
        assert spawn.enemy_type in reg_enemies
    for item in level.item_spawns:
        assert item.item_type in reg_items
    for content in level.tile_map.block_contents.values():
        assert content in reg_items or content == "coin"

    # Build sorted horizontal coverage intervals of solid landing surfaces & moving platforms
    intervals: list[tuple[float, float]] = []
    tm = level.tile_map
    for tx in range(tm.width):
        for ty in range(tm.height):
            if tm.is_solid(tx, ty) and (ty == 0 or not tm.is_solid(tx, ty - 1)):
                intervals.append((tx * ts, (tx + 1) * ts))
                break
    for plat in level.moving_platforms:
        start_x = min(plat.origin_x, plat.origin_x + plat.dx * plat.range_px)
        end_x = max(
            plat.origin_x + plat.width,
            plat.origin_x + plat.dx * plat.range_px + plat.width,
        )
        intervals.append((start_x, end_x))

    intervals.sort()
    merged: list[tuple[float, float]] = []
    for s, e in intervals:
        if not merged or s > merged[-1][1]:
            merged.append((s, e))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))

    for (_, prev_end), (curr_start, _) in zip(merged, merged[1:], strict=False):
        gap = curr_start - prev_end
        assert gap <= max_jump_dist * 0.75, f"Unreachable gap: {gap:.1f}px > {max_jump_dist:.1f}px"

    # Verify Big Mario overhead clearance (>= 48px) above floating platforms with roofs
    for tx in range(tm.width):
        for ty in range(2, tm.height):
            if tm.is_solid(tx, ty) and not tm.is_solid(tx, ty - 1) and tm.is_solid(tx, ty - 2):
                raise AssertionError(f"Insufficient Big Mario clearance above ({tx}, {ty})")
    assert h_max > ts * 4
