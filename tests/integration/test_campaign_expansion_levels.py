"""Integration and geometry tests for Campaign Expansion levels 1-6, 1-7, 1-8 and 1-5 brick fix."""

from __future__ import annotations

from pathlib import Path

import pygame
import pytest
from source.app.bootstrap import create_app
from source.app.states.screens import VictoryState
from source.core.entities.base import Direction, EnemyState, GameState, PlayerForm
from source.core.entities.boss import BowserEntity
from source.core.entities.registry import list_registered_enemies, list_registered_items
from source.core.level import TileType
from source.core.math2d import Vector2D
from source.core.ports import InputState
from source.core.rules.session import GameSession
from source.infra.json_save_storage import JsonSaveStorage
from source.infra.level_loader import JsonLevelLoader
from tests.conftest import SpyHudObserver, StubAudioService, StubInputProvider

EXPANSION_LEVEL_IDS = ("level_6", "level_7", "level_8_final_boss")


def test_level_5_gray_brick_platform_is_reachable_from_ground() -> None:
    loader = JsonLevelLoader()
    balance = loader.load_balance()
    level_5 = loader.load_level("level_5_boss")
    tm = level_5.tile_map
    ts = tm.tile_size

    # Analytical max jump height from balance.json (including 0.80 apex hang)
    v0 = balance.player_jump_velocity
    g = balance.gravity
    max_jump_height = (v0**2 - 110.0**2) / (2.0 * g) + (110.0**2) / (2.0 * g * 0.80)

    ground_top_y = 13 * ts
    brick_top_ys = [
        ty * ts
        for ty in range(5, 13)
        for tx in range(18, 26)
        if tm.get_tile(tx, ty) == TileType.HARD_BLOCK
    ]
    assert brick_top_ys, "Expected gray HARD_BLOCK platform near tx=20..23 in level_5_boss"
    required_climb = ground_top_y - min(brick_top_ys)
    assert required_climb <= max_jump_height - 16.0


@pytest.mark.parametrize("level_id", EXPANSION_LEVEL_IDS)
def test_expansion_level_loads_with_registered_entities_and_valid_items(level_id: str) -> None:
    loader = JsonLevelLoader()
    level = loader.load_level(level_id)

    registered_enemies = set(list_registered_enemies())
    registered_items = set(list_registered_items())

    assert level.tile_map.width >= 75
    assert level.tile_map.height == 15
    assert len(level.checkpoints) >= 1

    for sp in level.enemy_spawns:
        assert sp.enemy_type in registered_enemies, f"Unregistered enemy {sp.enemy_type}"
    for item_sp in level.item_spawns:
        assert item_sp.item_type in registered_items, f"Unregistered item {item_sp.item_type}"
    for content in level.tile_map.block_contents.values():
        assert content in registered_items, f"Unregistered block item {content}"


def test_expansion_levels_are_distinct_and_satisfy_jump_reachability_invariants() -> None:
    loader = JsonLevelLoader()
    balance = loader.load_balance()

    # Analytical jump span derived from balance.json constants
    v0 = balance.player_jump_velocity
    g = balance.gravity
    t_up = (v0 - 110.0) / g + 110.0 / (g * 0.80)
    h_max = (v0**2 - 110.0**2) / (2.0 * g) + (110.0**2) / (2.0 * g * 0.80)
    t_down = 110.0 / (g * 0.80) + (2.0 * max(0.0, h_max - 5.0) / (g * 1.28)) ** 0.5
    max_jump_distance = balance.player_run_speed * (t_up + t_down)

    grids: list[list[list[TileType]]] = []
    for lid in EXPANSION_LEVEL_IDS:
        level = loader.load_level(lid)
        tm = level.tile_map
        ts = tm.tile_size
        grids.append(tm.grid)

        # Every unsupported horizontal gap must stay strictly below max_jump_distance
        max_gap_tiles = 0
        cur_gap = 0
        for tx in range(tm.width):
            has_support = any(tm.is_solid(tx, ty) for ty in range(8, 15))
            if not has_support:
                cur_gap += 1
                max_gap_tiles = max(max_gap_tiles, cur_gap)
            else:
                cur_gap = 0
        assert max_gap_tiles * ts < max_jump_distance * 0.75

        # Ensure vertical clearance under overhang blocks fits Big Mario (48px)
        for tx in range(tm.width):
            if not tm.is_solid(tx, 13):
                continue
            for ty in range(8, 13):
                if (
                    tm.is_solid(tx, ty)
                    and not tm.is_solid(tx, ty + 1)
                    and all(not tm.is_solid(tx, below_y) for below_y in range(ty + 1, 13))
                ):
                    clearance_px = (13 - (ty + 1)) * ts
                    assert clearance_px >= 48.0, (
                        f"{lid} overhang at ({tx},{ty}) leaves {clearance_px}px < 48px"
                    )

    # Confirm non-cloned distinct tile layouts across all 3 levels
    assert grids[0] != grids[1]
    assert grids[1] != grids[2]
    assert grids[0] != grids[2]


def test_campaign_progression_advances_through_1_9_and_expands_to_11_pcus() -> None:
    loader = JsonLevelLoader()
    modes = {m.mode_id: m for m in loader.load_modes()}
    campaign = modes["campaign"]
    assert campaign.level_ids == [
        "level_1",
        "level_2",
        "level_3",
        "level_4",
        "level_5_boss",
        "level_6",
        "level_7",
        "level_8_final_boss",
        "vietnam_level",
    ]
    assert len(campaign.level_ids) == 9
    assert "level_8_final_boss" in modes["boss_rush"].level_ids
    # 9 campaign levels + Boss Rush + Time Attack = 11 PCUs
    total_pcus = len(campaign.level_ids) + len([m for m in modes if m != "campaign"])
    assert total_pcus == 11

    app = create_app(start_playing=True)
    try:
        for expected_curr, expected_next in (
            ("level_5_boss", "level_6"),
            ("level_6", "level_7"),
            ("level_7", "level_8_final_boss"),
            ("level_8_final_boss", "vietnam_level"),
        ):
            app.ctx.current_mode_id = "campaign"
            app.ctx.session.start_level(expected_curr, "campaign")
            app.ctx.session.trigger_victory("flagpole")
            v_state = VictoryState()
            app.ctx.set_state(v_state)
            assert "Next Stage" in v_state.options
            v_state.selected = v_state.options.index("Next Stage")
            v_state.handle_event(app.ctx, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            assert app.ctx.session.level.level_id == expected_next

        # Clearing final level 1-9 (vietnam_level) has no Next Stage and marks campaign victory
        app.ctx.session.trigger_victory("flagpole")
        final_victory = VictoryState()
        app.ctx.set_state(final_victory)
        assert "Next Stage" not in final_victory.options
    finally:
        pygame.quit()


def test_level_8_reinforced_bowser_stats_enrage_and_both_victory_routes(
    session: GameSession,
) -> None:
    # Route 1: Defeat Bowser HP=7 -> 0
    session.start_level("level_8_final_boss", "campaign")
    bowser = next(e for e in session.enemies if isinstance(e, BowserEntity))
    assert bowser.hp == 7
    assert bowser.enrage_ratio == pytest.approx(0.35)

    # Bring Bowser down to 3 HP (42.8% > 35%) -> still Phase 2, not enraged
    for _ in range(4):
        bowser.on_hit_by_fireball(Direction.RIGHT, session)
    assert bowser.hp == 3
    assert bowser.is_enraged is False

    # One more hit -> 2 HP (28.5% <= 35%) -> enraged Phase 3
    bowser.on_hit_by_fireball(Direction.RIGHT, session)
    assert bowser.hp == 2
    assert bowser.is_enraged is True

    for _ in range(2):
        bowser.on_hit_by_fireball(Direction.RIGHT, session)
    session.tick(1.0 / 60.0)
    assert session.state == GameState.WON

    # Route 2: Axe Switch collapses bridge and triggers victory
    session.start_level("level_8_final_boss", "campaign")
    assert session.level.axe_aabb is not None
    bowser2 = next(e for e in session.enemies if isinstance(e, BowserEntity))
    session.player.position = Vector2D(session.level.axe_aabb.x, session.level.axe_aabb.y)
    session.tick(1.0 / 60.0)
    assert session.level.tile_map.bridge_collapsed is True
    assert bowser2.hp == 0
    assert session.state == GameState.WON


def test_level_6_staggered_piranha_plants_and_checkpoint_activation(session: GameSession) -> None:
    session.start_level("level_6", "campaign")
    piranhas = [e for e in session.enemies if e.enemy_type == "piranha"]
    assert len(piranhas) >= 4
    # Confirm distinct staggered initial strategy offsets
    offsets = {round(p.strategy._offset, 2) for p in piranhas}  # type: ignore[attr-defined]
    assert len(offsets) >= 2

    # Move Mario past Sector 2 checkpoint
    cp = session.level.checkpoints[0]
    session.player.position = Vector2D(cp.x + 8.0, cp.y)
    session.tick(1.0 / 60.0)
    assert session.level.checkpoints[0].reached is True
    assert session.player.state is not None
    assert session._active_spawn == Vector2D(cp.x, cp.y)


@pytest.mark.parametrize("level_id", EXPANSION_LEVEL_IDS)
def test_save_load_roundtrip_on_all_expansion_levels(level_id: str, tmp_path: Path) -> None:
    storage = JsonSaveStorage(saves_dir=tmp_path)
    loader = JsonLevelLoader()
    session1 = GameSession(
        input_provider=StubInputProvider(InputState(right=True)),
        save_storage=storage,
        level_loader=loader,
        audio_service=StubAudioService(),
        observers=[SpyHudObserver()],
    )
    session1.start_level(level_id, "campaign")
    session1.player.upgrade_to(PlayerForm.BIG)
    session1.player.upgrade_to(PlayerForm.ICE)
    session1.player.collect_coin(4)
    session1.player.add_score(1800)
    for _ in range(25):
        session1.tick(1.0 / 60.0)
    session1.save_to_slot(2)

    session2 = GameSession(
        input_provider=StubInputProvider(),
        save_storage=storage,
        level_loader=loader,
        audio_service=StubAudioService(),
        observers=[SpyHudObserver()],
    )
    session2.start_level("level_1", "campaign")
    session2.load_from_slot(2)

    assert session2.level.level_id == level_id
    assert session2.player.score == session1.player.score
    assert session2.player.coins == session1.player.coins
    assert session2.player.form == PlayerForm.ICE
    assert session2.player.position == session1.player.position
    assert len(session2.enemies) == len(session1.enemies)
    assert all(e.state != EnemyState.DEAD for e in session2.enemies)
